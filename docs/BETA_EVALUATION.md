# Lab 11 | Independent beta evaluation

**Status as of 2026-12-18.** Evaluation materials are ready. Independent testing begins after reviewer access is assigned and participants return observations. The live Site uses custom access and supports external viewer invitations. The access check returned zero external viewers. Record recruitment and outcomes as they occur.

## Pilot design

Start with three to five reviewers who did not build the platform. Seek a mix of healthcare operations, public health or analytics experience. Assign sequential codes such as R01 and keep the private contact roster apart from responses. Give participants the worksheet without the scoring key. Ask for voluntary participation before testing and separate affirmative permission before attributing any quotation. Share only de-identified summaries and keep raw responses outside Git. For formal research or publication, confirm the applicable institutional review process before recruiting for that purpose.

Invite reviewers with viewer access using their authorized account emails. Verify access with a reviewer account before scheduling sessions. Record the tested release (initially L10-v1), reviewer code, broad role, access result and session date. Use the same task wording for every session and record help given. [Reviewer worksheet](BETA_REVIEWER_TASKS.md)

## Coordinator scoring key

| Task | Expected result for L10-v1 |
|---|---|
| T1 | 5,755,514, June 2026 final Medicaid-only enrollment, all ages |
| T2 | NY medical assistance, FY2025, $97,609,409,887 in main net spending. Accept the dashboard's rounded $97.61B where applicable. The filtered CSV should contain the exact amount. |
| T3 | AAB-AD Adult Core Set measure. Accept any displayed variant with its exact status and definition. Missing or suppressed rates should be interpreted as unavailable. |
| T4 | Comparable discharge data are unavailable for NJ in this beta. NY displays 2024 adult and pediatric cohorts. The cost figure estimates hospital costs for discharges with Medicaid as primary expected payer. |
| T5 | $200,327,429,546, FY2024, five-state medical assistance, CMS-64. FY2027 should receive an in-scope years message without a spending figure. |
| T6 | Hospital cost WAPE 73.07%. Accept an explanation of high prediction error, NY-only coverage or limited applicability for individual estimates. |
| T7 | A JSON file downloads with a rating and release version. The reviewer delivers it manually. |

For each task, record outcome and accuracy independently. Accuracy is correct, partially correct, incorrect or unscorable. Report unaided completion as correct unaided completions divided by attempted tasks (exclude skipped tasks and report their count). Report answer correctness separately among scorable answers. For assistant results, score amount, geography, period and source, plus refusal behavior on the unsupported year. Summarize usability as median, range and response count. Report access failures separately from task failures. Keep small-sample findings descriptive.

Use one private row per reviewer and task with fields `reviewer_code, release, task_id, outcome, accuracy, observed_answer, assistance, notes`. Keep rating and session duration at reviewer level. Record each issue with task, observed behavior, expected behavior, frequency and severity. Prioritize confidently incorrect figures or misleading scope labels before usability polish. Recheck affected tasks after fixes with fresh reviewers where possible. In the final evidence summary, state sample size, recruitment, release, dates, task results, changes and limitations. This pilot evaluates usability and answer interpretation. Clinical outcomes and policy impact require separate evidence.

## Invitation draft

**Subject** Invitation to review the Care Gap Analytics research beta

I’m inviting you to spend about 20 minutes evaluating a research dashboard for public Medicaid data. You’ll try a few tasks involving enrollment, spending, quality measures and hospital utilization, then report what worked and what was unclear. Participation is voluntary. Please use the reviewer code I provide and omit patient or personal information. I may summarize feedback without your name in project documentation. If you’re interested, please reply with the email associated with the ChatGPT account you would use for the beta.
