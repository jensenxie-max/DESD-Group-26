# Sprint 3 — technical baseline

This iteration extends product listing and inventory management. Sprint 2 models, code and dated evidence remain unchanged. Use the resources under `models/sprint3/` and the `sprint3_runtime` package for this iteration.

## Revised diagrams

| Diagram | Files |
| --- | --- |
| Strategic BPMN | [Editable BPMN](../../models/strategic/Strategic-BPMN-colour-layout.bpmn) · [PNG](../../models/strategic/Strategic-BPMN-colour-layout.png) · [SVG](../../models/strategic/Strategic-BPMN-colour-layout.svg) |
| F1 product listing | [Editable BPMN](../../models/sprint3/presentation/F1-Sprint3-layout.bpmn) · [PNG](../../models/sprint3/presentation/F1-Sprint3-layout.png) · [SVG](../../models/sprint3/presentation/F1-Sprint3-layout.svg) |
| F2 inventory and availability | [Editable BPMN](../../models/sprint3/presentation/F2-Sprint3-layout.bpmn) · [PNG](../../models/sprint3/presentation/F2-Sprint3-layout.png) · [SVG](../../models/sprint3/presentation/F2-Sprint3-layout.svg) |
| i* SD with F1/F2 highlighted | [PNG](../../models/istar/presentation/SD-F1-F2-Focus.png) · [SVG](../../models/istar/presentation/SD-F1-F2-Focus.svg) |
| i* SR for F1 | [PNG](../../models/istar/presentation/SR-F1-Partial.png) · [SVG](../../models/istar/presentation/SR-F1-Partial.svg) |
| i* SR for F2 | [PNG](../../models/istar/presentation/SR-F2-Partial.png) · [SVG](../../models/istar/presentation/SR-F2-Partial.svg) |

The strategic revision highlights the order path and keeps weekly settlement and quality response independently triggered. It preserves the earlier [strategic baseline](../../models/strategic/README.md) as a reference. The F1/F2 BPMN copies change diagram layout only. Run the demonstrations with the resources in the [execution manifest](../../models/sprint3/execution-manifest.json). The SR extracts complement the [complete i* model](../../models/istar/README.md).

## Start and demonstrate

Python 3.10+ and the configured Camunda Run 8.10.9 installation are required. Double-click `Run-Sprint3.cmd` on the configured Windows computer. It deploys both processes and all four Forms, starts the worker and waits for actual Tasklist input. Open the Tasklist URL printed by the launcher and sign in with the configured demo account. This local URL enables focus recovery for invalid F2 quantity submissions during the walkthrough. Complete product submission, then change the new stock task from 10 to 6. Inspect completed instances in Operate and `work/sprint3-manual-latest.json`.

To include the verification follow-up form:

```powershell
$env:PYTHONPATH = 'src'
python tools/run_sprint3_manual.py --pending
```

Submit the simulated organic claim `DEMO-UNAVAILABLE`. The marketplace creates a verification follow-up user task. Select retry with a controlled simulated provider result, or cancel. Retry invokes verification again; cancellation closes the request without publication. An invalid retry still requires producer correction.

For CLI usage, variables, message recovery and configuration, see [runtime instructions](../../src/sprint3_runtime/README.txt).

## Final review preparation

- [Task 2 integration](task2-integration.md) describes the current component interfaces, data ownership and proposed integration checks.
- [Strategic BPMN review](strategic-bpmn-review.md) records the tutor's feedback on the retained Sprint 1 baseline and the checks for the revision.

## Behaviour

- F1 records the pending follow-up, its responsible business role, timestamps and state transitions. Successful reverification/publication resolves it; cancellation closes it without creating a published product.
- F2 missing-product and owner-mismatch cases return a context-rejection message. The producer process finishes instead of waiting indefinitely for stock context. Rejected responses contain no stored product data and cannot reach stock persistence.
- Processes end in `_S3`; message names begin with `S3 `; worker types are `desd.s3.business` and `desd.s3.message`. This isolates the iteration from existing Sprint 2 deployments.
- The business-operation journal replays committed results after worker restart. The transport outbox records prepared, in-flight, accepted and uncertain delivery states. An ambiguous delivery requires operator verification; an HTTP 400 is not treated as proof of acceptance.
- F1/F2 diagrams use the same executable resources that are deployed locally. Their SVG exports are presentation views, not execution evidence.

