"""Week-one business and recovery checks; real-engine evidence is separate."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from sprint2_runtime.api import CamundaError
from sprint2_runtime.samples import listing_details, seed_product
from sprint3_runtime.business import BusinessHandlers
from sprint3_runtime.store import Store
from sprint3_runtime.worker import DeliveryUncertain, Worker


DAY = "2026-11-26"


class FakeClient:
    """Explicit job observations, without pretending to run a process engine."""

    def __init__(self):
        self.jobs = []
        self.published = []
        self.completed = []
        self.failed = []
        self.publication_error = None

    def activate(self, job_type):
        return [deepcopy(job) for job in self.jobs if job["type"] == job_type]

    def publish(self, *args):
        self.published.append(deepcopy(args))
        if self.publication_error:
            raise self.publication_error
        return {"messageKey": "1"}

    def complete(self, key, variables):
        self.completed.append((str(key), deepcopy(variables)))

    def fail(self, *args):
        self.failed.append(args)


class Sprint3BusinessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "week-one.sqlite3"
        self.store = Store(self.db)
        self.rules = BusinessHandlers(self.store)
        self.base = {"requestId": "req-s3", "productId": "carrots-s3",
                     "producerId": "demo-producer", "businessDate": DAY}
        self.sequence = 0

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def action(self, action, values=None, key=None):
        self.sequence += 1
        return self.rules.execute(action, self.base | (values or {}), key or f"test-{self.sequence}")

    def seed(self):
        product = seed_product(DAY, self.base["productId"], self.base["producerId"])
        self.store.once("seed-s3", "seed", lambda: (self.store.insert_product(product, "seed"), {})[1])
        self.store.sync_availability(product["productId"])
        return product

    def pending(self):
        details = listing_details(DAY) | {"organicClaim": True,
                                         "certificationReference": "DEMO-UNAVAILABLE"}
        verified = self.action("F1_Verify", {"details": details})
        self.assertEqual("unavailable", verified["verificationStatus"])
        self.action("F1_Pending", verified)
        return details

    def test_unavailable_claim_stays_unpublished_until_successful_reverification(self):
        details = self.pending()
        self.assertEqual([], self.store.snapshot()["products"])
        pending = self.store.get_follow_up(self.base["requestId"])
        self.assertEqual("pending", pending["followUpStatus"])
        self.assertTrue(pending["followUpRequired"])

        result = self.action("F1_Verify", {"details": details, "followUpDecision": "retry",
                                           "followUpNotes": "Simulated provider restored",
                                           "verificationOutcome": "verified"})
        self.assertEqual("verified", result["verificationStatus"])
        self.assertEqual([], self.store.snapshot()["products"])
        self.action("F1_Publish", {"details": details} | result)
        self.action("F1_Availability")
        state = self.store.snapshot()
        self.assertTrue(state["products"][0]["published"])
        self.assertEqual(1, len(state["customerAvailability"]))
        resolved = self.store.get_follow_up(self.base["requestId"])
        self.assertEqual("resolved", resolved["followUpStatus"])
        self.assertFalse(resolved["followUpRequired"])
        self.assertTrue(state["followUpEvents"], "Follow-up history must survive resolution")

    def test_unsuccessful_reverification_does_not_publish_or_close_followup(self):
        details = self.pending()
        result = self.action("F1_Verify", {"details": details, "followUpDecision": "retry",
                                           "verificationOutcome": "unavailable"})
        self.action("F1_Pending", result)
        self.assertEqual([], self.store.snapshot()["products"])
        self.assertEqual("pending", self.store.get_follow_up("req-s3")["followUpStatus"])
        with self.assertRaises(ValueError):
            self.action("F1_Publish", {"details": details} | result)

    def test_invalid_review_result_does_not_poison_later_certificate_correction(self):
        details = self.pending()
        review_variables = {"details": details, "followUpDecision": "retry",
                            "verificationOutcome": "invalid", "followUpNotes": "Simulated provider returned invalid"}
        invalid = self.action("F1_Verify", review_variables)
        self.assertEqual("invalid", invalid["verificationStatus"])
        self.assertEqual([], self.store.snapshot()["products"])
        # Process variables survive loops. A one-use override must not defeat the corrected reference.
        carried = review_variables | invalid
        corrected = details | {"certificationReference": "DEMO-VALID"}
        verified = self.action("F1_Verify", carried | {"details": corrected})
        self.assertEqual("verified", verified["verificationStatus"])
        self.action("F1_Publish", {"details": corrected} | verified)
        self.assertTrue(self.store.get_product("carrots-s3")["published"])
        self.assertEqual("resolved", self.store.get_follow_up("req-s3")["followUpStatus"])

    def test_cancel_is_explicit_persisted_and_does_not_publish(self):
        self.pending()
        result = self.action("F1_ClosePending", {"followUpDecision": "cancel",
                                                 "followUpNotes": "Producer withdrew this request"}, "cancel-1")
        self.assertEqual("verification_cancelled", result["status"])
        self.assertEqual("cancelled", result["followUpStatus"])
        self.assertFalse(result["followUpRequired"])
        self.assertEqual([], self.store.snapshot()["products"])
        self.assertEqual("cancelled", self.store.get_follow_up("req-s3")["followUpStatus"])
        history = deepcopy(self.store.snapshot()["followUpEvents"])
        replay = self.action("F1_ClosePending", {"followUpDecision": "cancel"}, "cancel-1")
        self.assertEqual(result, replay)
        self.assertEqual(history, self.store.snapshot()["followUpEvents"])

    def test_retry_decision_cannot_be_used_to_close_pending(self):
        self.pending()
        with self.assertRaises(ValueError):
            self.action("F1_ClosePending", {"followUpDecision": "retry"})
        self.assertEqual("pending", self.store.get_follow_up("req-s3")["followUpStatus"])

    def test_cancelled_request_cannot_be_replayed_as_a_new_publication(self):
        details = self.pending()
        self.action("F1_ClosePending", {"followUpDecision": "cancel"})
        with self.assertRaises(ValueError):
            self.action("F1_Verify", {"details": details, "followUpDecision": "retry",
                                       "verificationOutcome": "verified"})
        with self.assertRaises(ValueError):
            self.action("F1_Publish", {"details": details, "verificationStatus": "verified"})
        self.assertEqual([], self.store.snapshot()["products"])
        self.assertEqual("cancelled", self.store.get_follow_up("req-s3")["followUpStatus"])

    def test_plain_listing_still_publishes_without_an_unnecessary_followup(self):
        details = listing_details(DAY)
        validated = self.action("F1_Validate", {"details": details})
        self.action("F1_Publish", {"details": details} | validated)
        self.assertIsNone(self.store.get_follow_up("req-s3"))
        self.assertEqual([], self.store.snapshot()["followUpEvents"])
        self.assertTrue(self.store.get_product("carrots-s3")["published"])

    def test_unknown_product_returns_rejection_and_clears_forged_context(self):
        original = self.store.snapshot()
        values = {"update": {"source": "producer"}, "product": {"quantity": 999}, "loadedVersion": 900}
        frozen = deepcopy(values)
        result = self.action("F2_Load", values)
        self.assertFalse(result["contextAvailable"])
        self.assertEqual("product_not_found", result["contextError"])
        self.assertEqual("context_rejected", result["status"])
        self.assertIsNone(result.get("product"))
        self.assertIsNone(result.get("loadedVersion"))
        self.assertTrue(result["errors"])
        self.assertEqual(frozen, values)
        state = self.store.snapshot()
        self.assertEqual(original["products"], state["products"])
        self.assertEqual(original["customerAvailability"], state["customerAvailability"])

    def test_wrong_owner_does_not_leak_real_product_or_change_state(self):
        product = self.seed()
        before = self.store.snapshot()
        result = self.action("F2_Load", {"producerId": "other-producer",
                                         "product": product, "update": {"source": "producer"}})
        self.assertFalse(result["contextAvailable"])
        self.assertEqual("owner_mismatch", result["contextError"])
        self.assertIsNone(result.get("product"))
        self.assertIsNone(result.get("loadedVersion"))
        self.assertNotIn("Demo Bristol farm", json.dumps(result))
        after = self.store.snapshot()
        self.assertEqual(before["products"], after["products"])
        self.assertEqual(before["customerAvailability"], after["customerAvailability"])

    def test_valid_context_returns_current_version_without_writing_product(self):
        product = self.seed()
        result = self.action("F2_Load", {"update": {"source": "producer"}})
        self.assertTrue(result["contextAvailable"])
        self.assertEqual(product, result["product"])
        self.assertEqual(product["version"], result["loadedVersion"])
        self.assertEqual(product, self.store.get_product("carrots-s3"))

    def test_unknown_source_and_corrupt_storage_are_not_disguised_as_rejections(self):
        self.seed()
        with self.assertRaises(ValueError):
            self.action("F2_Load", {"update": {"source": "unsupported"}})
        self.store.connection.execute("UPDATE products SET body='not-json' WHERE product_id=?", ("carrots-s3",))
        with self.assertRaises((ValueError, RuntimeError)):
            self.action("F2_Load", {"update": {"source": "producer"}})

    def test_committed_business_job_replays_after_store_and_worker_restart(self):
        product = self.seed()
        update = {"source": "order", "confirmed": True, "changeId": "order-s3",
                  "deduction": 4, "expectedVersion": 0}
        job = {"jobKey": "save-after-restart", "elementId": "F2_Save", "type": "desd.s3.business",
               "variables": self.base | {"product": product, "update": update},
               "customHeaders": {"action": "F2_Save"}, "retries": 3}
        committed = Worker(FakeClient(), self.store).dispatch(job)
        self.assertEqual(6, committed["product"]["quantity"])
        self.store.close()
        self.store = Store(self.db)
        self.rules = BusinessHandlers(self.store)
        client = FakeClient()
        replay = Worker(client, self.store).dispatch(job)
        self.assertEqual(committed, replay)
        self.assertEqual(6, self.store.get_product("carrots-s3")["quantity"])
        self.assertEqual(1, self.store.get_product("carrots-s3")["version"])

    def test_context_rejection_is_completed_as_business_result_not_zero_retry_incident(self):
        client = FakeClient()
        client.jobs = [{"jobKey": "missing-load", "elementId": "F2_Load", "type": "desd.s3.business",
                        "variables": self.base | {"update": {"source": "producer"}},
                        "customHeaders": {"action": "F2_Load"}, "retries": 3}]
        counts = Worker(client, self.store).run_once()
        self.assertEqual(1, counts["completed"])
        self.assertEqual(0, counts["failed"])
        self.assertEqual([], client.failed)
        self.assertFalse(client.completed[0][1]["contextAvailable"])

    def test_rejection_message_is_correlated_and_contains_no_unrelated_variables(self):
        client = FakeClient()
        worker = Worker(client, self.store)
        rejection = self.action("F2_Load", {"update": {"source": "producer"}})
        name, fields = worker.message_contracts["F2_RejectContext"]
        job = {"jobKey": "reject-send", "elementId": "F2_RejectContext", "type": "desd.s3.message",
               "customHeaders": {"action": "F2_RejectContext", "messageName": name},
               "variables": self.base | rejection | {"unrelatedPrivateValue": "omit"}}
        worker.dispatch(job)
        worker.dispatch(job)
        self.assertEqual(1, len(client.published))
        _, correlation, payload, message_id = client.published[0]
        self.assertEqual("req-s3", correlation)
        self.assertFalse(payload["contextAvailable"])
        self.assertEqual("product_not_found", payload["contextError"])
        self.assertTrue(set(payload) <= set(fields))
        self.assertNotIn("unrelatedPrivateValue", payload)
        self.assertEqual("reject-send", str(message_id))

    def test_uncertain_message_response_does_not_complete_send_task(self):
        client = FakeClient()
        client.publication_error = CamundaError(503, "response lost")
        worker = Worker(client, self.store)
        name, _ = worker.message_contracts["F2_RejectContext"]
        job = {"jobKey": "uncertain-send", "elementId": "F2_RejectContext", "type": "desd.s3.message",
               "customHeaders": {"action": "F2_RejectContext", "messageName": name},
               "variables": self.base | {"contextAvailable": False, "contextError": "product_not_found",
                                         "status": "context_rejected", "errors": []}, "retries": 3}
        client.jobs = [job]
        counts = worker.run_once()
        self.assertEqual(0, counts["completed"])
        self.assertEqual(1, counts["failed"])
        self.assertEqual([], client.completed)
        self.assertEqual("uncertain", self.store.get_message("job:uncertain-send")["status"])
        client.publication_error = None
        with self.assertRaises(DeliveryUncertain):
            worker.dispatch(job)
        self.assertEqual(1, len(client.published), "An uncertain send must not be retried without reconciliation")

    def test_invalid_publication_response_is_not_silently_treated_as_accepted(self):
        client = FakeClient()
        client.publication_error = CamundaError(400, "invalid publication")
        worker = Worker(client, self.store)
        name, _ = worker.message_contracts["F2_RejectContext"]
        job = {"jobKey": "invalid-send", "elementId": "F2_RejectContext", "type": "desd.s3.message",
               "customHeaders": {"action": "F2_RejectContext", "messageName": name},
               "variables": self.base | {"contextAvailable": False, "contextError": "product_not_found",
                                         "update": {"source": "producer"}, "errors": []}}
        with self.assertRaises(DeliveryUncertain):
            worker.dispatch(job)
        record = self.store.get_message("job:invalid-send")
        self.assertEqual("uncertain", record["status"])
        self.assertIsNone(record["response"])
        self.assertEqual([], client.completed)

    def test_operator_confirmed_acceptance_allows_completion_without_resending(self):
        client = FakeClient()
        worker = Worker(client, self.store)
        name, _ = worker.message_contracts["F2_RejectContext"]
        job = {"jobKey": "accepted-after-review", "elementId": "F2_RejectContext", "type": "desd.s3.message",
               "customHeaders": {"action": "F2_RejectContext", "messageName": name},
               "variables": self.base | {"contextAvailable": False, "contextError": "product_not_found",
                                         "update": {"source": "producer"}, "errors": []}}
        client.publication_error = CamundaError(503, "reply lost after broker acceptance")
        with self.assertRaises(DeliveryUncertain):
            worker.dispatch(job)
        with self.assertRaises(ValueError):
            self.store.reconcile_message("job:accepted-after-review", "accepted", "")
        self.store.reconcile_message("job:accepted-after-review", "accepted", "Receiving instance has the matching request ID")
        client.publication_error = None
        self.assertEqual({}, worker.dispatch(job))
        self.assertEqual(1, len(client.published))
        self.assertTrue(self.store.get_message("job:accepted-after-review")["response"]["operatorReconciled"])

    def test_confirmed_not_sent_can_be_retried_with_the_same_message_contract(self):
        client = FakeClient()
        worker = Worker(client, self.store)
        name, _ = worker.message_contracts["F2_RejectContext"]
        job = {"jobKey": "not-sent-after-review", "elementId": "F2_RejectContext", "type": "desd.s3.message",
               "customHeaders": {"action": "F2_RejectContext", "messageName": name},
               "variables": self.base | {"contextAvailable": False, "contextError": "product_not_found",
                                         "update": {"source": "producer"}, "errors": []}}
        client.publication_error = CamundaError(503, "connection failed before send")
        with self.assertRaises(DeliveryUncertain):
            worker.dispatch(job)
        self.store.reconcile_message("job:not-sent-after-review", "not_sent", "Transport trace confirms request never reached broker")
        client.publication_error = None
        self.assertEqual({}, worker.dispatch(job))
        self.assertEqual(2, len(client.published))
        self.assertEqual(client.published[0], client.published[1])
        self.assertEqual("accepted", self.store.get_message("job:not-sent-after-review")["status"])


if __name__ == "__main__":
    unittest.main()
