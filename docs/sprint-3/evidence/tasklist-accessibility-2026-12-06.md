# Sprint 3 Tasklist accessibility walkthrough

**Date:** 6 December 2026 (UTC+8). **Scope:** one scripted operator walkthrough using fictional records on Windows 11 23H2, Microsoft Edge 146.0.3856.84, Camunda Run 8.10.9 and portable NVDA 2026.3.2.

The run used the GitHub `main` snapshot [`0b3232c`](https://github.com/jensenxie-max/DESD-Group-26/commit/0b3232c19bc6fa9144a87d0623503e458bcf9377) and the resources in the [execution manifest](../../../models/sprint3/execution-manifest.json). Local deployment `2251799813685324` registered all four process definitions and all four Forms at version 1 in a fresh store. The launcher created the tasks. Tasklist supplied the form inputs and completions.

## Observations

| Form | Actions and expected behaviour | Observed keyboard and NVDA result |
| --- | --- | --- |
| `F1-Product-Details.form` | Tab to Product name, clear it and attempt submission. Find the failure, restore the name and submit. | In the keyboard-only check, `Submit details` kept focus and the form showed the required-field message and an error summary. With NVDA active, pressing Enter from the empty name field left focus there. NVDA spoke the inline error and named the field in the summary. The restored name was accepted. |
| `F1-Verification-Follow-up.form` | Reach Follow-up action by Tab, select Retry verification, then reach the conditional result field. Select Invalid certificate using Down and Enter and enter a fictional note. | Enter selected the initially highlighted Retry verification. The outcome field appeared and was the next Tab stop. NVDA spoke the selected retry, named the outcome field on focus and spoke the chosen Invalid certificate. The two selectors were announced as edit fields, so their select behaviour and the highlighted option were less explicit in the recorded output. Submitting created the producer correction task. |
| `F1-Correct-Product-Details.form` | Find the Details to correct table and the Certification reference field. Replace the fictional reference with `DEMO-VALID` and resubmit. | NVDA read the table headers, `certificationReference` and the correction instruction in browse mode. Tab reached the certification field and Resubmit details. The product was published after the corrected fixture was reverified. |
| `F2-Stock-and-Sale-Dates.form` | Try `-1` in New quantity, then find and correct the error, keep both sale dates and submit `6`. | Focus stayed on Submit stock update after the invalid attempt. Shift+Tab moved through the two date fields back to quantity. NVDA spoke the minimum error, including when the invalid quantity field regained focus. Tab reached the date fields and submission again. Tasklist showed Task completed after the corrected submission. |

## Selected NVDA speech

These are selected phrases from NVDA's actual input/output log. Voice-switch commands, run-specific identifiers and unrelated desktop output are omitted.

| Form | Spoken phrases |
| --- | --- |
| F1 product | `Product name`, `edit`, `required`. On failed validation, `Field is required.` and `Review 1 field: Product name`. |
| F1 follow-up | `Retry verification`. When reached by Tab, `Simulated provider outcome`, `edit`, `blank`. On selection, `Invalid certificate`. |
| F1 correction | `Details to correct`, `table`, `What to change`, `certificationReference`, `Correct the certificate evidence or remove the unsupported claim, then resubmit.` |
| F2 stock | `New quantity (whole units)`, `edit`, `required`, `invalid entry`, `Field must have minimum value of 0.` On completion, `Task completed`. |

## Engine outcome and scope

- All four process instances reached `COMPLETED` with `hasIncident=false`. F1 producer `2251799813685335`, F1 marketplace `2251799813686767`, F2 producer `2251799813688023` and F2 marketplace `2251799813688037`.
- Certification follow-up recorded `pending`, `retrying`, `correction_required`, `verified` and `resolved`. The provider results were simulated.
- Stored stock changed from 10 at version 0 to 6 at version 1. The customer-availability projection reached version 1. Sale dates stayed 1–31 December 2026.
- The run covers the listed actions in one browser and reader combination. Representative-producer testing, other assistive technology configurations and a comprehensive accessibility evaluation remain open.

The [earlier Tasklist walkthrough](tasklist-manual.json) predates the final verification-merge gateway revision. The [26 November engine validation](https://github.com/jensenxie-max/DESD-Group-26/blob/de7b3c351c74b02222500bbbc93d5bd1132b6c6e/docs/sprint-3/evidence/engine-validation.json) separately records automated completion of genuine user tasks through REST. The [W3C form notification guidance](https://www.w3.org/WAI/tutorials/forms/notifications/) informed the error checks.

## Retest after the two accessibility fixes

**Date:** 6 December 2026 (UTC+8). The retest used the same Windows, Edge, Camunda Run 8.10.9 and NVDA setup. It opened the local Tasklist address printed by `tools/run_sprint3_manual.py --pending`. Camunda deployment `2251799813688809` registered the four process definitions and Forms at version 2.

| Check | Actual result | Selected NVDA output |
| --- | --- | --- |
| F1 Follow-up action | Tab reached the first radio. Space chose Retry verification. Down checked Close without publication and hid the result group. Up returned to Retry verification and restored the result group. | `Retry verification`, `radio button`, `checked`, `required`, `1 of 2`. |
| F1 Simulated provider outcome | Tab reached the first outcome. Down checked Invalid certificate and Up checked Verified. The task submitted with Verified and the workflow opened the stock task. | `Invalid certificate`, `radio button`, `checked`, `required`, `2 of 3`. `Verified`, `radio button`, `checked`, `required`, `1 of 3`. |
| F2 Submit stock update with `-1` | Enter on Submit stock update returned focus directly to the invalid quantity input. The value stayed visible for correction. | `New quantity (whole units)`, `edit`, `required`, `invalid entry`, `Field must have minimum value of 0.` |
| F2 Complete Task with blank quantity | Enter on Complete Task also returned focus to quantity. The required error remained visible and the task stayed open. | `New quantity (whole units)`, `edit`, `required`, `invalid entry`, `Field is required.` |
| F2 date-only error and valid submit | With quantity `6` and the start date empty, the form reported the date error and focus stayed on Submit stock update. With the existing dates restored and quantity `6`, the form completed. | `Review 1 field: Sale start date`. After the valid submission, `Task completed`. |

The verified fixture resolved F1. The four retest instances reached `COMPLETED` with `hasIncident=false`. F1 producer `2251799813688820`, F1 marketplace `2251799813689356`, F2 producer `2251799813689879` and F2 marketplace `2251799813689893`. Stock changed from 10 to 6 and from version 0 to 1. The sale dates stayed 1–31 December 2026.

The focus recovery was tested at the launcher-provided local Tasklist address. The radio controls are part of the deployed F1 Form. Earlier walkthrough and engine records remain dated evidence of the earlier form versions.
