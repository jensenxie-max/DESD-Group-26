"""Independent structural checks for the week-one recovery and rejection routes."""

from collections import deque
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models/sprint3"
NS = {"b": "http://www.omg.org/spec/BPMN/20100524/MODEL",
      "z": "http://camunda.org/schema/zeebe/1.0",
      "d": "http://www.omg.org/spec/BPMN/20100524/DI",
      "c": "http://www.omg.org/spec/DD/20100524/DC"}
FLOW_NODES = {"startEvent", "endEvent", "task", "userTask", "serviceTask", "sendTask",
              "receiveTask", "exclusiveGateway", "eventBasedGateway", "intermediateCatchEvent"}


def local(node):
    return node.tag.rsplit("}", 1)[-1]


def reachable(root, source, target, excluded=()):
    graph = {}
    for flow in root.findall(".//b:sequenceFlow", NS):
        graph.setdefault(flow.get("sourceRef"), []).append(flow.get("targetRef"))
    pending = deque([source])
    seen = set(excluded)
    while pending:
        node = pending.popleft()
        if node in seen:
            continue
        if node == target:
            return True
        seen.add(node)
        pending.extend(graph.get(node, ()))
    return False


def decision_target(root, gateway, value):
    matches = []
    for flow in root.findall(".//b:sequenceFlow", NS):
        if flow.get("sourceRef") != gateway:
            continue
        condition = flow.find("b:conditionExpression", NS)
        if condition is not None and value in " ".join((condition.text or "").split()):
            matches.append(flow.get("targetRef"))
    if len(matches) != 1:
        raise AssertionError(f"Expected one {value!r} branch from {gateway}; found {matches}")
    return matches[0]


