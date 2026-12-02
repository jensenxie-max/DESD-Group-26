# Task 2 integration readiness

Sprint 3 provides a deployable product listing and inventory workflow. The Task 2 extensions below are proposals and depend on the scope the group agrees.

Assessment context: [Sprint 3 rubric, assessment brief p.16](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/document/_13162430_1?view=content&state=view) and [components and interfaces teaching slides](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/file/_13380502_1?courseId=_385767_1).

## Current components and interfaces

The implementation is a Camunda process application with a Python worker and local SQLite storage. The Python modules below are logical components within that runtime, not independently deployed services.

| Component | Provides | Depends on |
|---|---|---|
| [F1/F2 BPMN and Forms](../../models/sprint3/README.md) | Human tasks, decisions, cross-participant messages and service-task orchestration | Deployment-bound Forms, process variables and the contracts in the [execution manifest](../../models/sprint3/execution-manifest.json) |
| [S3 Worker](../../src/sprint3_runtime/worker.py) | Dispatch for `desd.s3.business` and `desd.s3.message`; message payload allowlists; delivery observations | Camunda REST client, business handlers, store and manifest. The action header must match the BPMN element ID |
| [Business handlers](../../src/sprint3_runtime/business.py) | `execute(action, variables, operation_id)` through the reused runtime; verification follow-up and stock-context decisions | [Existing handlers](../../src/sprint2_runtime/business.py), [listing rules](../../src/sprint2_demo/f1.py), [inventory rules](../../src/sprint2_demo/f2.py) and store methods |
| [Store](../../src/sprint3_runtime/store.py) | Products, operation replay, follow-up history and message outbox | [SQLite transaction and version handling](../../src/sprint2_runtime/store.py). A business write and its operation result commit in one local transaction |
| [Camunda client](../../src/sprint3_runtime/api.py) | Reused REST operations for deployment, process start, task completion, jobs and messages | [Camunda REST implementation](../../src/sprint2_runtime/api.py); engine URL and credentials from configuration |

Separating pure business rules from orchestration makes rule changes testable without an engine. The manifest centralises deployed message names and allowed fields. S3 depends on both `sprint2_runtime` and `sprint2_demo`; retain all three packages when packaging or extending it.

## Product lifecycle and data responsibility

The current hand-off is **F1 publication → stored product → F2 update → local customer-availability projection**. F2 is started separately with the published `productId`; F1 does not automatically start F2.

| Stage | Data responsibility and invariant |
|---|---|
| F1 submission and verification | Producer Forms collect `details`; handlers validate them. A claimed organic certificate must be verified before publication. Unavailable verification remains unpublished; support can retry or cancel |
| `F1_Publish` | Inserts a new product with `productId`, `producerId`, `version: 0` and `processedChangeIds: []`, together with validated product fields. Reusing an existing product ID is rejected; stock changes belong to F2 |
| `F2_Load` and input | Loads the authoritative stored product and its version. Producer requests must match its owner before the stock Form opens. A supplied product object is not the authority |
| `F2_Save` | Re-evaluates the update against the current stored product. An accepted new change increments `version`; an order records its `changeId`. F2 inherits `published` and cannot approve a listing |
| `F1_Availability` / `F2_Sync` | Updates `customer_availability` from stored state. The returned view is `{productId, version, available}`; older versions cannot overwrite a newer projection |

`available` requires publication, positive quantity and an inclusive selling-date window evaluated against explicit `businessDate`. Product persistence and projection synchronisation are separate tasks, so the projection can temporarily lag a committed product. It is currently a local table, not a customer-facing catalogue API.

## Current data contracts and outcomes

Business requests use nonblank `requestId` and `productId`, plus a real `businessDate` in `YYYY-MM-DD` format. Producer operations also require `producerId`. `requestId` correlates messages; it is not a global business idempotency key. Send jobs use their job key as `messageId`, and local business replay uses `job:<jobKey>`.

| Contract | Current fields and meaning |
|---|---|
| F1 `details` | Required nonblank `name`, `description`, `category`, `farmOrigin`; finite nonnegative numeric `price`; nonnegative integer `quantity`; ordered `startDate`/`endDate`. `organicClaim` is boolean, defaulting to false; a true claim requires `certificationReference`. Optional `harvestDate`, `bestBefore` and `allergens` receive format checks, not a complete category-applicability assessment |
| Producer stock update | `update.source: "producer"`, `producerId`, `expectedVersion`, and one or more of `quantity`, `startDate`, `endDate`. Quantity replaces the total; it is not a delta. The Form supplies `producerQuantity`, `producerStartDate`, `producerEndDate`; BPMN maps these into `update` |
| Order stock update | `update.source: "order"`, `expectedVersion`, `confirmed: true`, nonblank `changeId`, positive integer `deduction`. A valid repeated change ID for that product returns `duplicate` before the version check and does not deduct again |
| Seasonal update | `update.source: "season-check"` and `expectedVersion`; the envelope supplies `businessDate`. Reassesses availability without changing quantity or selling dates |
| Context response | `contextAvailable`, `contextError`, `status`, `errors`, `product`, `loadedVersion`, `update`. Missing-product and owner-mismatch responses use `context_rejected`, clear product/version data and prevent stock entry |

