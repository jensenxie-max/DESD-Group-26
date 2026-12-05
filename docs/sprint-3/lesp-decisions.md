# Sprint 3 LESP design decisions

This register evaluates legal, ethical, social and professional issues in the F1/F2 prototype. It records observed controls, the evidence for them and work remaining before production use.

The method follows the module's [Ethical & Legal Practical](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/file/_13411348_1?courseId=_385767_1): identify the issue, affected actor, evidence and assumptions, then assess the design response. The [Task 1 brief, Sprint 3 rubric on p.16](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/document/_13162430_1?view=content&state=view) requires evaluation linked to stakeholder requirements, process models, implementation and operation.

**Coverage key:** **Complete** means the named prototype control has a model, implementation and recorded check. **Partial** means relevant controls or links exist but the wider issue is unresolved. **Missing** means a policy, control or verification has not been established. These labels describe the stated scope, not compliance with a standard.

Model IDs below resolve in the [i* SD/SR source](../../models/istar/enterprise-model.json), [strategic BPMN](../../models/strategic/Strategic-BPMN-colour-layout.bpmn), and executable [F1](../../models/sprint3/F1-Sprint3.bpmn) / [F2](../../models/sprint3/F2-Sprint3.bpmn). R1-R10 and C01 refer to the existing [requirements traceability](../sprint-2/traceability.md). Proposed review responsibilities below name business roles, not assigned students or completed reviews.

| Issue | Category | Affected actors and reason | Overall coverage |
|---|---|---|---|
| LESP-01: stock access and disclosure | Privacy; ethical; professional | Producers need control of their stock records; the marketplace must explain rejected requests. | Partial |
| LESP-02: retained execution data | Privacy; legal-policy; professional | Producers supply identifiers; support staff can enter free text that may persist in evidence. | Partial |
| LESP-03: truthful certification outcomes | Ethical; professional | Customers rely on product claims; producers need a fair correction or follow-up route. | Complete for the simulated decision routes; partial for external assurance |
| LESP-04: incomplete food information | Safety; legal-policy; ethical | Customers need reliable information; producers and catalogue support must know what information applies. | Partial |
| LESP-05: accessible product and stock updates | Social; accessibility; professional | Producers have differing digital abilities; avoidable form barriers can prevent participation. | Partial |
| LESP-06: accurate updates and accountable recovery | Ethical; professional | Producers and customers rely on stock accuracy; operators must recover failures without inventing successful outcomes. | Partial |

## LESP-01: stock access and disclosure

**Evidence and traceability.** R7. SD `D03`/`D04`; SR `PRODUCER_T2`, `INV_T1` and `INV_R`; strategic `Task_F2`; operational `F2_Load` -> `F2_ContextAvailable` -> `F2_RejectContext`, followed by the producer rejection route. [BusinessHandlers](../../src/sprint3_runtime/business.py) checks the supplied producer against the stored owner. [Worker.dispatch](../../src/sprint3_runtime/worker.py) restricts the rejection payload and clears product/version context. The unit tests `test_wrong_owner_does_not_leak_real_product_or_change_state` and `test_rejection_message_is_correlated_and_contains_no_unrelated_variables` in [test_sprint3_runtime.py](../../tests/test_sprint3_runtime.py), plus the [owner-mismatch engine case](evidence/owner_mismatch-engine.json), cover the rejection control.

**Decision and alternative.** Reject before opening the stock form, rather than returning product context and relying on a later save check. This reduces disclosure and wasted input. It still distinguishes missing products from wrong owners, which may reveal product existence to a caller; a uniform external error is an alternative if the future access policy requires it.

**Coverage and assumptions.** The supplied-ID rejection control is **Complete**. Authentication and a privacy/access requirement in the stakeholder model are **Missing**: the cited SD/SR elements describe stock responsibility, not an authenticated privacy guarantee. A trusted producer session is needed to enforce the ownership boundary. Demonstration identities are fictitious.

**Lifecycle responsibility.** Proposed review: marketplace access-policy owner with inventory operations. Before accepting untrusted callers, bind producer identity to a trusted session and test forged identities and rejection disclosures. No identity provider or agreed access policy is recorded.

## LESP-02: retained execution data