class Sprint3ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((MODEL_DIR / "execution-manifest.json").read_text(encoding="utf-8-sig"))
        cls.models = {
            name: ET.parse(MODEL_DIR / item["resource"]).getroot()
            for name, item in cls.manifest["models"].items()
        }

    def test_all_processes_are_separate_executable_sprint3_definitions(self):
        process_ids = {process.get("id") for root in self.models.values()
                       for process in root.findall("b:process", NS)}
        self.assertEqual({"F1_Process_S3", "F1_ProducerProcess_S3",
                          "F2_Process_S3", "F2_ProducerProcess_S3"}, process_ids)
        for root in self.models.values():
            for process in root.findall("b:process", NS):
                self.assertEqual("true", process.get("isExecutable"))
            for participant in root.findall(".//b:participant", NS):
                if participant.get("processRef"):
                    self.assertIn(participant.get("processRef"), process_ids)
            for message in root.findall("b:message", NS):
                self.assertTrue(message.get("name", "").startswith("S3 "))

    def test_workers_cannot_accidentally_activate_sprint2_job_types(self):
        for root in self.models.values():
            types = {node.get("type") for node in root.findall(".//z:taskDefinition", NS)}
            self.assertTrue(types)
            self.assertTrue(types <= {"desd.s3.business", "desd.s3.message"}, types)

    def test_no_cross_pool_sequence_flows_or_same_pool_message_flows(self):
        for name, root in self.models.items():
            with self.subTest(model=name):
                ids = [node.get("id") for node in root.iter() if node.get("id")]
                self.assertEqual(len(ids), len(set(ids)))
                owner = {}
                participants = {node.get("id"): node.get("processRef") or node.get("id")
                                for node in root.findall(".//b:participant", NS)}
                for process in root.findall("b:process", NS):
                    nodes = {node.get("id") for node in process if local(node) in FLOW_NODES}
                    owner.update({node: process.get("id") for node in nodes})
                    starts = {node.get("id") for node in process.findall("b:startEvent", NS)}
                    ends = {node.get("id") for node in process.findall("b:endEvent", NS)}
                    self.assertTrue(starts)
                    self.assertTrue(ends)
                    for flow in process.findall("b:sequenceFlow", NS):
                        self.assertIn(flow.get("sourceRef"), nodes)
                        self.assertIn(flow.get("targetRef"), nodes)
                        self.assertNotIn(flow.get("targetRef"), starts)
                    for node in nodes:
                        self.assertTrue(any(reachable(root, start, node) for start in starts), node)
                        self.assertTrue(any(reachable(root, node, end) for end in ends), node)
                owner.update(participants)
                for flow in root.findall(".//b:messageFlow", NS):
                    self.assertIn(flow.get("sourceRef"), owner)
                    self.assertIn(flow.get("targetRef"), owner)
                    self.assertNotEqual(owner[flow.get("sourceRef")], owner[flow.get("targetRef")])

    def test_incoming_declarations_precede_outgoing_declarations(self):
        for name, root in self.models.items():
            for process in root.findall("b:process", NS):
                for node in process:
                    if local(node) not in FLOW_NODES:
                        continue
                    incoming = [index for index, child in enumerate(node) if local(child) == "incoming"]
                    outgoing = [index for index, child in enumerate(node) if local(child) == "outgoing"]
                    event_definitions = [index for index, child in enumerate(node)
                                         if local(child).endswith("EventDefinition")]
                    if incoming and outgoing:
                        self.assertLess(max(incoming), min(outgoing),
                                        f"{name}: {node.get('id')} violates BPMN incoming/outgoing schema order")
                    if (incoming or outgoing) and event_definitions:
                        self.assertLess(max(incoming + outgoing), min(event_definitions),
                                        f"{name}: {node.get('id')} declares flow references after an event definition")

    def test_pending_retry_reenters_verification_and_cannot_shortcut_publication(self):
        root = self.models["F1"]
        by_id = {node.get("id"): node for node in root.iter() if node.get("id")}
        self.assertEqual("userTask", local(by_id["F1_ReviewPending"]))
        self.assertTrue(reachable(root, "F1_Pending", "F1_ReviewPending"))
        target = decision_target(root, "F1_FollowUpDecision", '"retry"')
        self.assertEqual("F1_VerifyJoin", target)
        self.assertEqual("exclusiveGateway", local(by_id[target]))
        self.assertEqual("Converging", by_id[target].get("gatewayDirection"))
        verify_incoming = [flow for flow in root.findall(".//b:sequenceFlow", NS)
                           if flow.get("targetRef") == "F1_Verify"]
        self.assertEqual(["F1_VerifyJoin"], [flow.get("sourceRef") for flow in verify_incoming])
        join_incoming = {flow.get("sourceRef") for flow in root.findall(".//b:sequenceFlow", NS)
                         if flow.get("targetRef") == "F1_VerifyJoin"}
        self.assertEqual({"F1_Claim", "F1_FollowUpDecision"}, join_incoming)
        self.assertTrue(reachable(root, "F1_ReviewPending", "F1_Publish"))
        self.assertFalse(reachable(root, "F1_ReviewPending", "F1_Publish", {"F1_Verify"}))
        self.assertFalse(by_id["F1_FollowUpDecision"].get("default"),
                         "An unknown follow-up decision must not silently select a business outcome")

    def test_cancellation_is_recorded_before_the_producer_receives_its_outcome(self):
        root = self.models["F1"]
        target = decision_target(root, "F1_FollowUpDecision", '"cancel"')
        self.assertEqual("F1_ClosePending", target)
        self.assertTrue(reachable(root, target, "F1_PendingNotify"))
        self.assertTrue(reachable(root, target, "F1_PendingEnd"))
        self.assertFalse(reachable(root, target, "F1_Publish"))

    def test_rejected_context_replies_to_the_waiting_producer_and_skips_the_form(self):
        root = self.models["F2"]
        target = decision_target(root, "F2_ContextAvailable", "false")
        self.assertEqual("F2_RejectContext", target)
        self.assertTrue(reachable(root, target, "F2_ContextRejectedEnd"))
        producer_target = decision_target(root, "F2_ProducerContextAvailable", "false")
        self.assertEqual("F2_ProducerRejectedEnd", producer_target)
        self.assertFalse(reachable(root, producer_target, "F2_EnterStockChange"))
        self.assertEqual("F2_Source", decision_target(root, "F2_ContextAvailable", "true"))
        self.assertEqual("F2_EnterStockChange", decision_target(root, "F2_ProducerContextAvailable", "true"))

    def test_context_message_contract_propagates_both_success_and_rejection(self):
        contracts = [item for item in self.manifest["messages"].values()
                     if "F2_RejectContext" in item["senders"]]
        self.assertEqual(1, len(contracts))
        contract = contracts[0]
        self.assertIn("F2_SendContext", contract["senders"])
        self.assertIn("F2_ReceiveContext", contract["receivers"])
        self.assertTrue({"contextAvailable", "contextError", "status", "errors"} <= set(contract["payloadFields"]))
        root = self.models["F2"]
        receiver = next(node for node in root.iter() if node.get("id") == "F2_ReceiveContext")
        propagated = {node.get("target") for node in receiver.findall(".//z:output", NS)}
        self.assertTrue({"contextAvailable", "contextError", "status", "errors"} <= propagated)

    def test_followup_form_provides_an_explicit_decision_and_simulated_verification_result(self):
        forms = [json.loads((MODEL_DIR / path).read_text(encoding="utf-8-sig"))
                 for path in self.manifest["forms"]]
        form = next(form for form in forms if form.get("id") == "f1-verification-follow-up-s3")
        components = {}

        def collect(items):
            for component in items:
                if component.get("key"):
                    components[component["key"]] = component
                collect(component.get("components", []))

        collect(form["components"])
        decision = components["followUpDecision"]
        self.assertTrue(decision.get("validate", {}).get("required"))
        self.assertEqual({"retry", "cancel"}, {item["value"] for item in decision["values"]})
        self.assertIn("verificationOutcome", components)
        self.assertIn("followUpNotes", components)

    def test_every_internal_node_has_exactly_one_lane_and_fits_inside_it(self):
        for name, root in self.models.items():
            shapes = {shape.get("bpmnElement"): shape.find("c:Bounds", NS)
                      for shape in root.findall(".//d:BPMNShape", NS)}
            for process in root.findall("b:process", NS):
                lanes = process.findall(".//b:lane", NS)
                if not lanes:
                    continue
                assigned = {}
                for lane in lanes:
                    box = shapes[lane.get("id")]
                    lx, ly, lw, lh = (float(box.get(attr)) for attr in ("x", "y", "width", "height"))
                    for reference in lane.findall("b:flowNodeRef", NS):
                        node = reference.text
                        self.assertNotIn(node, assigned)
                        assigned[node] = lane.get("id")
                        shape = shapes[node]
                        x, y, w, h = (float(shape.get(attr)) for attr in ("x", "y", "width", "height"))
                        self.assertTrue(lx <= x and ly <= y and x + w <= lx + lw and y + h <= ly + lh,
                                        f"{name}: {node} is outside its responsibility lane")
                nodes = {node.get("id") for node in process if local(node) in FLOW_NODES}
                self.assertEqual(nodes, set(assigned))


if __name__ == "__main__":
    unittest.main()
