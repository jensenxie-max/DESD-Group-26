"""Check local code and models against the saved Sprint 3 engine run."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/sprint-3/evidence"


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    results, logs, count = [], [], 0
    for command in (["tools/build_sprint3_models.py", "--check"], ["-m", "unittest", "discover", "-s", "tests", "-v"]):
        result = subprocess.run([sys.executable, "-B", *command], cwd=ROOT, env=env,
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        log = result.stdout + result.stderr
        logs.append("$ python " + " ".join(command) + "\n" + log)
        results.append({"command": "python " + " ".join(command), "exitCode": result.returncode})
        match = re.search(r"Ran (\d+) tests?", log)
        if match:
            count = int(match.group(1))
    (EVIDENCE / "local-checks.txt").write_text("\n".join(logs), encoding="utf-8")
    engine = json.loads((EVIDENCE / "engine-validation.json").read_text(encoding="utf-8"))
    assert engine["engineExecuted"] and engine["allPassed"]
    assert engine.get("sourceHashes"), "Engine evidence must identify the executed source versions"
    for relative, expected in engine["sourceHashes"].items():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected, relative + " differs from engine-tested version"
    for case in engine["cases"]:
        saved = json.loads((EVIDENCE / (case["scenario"] + "-engine.json")).read_text(encoding="utf-8"))
        assert saved["engineExecuted"] and saved["allAssertionsPassed"]
        assert all(item["passed"] for item in saved["assertions"])
        instances = [item for key in ("producerInstances", "platformInstances", "boundaryInstances") for item in saved.get(key, [])]
        assert instances and all(item["state"] == "COMPLETED" and not item.get("hasIncident") for item in instances)
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for folder in ("src/sprint3_runtime", "models/sprint3")
              for p in (ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    result = {"checkedAt": datetime.now(timezone.utc).isoformat(), "engineRecordedAt": engine["recordedAt"],
              "allPassed": all(c["exitCode"] == 0 for c in results), "checks": results,
              "pythonTestsPassed": count, "engineExecuted": True,
              "engineScenarios": len(engine["cases"]), "engineAssertionsPassed": engine["assertionsPassed"],
              "sourceHashes": hashes, "scope": "Local checks rerun now; engine records read from captured scenarios, not rerun by this command"}
    (EVIDENCE / "delivery-check.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if not result["allPassed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