**Evidence and traceability.** SD `D01`/`D03` concern producer-supplied records; SR `CAT_R`/`INV_R`; strategic `Task_F1`/`Task_F2`; operational `F1_ReviewPending`, `F1_ClosePending` and the F1/F2 message tasks. These are data touchpoints, not explicit retention goals. [Store.set_follow_up and prepare_message](../../src/sprint3_runtime/store.py) retain notes, identifiers, payloads and timestamps; the reused [Store.once](../../src/sprint2_runtime/store.py) retains business results. The [Tasklist record](evidence/tasklist-manual.json) shows this data in practice. The examined demonstration notes describe simulated operations, not real customer details.

**Decision and alternative.** Retaining transitions supports diagnosis, replay and accountability. Recording every value indefinitely is not justified by that benefit. Dropping all evidence immediately would hinder recovery; a purpose-limited, access-controlled record with a defined deletion policy is the proposed alternative. Truncating notes to 2,000 characters limits length, not sensitivity or retention.

**Coverage and assumptions.** Persistence of execution evidence is **Complete**; data-purpose/access/retention mapping is **Partial**; automated retention/deletion and an agreed policy are **Missing**. Free text cannot be assumed harmless because the supplied examples are fictitious. No retention period or lawful-processing conclusion is asserted.

**Lifecycle responsibility.** Proposed review: marketplace data-policy owner with catalogue support and runtime operations. Inventory stored fields and readers, agree the purpose and retention period, then verify deletion and recovery behaviour together. Deleting replay records without considering active jobs could undermine duplicate protection; the policy must address both concerns.

## LESP-03: truthful certification outcomes

**Evidence and traceability.** R5/R6/R10; SD `D09`/`D13`; SR `CAT_T_VERIFY`, `CAT_Q1` and `CAT_Q2`; strategic `Task_F1`; operational `F1_Verify` -> `F1_Result`, then publication, correction or `F1_Pending` -> `F1_ReviewPending`. Retry returns through verification; cancellation uses `F1_ClosePending`. The [business handler](../../src/sprint3_runtime/business.py) and [follow-up store](../../src/sprint3_runtime/store.py) enforce the transitions. Recorded [retry](evidence/pending-retry-engine.json), [cancel](evidence/pending-cancel-engine.json) and [invalid-then-correction](evidence/pending-invalid-correction-engine.json) cases check publication and persisted follow-up outcomes. [Model tests](../../tests/test_sprint3_models.py) also check that review cannot bypass verification.

**Decision and alternative.** Keep an unavailable check unpublished, rather than treating an outage as approval or as evidence that the producer's certificate is invalid. This protects customer trust and avoids an unsupported accusation, but delays producer listing. Support can retry or close the request; it cannot approve by bypassing verification. This makes the SR trust/time trade-off concrete.

**Coverage and assumptions.** The simulated routes are **Complete**. The Form labels the selected provider result as simulated; `verificationMode=mock` is retained. A real provider, evidence provenance, certificate scope/expiry policy and provider service agreement are **Missing**. A successful fixture result is not external assurance.

**Lifecycle responsibility.** Catalogue and producer support is the recorded follow-up role. Proposed future review: that role with the verification-provider owner. Verify result provenance and outage escalation before replacing the fixture; retain the distinction between invalid and unavailable. No retry deadline or provider commitment has been agreed.

## LESP-04: incomplete food information

**Evidence and traceability.** R2/R3/R4; SD `D01`/`D07`/`D09`; SR `CAT_T1`, `CAT_Q1`, `QLT_R` and `QLT_Q1`; strategic `Task_F1` and the contextual `Task_Trace`; operational `F1_Validate`, `F1_Correction` and `F1_Edit`. [evaluate_listing](../../src/sprint2_demo/f1.py) checks required fields and optional field shapes. `test_optional_information_checks_format_only` in [test_f1.py](../../tests/test_f1.py) demonstrates the limited scope. Strategic quality-response activities are context, not an implemented F1/F2 safety-response service.

**Decision and alternative.** Avoid inventing one mandatory-field rule for every food category. However, allowing an empty optional allergen list cannot establish that a product is allergen-free. Requiring all optional fields universally could also produce irrelevant or misleading entries. A category/selling-method policy that distinguishes unknown from confirmed information is the proposed alternative.

**Coverage and assumptions.** Basic input checks are **Complete**. Food-information applicability is **Partial**. Category rules, evidence checks, chronology and customer-facing disclosure validation are **Missing**. `published=true` means the implemented listing checks passed, not that food-information compliance was established.

**Lifecycle responsibility.** Proposed review: catalogue support with the marketplace quality role and producers. Confirm applicable requirements using the food-business guidance, agree representative product cases, then test unknown, missing and confirmed information. This register does not determine the legal obligations for an unspecified product or selling method.