The manifest defines each message's exact name, sender, receiver and field allowlist; it is not a complete schema validator. Source-specific inventory rules reject unexpected update fields. Preserve existing outcome spelling at an adapter boundary: F1 uses `correction_required`; F2 rules use `correction-required`, `rejected`, `duplicate`, `conflict`, `invalid-product` and `applied`. Field errors carry `field` and `message`, with `code` where supplied by the rule.

Expected business errors follow modelled correction or rejection routes. Invalid invocation contracts, corrupt storage and infrastructure failures require technical diagnosis. An uncertain message becomes an incident. The operator checks receiver or transport evidence before reconciling delivery, since broker acceptance only confirms receipt by the broker. SQLite and Camunda commit independently. [Runtime recovery procedure](../../src/sprint3_runtime/README.txt)

### Worked inventory hand-off

Suppose F1 has published a product with quantity `10`, version `0` and sale dates inclusive of the business date. The F2 form loads version `0`. Its output eventually gives `F2_Save` the following business variables, shown with example identifiers.

```json
{
  "requestId": "f2-example",
  "productId": "example-carrots",
  "producerId": "demo-producer",
  "businessDate": "2026-11-26",
  "update": {
    "source": "producer",
    "producerId": "demo-producer",
    "expectedVersion": 0,
    "quantity": 6,
    "startDate": "2026-11-01",
    "endDate": "2026-11-30"
  }
}
```

If the version is still current, the result has `status: "applied"` and `commitConfirmed: true`. The saved product has quantity `6` and version `1`. `F2_Sync` then returns `{ "productId": "example-carrots", "version": 1, "available": true }` in `customerAvailability`. If an intervening change has already advanced the product version, `F2_Save` returns `conflict` with `commitConfirmed: false`. The incoming save leaves the newer product intact. These are internal workflow values a Task 2 adapter can map to its own client contract. [Successful hand-off](evidence/happy-engine.json) · [Version conflict evidence](evidence/boundaries-engine.json)

## Proposed extension points

| Boundary | Current implementation | Proposed Task 2 integration, subject to agreed scope |
|---|---|---|
| Certification | Named fixtures and an explicit simulated follow-up outcome | Introduce a provider adapter returning `verified`, `invalid` or `unavailable`. Specify timeout, response validation and evidence identifiers; preserve correction versus temporary unavailability. Production input must not let the producer choose the provider result |
| Identity and access | Supplied classroom producer ID and ownership comparison | Resolve the producer from authenticated identity and enforce permission at the request boundary. Keep the stored owner authoritative; do not trust an editable ID or Form field |
| Orders | Supplied `confirmed` flag and change ID | Translate an authoritative confirmed-order event into the existing order contract. Agree the event's identity, duplicate scope and treatment of cancellation/refund separately; these are not implemented |
| Scheduling | Explicit seasonal invocation | Add a scheduler that supplies an agreed business date and current version. On conflict, reload and reassess; do not repeat an old decision blindly |
| Catalogue consumer | Local availability projection and inspection commands | Add a read interface or publish a versioned availability event. Agree freshness and reconciliation requirements; expose approved catalogue fields rather than the full worker/store snapshot |

Prefer adapters around these boundaries so transport or provider changes do not require rewriting listing and inventory rules. Currency, stock units, food-category policy, time-zone policy and personal-data retention still require business decisions; current demonstration conventions should not silently become external contracts. Related trade-offs are recorded in [LESP decisions](lesp-decisions.md).

## Migration and acceptance gates

1. **Agree scope and ownership.** Record the Task 2 components, producers/consumers, authoritative fields and failure responsibilities. Extend the existing [requirement-to-model-to-code traceability](traceability.md) for each agreed change.
2. **Version the boundary.** Keep current S3 resources reproducible. Deploy both BPMN files and all manifest Forms together. For incompatible process/message/payload changes, use a separate contract namespace or an explicit migration plan; a new deployment does not migrate active instances. Product `version` is an optimistic concurrency counter, not a schema version. Define schema migration and rollback separately if storage changes.
3. **Preserve execution state.** Keep a worker and its active instances on the matching database. Check for unfinished S3 jobs and separately launched workers before switching stores; a local exercise lock does not isolate jobs across engines or checkouts. An engine reset needs a fresh matching store because job keys may be reused.
4. **Verify adapters and the complete chain.** Retain current validation/rejection tests, then test the new boundary's malformed responses, timeouts and retries. In the real engine demonstrate publication followed by F2 change and matching projection; cancellation must leave no published product. Verify duplicate order handling, stale-version rejection and projection recovery after interruption. Exercise an actual uncertain delivery, reconcile from receiver evidence and confirm completion without a duplicate effect.
5. **Record the final version.** Re-run the final Forms in Tasklist, retain instance IDs and before/after state, and identify all executed resources, reused modules and adapter versions. The existing [engine summary](evidence/engine-validation.json) records 12 scenarios and 75 assertions; the [Tasklist record](evidence/tasklist-manual.json) is a separate UI run. Their scope and the final-gateway UI limitation are stated in the [Sprint 3 baseline](README.md). These records establish the current baseline, not acceptance of future adapters.