## Reproduce checks

Start the configured Camunda engine and finish any active Sprint 3 walkthrough. From the repository root, run the scenarios and then verify the saved results. The date is the business date used by the scenarios.

```powershell
$env:PYTHONPATH = 'src'
python tools/run_sprint3_validation.py --date 2026-12-07
python tools/verify_sprint3_delivery.py
```

The validation command deploys both BPMN files and all four Forms, creates a fresh SQLite database and completes actual user tasks through REST. The [worker recovery record](evidence/worker-recovery-engine.json) follows a job across two workers. The first exits after committing the stock change, and the second finishes the same job without applying the change twice. Any worker diagnostic output stays in the run's local `work/` directory.

On 7 December 2026 (UTC+8), the [Camunda Run 8.10.9 validation](evidence/engine-validation.json) passed all 12 scenarios and 75 assertions. All 50 recorded process instances completed without incidents. The deployed [verification follow-up Form](../../models/sprint3/forms/F1-Verification-Follow-up.form) uses radio buttons for the decision and the simulated provider outcome. Its SHA-256 begins with `ccfa2688f112` and matches the engine summary.

The [delivery check](evidence/delivery-check.json) matched the saved run to its source files, checked the generated models and passed all 87 Python tests. The engine summary records hashes for the BPMN files, Forms and Sprint 3 runtime Python files. Its hash list excludes reused Sprint 2 dependencies and the validation script. The [26 November evidence](https://github.com/jensenxie-max/DESD-Group-26/tree/de7b3c351c74b02222500bbbc93d5bd1132b6c6e/docs/sprint-3/evidence) remains available for comparison. See [traceability](traceability.md) and [LESP decisions](lesp-decisions.md) for the requirements and design decisions.

For UI behaviour, the [6 December Tasklist retest](evidence/tasklist-accessibility-2026-12-06.md#retest-after-the-two-accessibility-fixes) records keyboard and NVDA checks of the revised radio controls and focus recovery for invalid stock quantities. The [earlier Tasklist walkthrough](evidence/tasklist-manual.json) and its [follow-up screenshot](evidence/tasklist-follow-up.jpg) show the previous Form and predate the verification-merge gateway revision.

## Cloud models

The [Sprint 3 - BPMN and Forms](https://hub.camunda.io/workspaces/6cff561b-29d5-4c4a-9bc7-dc15b15e3de3/projects/82f487f8-5865-49bb-8455-733bf3af2b7c/folders/86263f2b-fd25-4bcb-8c99-a69f94431008) contains both diagrams and four Forms. [F1](https://hub.camunda.io/diagrams/f736c0da-54fd-4605-9364-578acc0b2c96--f1-sprint3) and [F2](https://hub.camunda.io/diagrams/334bc78a-0daf-487c-8aa5-cc8d9fd39aad--f2-sprint3) each showed Problems 0 in the cloud modeling check. Cloud import is separate from the local engine deployment recorded above. The superseded initial F1 import was moved to Recently deleted on 1 December 2026.

The [F1 screenshot from Camunda Web Modeler](evidence/camunda-f1.jpg) shows the producer submitting product details and waiting for the marketplace response. The Problems panel shows zero issues for that model check.

## Reproducibility and retained limits

Keep each worker and its associated engine instances on the same database. The manual and validation entry points share an exercise lock: finish one before starting the other. Stop a separately launched CLI worker before either harness. New validation runs use unique request/product IDs and a fresh store. Resetting the engine requires a fresh matching database because job keys can be reused. Running separate workers against different databases for the same job type is unsupported.

Certification remains a controlled fixture. Selecting a result in the follow-up form represents a simulated provider response, not approval from a real certifier. Producer identity and confirmed orders are supplied classroom inputs; ownership comparison is not authentication. Seasonal checks remain explicitly triggered. Category-specific food-information rules and stock-unit policies need business confirmation.

The controlled interruption case verifies one failure window. It does not establish a distributed exactly-once transaction, comprehensive network recovery or production failover. A transport incident remains visible until the underlying condition is repaired and its evidence reviewed. No independent member review or final assessment submission is asserted by this technical package.
