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

The [earlier Tasklist walkthrough](tasklist-manual.json) predates the final verification-merge gateway revision. The [engine validation summary](engine-validation.json) separately records automated completion of genuine user tasks through REST. The [W3C form notification guidance](https://www.w3.org/WAI/tutorials/forms/notifications/) informed the error checks.