## LESP-05: accessible product and stock updates

C01 links accessible participation to producers in SD `D18` and SR `PRODUCER_T4` and `PRODUCER_Q`. The strategic `Task_F1` and `Task_F2` lead to operational `F1_Submit`, `F1_Edit`, `F1_ReviewPending` and `F2_EnterStockChange`. The [four Forms](../../models/sprint3/forms/) use labelled fields, explicit choices and validation. [Static model tests](../../tests/test_sprint3_models.py) check the follow-up decision and result fields.

The [6 December walkthrough](evidence/tasklist-accessibility-2026-12-06.md) exercised all four Forms in the final deployment using a keyboard and NVDA. The reader announced the missing F1 product name, the conditional verification result field when focused, the correction table instruction and the F2 minimum-quantity error. The operator corrected the entries and completed both processes. The [earlier Tasklist walkthrough](evidence/tasklist-manual.json) preceded the final merge-gateway change.

The initial walkthrough found that F2 quantity errors left focus on the submit button and NVDA described F1's selectors as edit fields. The [retest](evidence/tasklist-accessibility-2026-12-06.md#retest-after-the-two-accessibility-fixes) confirms that the native F1 radio groups announce role and selection state. At the local Tasklist URL provided by the Sprint 3 launcher, F2 now returns focus to invalid quantity after either submit action, where NVDA reads the associated error. A date-only error follows Tasklist's existing behaviour.

**Coverage.** Keyboard and NVDA checks are complete for the four recorded Forms and actions. Broader accessibility remains partial. Representative-producer testing, other reader/browser combinations and the behaviour after any accessibility changes remain open.

Producer support and the Form maintainer should review the two findings, then retest error recovery and the conditional field with representative producers where available.

## LESP-06: accurate updates and accountable recovery

**Evidence and traceability.** R7-R10 and design concern A01; SD `D03`/`D04`/`D09`; SR `INV_T2`, `INV_T3`, `INV_Q1` and `INV_Q2`; strategic `Task_F2`/`Task_Visibility`; operational `F2_Order`, `F2_Save`, `F2_Saved` and `F2_Sync`, plus cross-pool send tasks. The reused store checks versions and journals committed results; the S3 worker/store record uncertain delivery and operator reconciliation. [Boundary evidence](evidence/boundaries-engine.json) covers duplicate/conflicting changes. [Worker recovery](evidence/worker-recovery-engine.json) checks one process exit after commit and before job completion. Unit tests cover uncertain delivery and reconciliation; they are not a real-engine network-failure campaign.

**Decision and alternative.** Reject stale updates and replay committed results rather than silently overwrite or deduct twice. Treat an ambiguous send as an incident rather than blindly resend or infer acceptance from HTTP 400. These choices protect accuracy but delay completion and require operator work, matching the SR accuracy/promptness tension.

**Coverage and assumptions.** The named version/replay and controlled-exit checks are **Complete**. Wider recovery is **Partial**; production monitoring, authorised operators and broader network/failover verification are **Missing**. There is no distributed exactly-once transaction. Workers and their engine instances must share the matching database; resetting the engine requires a fresh matching store.

**Lifecycle responsibility.** Proposed review: inventory operations and the runtime operator. For uncertainty, inspect the receiver and record evidence before reconciliation; for extension, test delayed delivery, process/database restarts and projection recovery. Operator authority and response targets remain unagreed. Detailed recovery commands and limits are in the [runtime instructions](../../src/sprint3_runtime/README.txt).

## Source basis and review status

- [ICO: data minimisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/) informs LESP-01/02: assess what data is needed for the stated purpose.
- [FSA: allergen guidance for food businesses](https://www.gov.uk/government/publications/allergen-guidance-for-food-businesses) informs LESP-04: establish the applicable food-information responsibilities before claiming compliance.
- [W3C WAI: form notifications](https://www.w3.org/WAI/tutorials/forms/notifications/) informs LESP-05: make errors and correction instructions discoverable.
- [Camunda: error events](https://docs.camunda.io/docs/components/modeler/bpmn/error-events/) informs LESP-06: distinguish a business response from technical failure handling.

These sources guide design review; they do not certify the prototype. Existing execution records establish the stated scenarios only. The walkthrough records an operator check with fictional inputs. Policy choices, review responsibilities, representative-user results and approvals remain open unless separately recorded. No reviewer, signature or acceptance decision has been prefilled.
