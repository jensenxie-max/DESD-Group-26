"""Execute the week-one scenarios against a real local Camunda engine."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sprint2_runtime.api import CamundaClient
from sprint2_runtime.demo import EngineDemo
from sprint2_runtime.samples import listing_details, seed_product
from sprint3_runtime.store import Store
from sprint3_runtime.worker import Worker
from sprint3_runtime.exercise import exclusive_exercise

MANIFEST = ROOT / "models/sprint3/execution-manifest.json"
EVIDENCE = ROOT / "docs/sprint-3/evidence"


class VersionClient:
    """Run the unchanged regression harness against the isolated S3 contract."""
    def __init__(self, client):
        self.client = client

    def __getattr__(self, name):
        return getattr(self.client, name)

    def start(self, process_id, variables):
        return self.client.start(process_id if process_id.endswith("_S3") else process_id + "_S3", variables)

    def publish(self, name, request_id, variables, message_id):
        return self.client.publish(name if name.startswith("S3 ") else "S3 " + name,
                                   request_id, variables, message_id)


def harness(client, store):
    demo = EngineDemo(VersionClient(client), store, timeout=90, manifest_path=MANIFEST)
    demo.worker = Worker(demo.client, store, manifest_path=MANIFEST)
    return demo


def check(assertions, description, condition):
    assertions.append({"check": description, "passed": bool(condition)})
    if not condition:
        raise AssertionError(description)


def collect(demo, requests, producer_keys):
    keys = {event["processInstanceKey"] for event in demo.worker.events
            if event.get("requestId") in requests}
    return [demo.completed(key) for key in sorted(keys - set(producer_keys))]


def pending(client, store, day, decision, outcome="verified"):
    demo = harness(client, store)
    run_id = str(uuid.uuid4())
    request = "pending-" + run_id
    product_id = "pending-" + run_id
    details = listing_details(day) | {"organicClaim": True, "certificationReference": "DEMO-UNAVAILABLE"}
    values = {"requestId": request, "productId": product_id, "producerId": "demo-producer",
              "businessDate": day, "details": details}
    producer = demo.client.start("F1_ProducerProcess", values)
    producer_key = str(producer["processInstanceKey"])
    task = demo.user_task(producer_key, "F1_Submit")
    demo.complete_task(task, {"details": details, "allergenEntries": []})

    def platform_key():
        return next((e["processInstanceKey"] for e in demo.worker.events
                     if e.get("requestId") == request and e["elementId"] == "F1_Pending"), None)
    platform = demo.wait_for("recorded verification follow-up", platform_key)
    review = demo.user_task(platform, "F1_ReviewPending")
    before = demo.product_snapshot(product_id, "waiting for verification follow-up", requestId=request)
    assertions = []
    check(assertions, "pending listing is not published", before["product"] is None)
    check(assertions, "a real follow-up user task exists", review["elementId"] == "F1_ReviewPending")
    check(assertions, "follow-up is persisted before the human decision", bool(before["followUps"]))
    demo.complete_task(review, {"followUpDecision": decision, "verificationOutcome": outcome,
                                "followUpNotes": "Controlled fixture recovery" if decision == "retry" else "Producer withdraws this demo request"})
    if decision == "retry" and outcome == "invalid":
        correction = demo.user_task(producer_key, "F1_Edit")
        check(assertions, "an invalid reviewed certificate requests correction", correction["elementId"] == "F1_Edit")
        details = details | {"certificationReference": "DEMO-VALID"}
        demo.complete_task(correction, {"details": details, "allergenEntries": []})
    producer_result = demo.completed(producer_key)
    platforms = collect(demo, {request}, {producer_key})
    after = demo.product_snapshot(product_id, "after follow-up " + decision, requestId=request)
    follow = store.get_follow_up(request)
    if decision == "retry":
        check(assertions, "reverification publishes the product", after["product"] is not None and after["product"]["published"])
        check(assertions, "resolved verification closes the persisted follow-up", follow.get("followUpStatus") == "resolved")
        expected_attempts = 3 if outcome == "invalid" else 2
        check(assertions, "the expected real verification attempts ran", sum(e["elementId"] == "F1_Verify" for e in demo.worker.events) == expected_attempts)
    else:
        check(assertions, "cancelled verification never publishes", after["product"] is None)
        check(assertions, "cancellation is persisted", follow.get("followUpStatus") == "cancelled")
    return {"scenario": "pending-invalid-correction" if outcome == "invalid" else "pending-" + decision, "runId": run_id, "engineExecuted": True,
            "assertions": assertions, "allAssertionsPassed": True, "producerInstances": [producer_result],
            "platformInstances": platforms, "stateSnapshots": demo.snapshots,
            "taskCompletions": demo.task_completions, "completedJobs": demo.worker.events,
            "followUp": follow, "formInteraction": "REST completion of actual Camunda user tasks"}


def context_rejection(client, store, day, reason):
    demo = harness(client, store)
    run_id = str(uuid.uuid4())
    request = reason + "-" + run_id
    product_id = "context-" + run_id
    if reason == "owner_mismatch":
        product = seed_product(day, product_id, "correct-owner")
        store.once("seed:" + product_id, "seed", lambda: (store.insert_product(product, "seed"), {})[1])
    before = demo.product_snapshot(product_id, "before rejected context", requestId=request)
    started = demo.client.start("F2_ProducerProcess", {"requestId": request, "productId": product_id,
        "producerId": "different-owner", "businessDate": day,
        "update": {"source": "producer", "producerId": "different-owner"}})
    key = str(started["processInstanceKey"])
    producer = demo.completed(key)
    platforms = collect(demo, {request}, {key})
    after = demo.product_snapshot(product_id, "after rejected context", requestId=request)
    events = demo.worker.events
    load_event = next(e for e in events if e["elementId"] == "F2_Load")
    row = store.connection.execute("SELECT result FROM operations WHERE operation_id=?", ("job:" + load_event["jobKey"],)).fetchone()
    result = json.loads(row[0])
    assertions = []
    check(assertions, "expected context error is returned", result["contextAvailable"] is False and result["contextError"] == reason)
    check(assertions, "a rejection message reaches the producer", any(e["elementId"] == "F2_RejectContext" for e in events))
    check(assertions, "producer and platform finish without an incident", producer["state"] == "COMPLETED" and all(p["state"] == "COMPLETED" for p in platforms))
    check(assertions, "rejected context does not mutate product or projection", before["product"] == after["product"] and before["customerAvailability"] == after["customerAvailability"])
    check(assertions, "rejected context never reaches a stock commit", not any(e["elementId"] in {"F2_Save", "F2_Sync"} for e in events))
    return {"scenario": reason, "runId": run_id, "engineExecuted": True, "assertions": assertions,
            "allAssertionsPassed": True, "producerInstances": [producer], "platformInstances": platforms,
            "stateSnapshots": demo.snapshots, "completedJobs": events, "contextResult": result}


class LeaseClient(CamundaClient):
    def activate(self, job_type, *, worker="desd-sprint3-recovery", max_jobs=10):
        body = {"type": job_type, "worker": worker, "timeout": 5000,
                "maxJobsToActivate": max_jobs, "requestTimeout": -1}
        if self.tenant_id:
            body["tenantIds"] = [self.tenant_id]
        return self.request("POST", "/jobs/activation", body).get("jobs", [])


def crash_worker(db, checkpoint):
    """Exit the actual worker process after DB commit and before job completion."""
    store = Store(db)
    worker = Worker(LeaseClient.from_env(os.environ.get("CAMUNDA_REST_URL", "http://127.0.0.1:8080/v2")), store, manifest_path=MANIFEST)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        for kind in ("desd.s3.business", "desd.s3.message"):
            for job in worker.client.activate(kind):
                result = worker.dispatch(job)
                if job["elementId"] == "F2_Save":
                    Path(checkpoint).write_text(json.dumps({"jobKey": str(job["jobKey"]),
                        "processInstanceKey": str(job["processInstanceKey"]), "elementId": job["elementId"],
                        "persistedResult": result, "stage": "DB committed; job completion not sent"}, indent=2), encoding="utf-8")
                    os._exit(73)
                worker.client.complete(job["jobKey"], result)
        time.sleep(.1)
    raise TimeoutError("Recovery probe never reached F2_Save")


def recovery(client, db, day, work):
    store = Store(db)
    demo = harness(client, store)
    run_id = str(uuid.uuid4())
    product_id = "recovery-" + run_id
    request = "recovery-" + run_id
    product = seed_product(day, product_id)
    store.once("seed:" + product_id, "seed", lambda: (store.insert_product(product, "seed"), {})[1])
    demo.product_snapshot(product_id, "before recovery probe", requestId=request)
    started = demo.client.start("F2_ProducerProcess", {"requestId": request, "productId": product_id,
        "producerId": "demo-producer", "businessDate": day,
        "update": {"source": "producer", "producerId": "demo-producer"}})
    key = str(started["processInstanceKey"])
    task = demo.user_task(key, "F2_EnterStockChange")
    demo.complete_task(task, {"producerQuantity": 6, "producerStartDate": product["startDate"], "producerEndDate": product["endDate"]})
    previous_events = list(demo.worker.events)
    store.close()
    checkpoint = work / "crash-checkpoint.json"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--crash-worker",
        str(db), "--checkpoint", str(checkpoint)], cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=100, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.stdout or result.stderr:
        (work / "recovery-worker.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode != 73 or not checkpoint.is_file():
        raise RuntimeError(f"Worker did not exit at the controlled checkpoint: {result.returncode}")
    crash = json.loads(checkpoint.read_text(encoding="utf-8"))
    store = Store(db)
    try:
        committed = store.get_product(product_id)
        demo = harness(client, store)
        demo.worker.events.extend(previous_events)
        producer = demo.completed(key)
        platforms = collect(demo, {request}, {key})
        after = demo.product_snapshot(product_id, "after new worker recovered the expired job", requestId=request)
        assertions = []
        check(assertions, "worker process stopped after DB commit", result.returncode == 73 and committed["quantity"] == 6 and committed["version"] == 1)
        check(assertions, "the same expired job is completed by a new worker", any(e["jobKey"] == crash["jobKey"] and e["state"] == "COMPLETED" for e in demo.worker.events))
        check(assertions, "recovery does not apply the stock update twice", after["product"]["quantity"] == 6 and after["product"]["version"] == 1)
        check(assertions, "the availability projection catches up after recovery", after["customerAvailability"]["version"] == 1)
        return {"scenario": "worker-recovery", "runId": run_id, "engineExecuted": True,
                "workerExitCode": result.returncode, "crashCheckpoint": crash, "assertions": assertions,
                "allAssertionsPassed": True, "producerInstances": [producer], "platformInstances": platforms,
                "stateSnapshots": demo.snapshots, "completedJobs": demo.worker.events,
                "scope": "One controlled process exit after SQLite commit and before real job completion; not a claim about every network failure window"}
    finally:
        store.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="2026-11-26")
    parser.add_argument("--crash-worker")
    parser.add_argument("--checkpoint")
    args = parser.parse_args()
    if args.crash_worker:
        return crash_worker(args.crash_worker, args.checkpoint)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    work = ROOT / "work" / ("sprint3-validation-" + str(uuid.uuid4()))
    work.mkdir(parents=True)
    db = work / "runtime.sqlite3"
    client = CamundaClient.from_env(os.environ.get("CAMUNDA_REST_URL", "http://127.0.0.1:8080/v2"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    resources = ([MANIFEST.parent / m["resource"] for m in manifest["models"].values()] +
                 [MANIFEST.parent / f for f in manifest["forms"]])
    sources = resources + list((ROOT / "src/sprint3_runtime").glob("*.py"))
    source_hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    topology = client.request("GET", "/topology")
    deployment = client.deploy(resources)
    cases = []
    store = Store(db)
    try:
        for name in ("happy", "correction", "organic", "invalid-certificate", "invalid-input", "boundaries"):
            demo = harness(client, store)
            result = demo.run(args.date, name)
            (EVIDENCE / (name + "-engine.json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
            cases.append(result)
            print(name + ": PASS", flush=True)
        for decision in ("retry", "cancel"):
            result = pending(client, store, args.date, decision)
            (EVIDENCE / (result["scenario"] + "-engine.json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
            cases.append(result)
            print(result["scenario"] + ": PASS", flush=True)
        result = pending(client, store, args.date, "retry", "invalid")
        (EVIDENCE / (result["scenario"] + "-engine.json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
        cases.append(result)
        print(result["scenario"] + ": PASS", flush=True)
        for reason in ("product_not_found", "owner_mismatch"):
            result = context_rejection(client, store, args.date, reason)
            (EVIDENCE / (reason + "-engine.json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
            cases.append(result)
            print(reason + ": PASS", flush=True)
    finally:
        store.close()
    result = recovery(client, db, args.date, work)
    (EVIDENCE / "worker-recovery-engine.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    cases.append(result)
    assert all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h for p, h in source_hashes.items()), "Source changed during engine validation"
    summary = {"recordedAt": datetime.now(timezone.utc).isoformat(), "engineExecuted": True,
        "topology": topology, "deployment": deployment, "businessDate": args.date,
        "cases": [{"scenario": r["scenario"], "assertionsPassed": len(r["assertions"]),
                   "allAssertionsPassed": r["allAssertionsPassed"]} for r in cases],
        "assertionsPassed": sum(len(r["assertions"]) for r in cases), "allPassed": True, "sourceHashes": source_hashes,
        "formInteraction": "REST completion of actual Camunda user tasks; no manual UI interaction claimed"}
    (EVIDENCE / "engine-validation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if "--crash-worker" in sys.argv:
        main()
    else:
        with exclusive_exercise():
            main()
