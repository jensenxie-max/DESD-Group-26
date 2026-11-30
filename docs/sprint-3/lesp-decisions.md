# Sprint 3 LESP design decisions

This register links issues to the current prototype. It records design decisions and limits; it is not a certification of legal compliance or a record of user research.

| Issue | Design response and trade-off | Verification and remaining work |
|---|---|---|
| Producer privacy and access | Reject a stock-context request whose supplied producer does not own the product; return no stored product fields. Evidence uses fictitious producers and products. Restricting returned data reduces disclosure, while incident diagnosis still needs correlation identifiers. | Context-rejection unit and real-engine cases check unchanged storage and a completed rejection route. Supplied identity remains forgeable by a trusted caller; authenticated identity and access policy are later work. |
| Personal data in logs and stored evidence | Use request/product identifiers for execution tracing. The current code records structured variables, including producer IDs and free-text follow-up notes. Operational evidence must be limited to its stated purpose and access. | Demonstration notes contain no real customer information. There is no automated retention/deletion policy yet. Define retention, access and deletion requirements before using personal data. |
| Certification truthfulness | Distinguish invalid certification from unavailable verification. Unavailable results cannot publish a claimed organic product. Retry records a new simulated attempt; cancellation remains unpublished. This protects the meaning of the claim but may delay listing. | Pending retry/cancel and invalid-then-correction cases check the process and persistent status. The provider is a fixture, explicitly labelled in the Form and runtime; external assurance is not claimed. |
| Food information and allergens | Collect the relevant product information; do not equate an empty optional field with verified absence of a food-safety issue. Applicable requirements depend on food category and selling method. | The prototype has no complete category-specific applicability policy. Agree the policy and distinguish unknown from confirmed information before claiming customer-facing food-information compliance. |
| Accessibility and differing digital ability | Preserve the existing submission/correction Forms and give the follow-up task a clear decision, simulated outcome and explanation. Explicit quantity/date labels reduce ambiguity. | Required-field and binding checks are automated. Keyboard, screen-reader and representative-producer usability checks remain to be performed; static layout is not proof of accessibility. |
| Accuracy, promptness and accountability | Version checks preserve a concurrent update. Expected context rejections end explicitly; ambiguous transport delivery becomes an incident rather than an unverified resend. Every follow-up state transition is retained. | Retry/replay and controlled worker-exit tests cover specific cases. Operator reconciliation can delay completion and relies on checking actual receiver evidence. Production monitoring, authorised operators and wider failure testing remain open. |

## Source basis

- [ICO: data minimisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/) — only process personal information adequate, relevant and necessary for a defined purpose.
- [FSA: allergen guidance for food businesses](https://www.gov.uk/government/publications/allergen-guidance-for-food-businesses) — identify applicable food-information responsibilities rather than assuming one rule for every product.
- [W3C WAI: form notifications](https://www.w3.org/WAI/tutorials/forms/notifications/) — clear error identification and instructions for correction.
- [Camunda: error events](https://docs.camunda.io/docs/components/modeler/bpmn/error-events/) — distinguish a modelled business response from technical retry/incident handling.

The sources inform the decisions above. Open items remain open; no reviewer, approval, signature or user-test result has been prefilled.
