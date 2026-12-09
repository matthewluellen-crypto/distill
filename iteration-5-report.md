# Distill, Iteration 5: Excel files, questions in files, and the coffee shop demo

Report on the build of December 8, 2026. Written from the files the build left behind. Nothing in the code or the projects was changed while writing it.

## 1. Summary

Iteration 5 taught Distill two new things and proved them together in one demo.

- **It can read Excel files now.** Drop an Excel workbook (.xlsx) in a project, and Distill reads every sheet, works out the numbers itself in plain Python, and never lets a model see more than 10 sample rows of a sheet. Old .xls files are turned away with a note saying how to save them as .xlsx.
- **It can ask you a question, through files.** When a request is unclear, Distill writes its question to a file, pauses, and waits. You answer by adding a short "Answers" section to your request and saving it. Distill picks up where it stopped. No chat window, no pop-up.
- **The demo puts both together.** A coffee shop workbook with two sheets, a short request, one question, one answer, and a checked dashboard at the end.

| Part | Result |
|---|---|
| Step 0: read everything before changing anything | Done. No contradictions; two gaps found and handled |
| Step 2: the Excel connector | Passed |
| Step 3: questions in files | Passed, with two caveats (see section 4 and section 11) |
| Prototype: the coffee shop demo | Passed |
| Older CSV path still works | Passed: the big-file totals are identical before and after |
| Independent number check, both Excel dashboards | Every number matched |

The two caveats on step 3, in short: the test where you never give a usable answer did stop the run as designed, but the automatic check on that one run recorded a failure (a missing question number in the report). The cause was fixed afterwards and the fix was checked on a copy, not in a fresh live run. And three of the test runs still show the marks of bugs that were found and fixed during the build. Section 11 lists every discrepancy.

## 2. Step 0: reading before changing

Before any file changed, the build read the hub, the loop, the CSV connector, the design notes, the three earlier build prompts, the roadmap and one finished test project, and wrote a short read report. It found no contradictions with the Iteration 5 instructions. It found two gaps:

| Gap found | What was done |
|---|---|
| A recipe (the hub's instruction for computing a number) could not say which file it reads. Only the first CSV in a project could ever be used. Excel needs several sheets, and a CSV next to a workbook. | Each recipe now names its source in square brackets, for example `revenue [input/shop.xlsx#Sales]: ...`. The recipe vocabulary itself did not change: it is word for word the same as before. |
| The hub that watches the projects folder was already running with the old code in memory, so new test projects would have run on the old loop. | The hub was stopped and restarted with the new code. It was restarted again after each later code fix, always when no run was in progress. |

## 3. Step 2: the Excel connector

### How an Excel file is read

- **An .xlsx file is a zip of small text files.** One lists the sheets, one holds each sheet's cells, one holds the text that cells point to (the shared strings), and one holds the number formats.
- **Each cell has a type:** text (stored once and pointed to, or stored in the cell), a formula's text result, true or false, an error, or a number. Error cells are reported as unreadable.
- **Formulas are never worked out.** Excel saves the last result of every formula, and Distill reads that saved result. A formula with no saved result is reported as unreadable. Nothing is guessed.
- **Dates are numbers in Excel**, counted in days. A cell counts as a date only when its number format is a date format, never because of a column name. Excel's old leap-year mistake is handled: day 60 would be February 29, 1900, a day that never existed, so it is reported as unreadable, and every later day is moved back by one. Workbooks that count from 1904 (the older Mac setting) are handled too. Every date comes out as YYYY-MM-DD.
- **Each sheet gets its own profile:** its name, row count, column names and types, up to 10 sample rows, which columns hold formulas, and any unreadable cells with the reason. A sheet with no header row, an empty first row, repeated column names, or no data is marked unusable with a plain reason. It is never skipped silently.
- **Old .xls files** (Excel's format from before 2007) are refused before any planning, with a note to save the file as .xlsx.

### How a recipe names its sheet

Each recipe line starts with a name, then the source in square brackets, then the steps, for example:

`revenue_by_product [input/office-sales.xlsx#Sales]: compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, desc)`

The part after # is the sheet name. A CSV is named by its file alone. With only one source the brackets may be left out. Each result records the source it came from.

### Verification

**The test dashboard (two sheets: Sales with 15 dated rows over November and December, Costs with a formula column).** The request asked for revenue by product from Sales, total cost by product from Costs, the date range and units per month. It passed. Every number on the page:

| What | Product or month | On the page (from the computed result) |
|---|---|---|
| Revenue | Notebook | 156.50 |
| Revenue | Pen | 147.70 |
| Revenue | Stapler | 92.40 |
| Revenue | Folder | 63.90 |
| Total cost | Notebook | 108.00 |
| Total cost | Pen | 67.50 |
| Total cost | Stapler | 50.40 |
| Total cost | Folder | 38.00 |
| Units sold | 2026-11 | 106 |
| Units sold | 2026-12 | 93 |
| First and last sale date | | 2026-11-03 and 2026-12-19 |

The total cost figures are the saved formula results in the file, and they match them exactly (section 7). Dates show as real dates. Both sheets were profiled. No model read the workbook.

**The refusal test.** A request for the 90th percentile price, which the recipe list cannot compute, stopped before anything was built, with a note naming what could not be computed. It also left two junk notes, caused by an older text-reading bug (section 11).

**The .xls test.** An old .xls file was refused before planning. No model was called and nothing was built. The note says: "input/old-sales.xls is an old Excel .xls file. Distill reads only .xlsx files, so it was not read. Open it in Excel, save it as an Excel Workbook (.xlsx), and put that file in input/ instead."

## 4. Step 3: questions in files

### How the pause and resume work

1. When the planner cannot plan without an answer, it writes numbered questions. Each says what is unclear, the options it can see, and what answer it needs.
2. The run stops. Its status says WAITING FOR ANSWERS, the pause is logged in the record of who handed what to whom, and nothing is put in the output folder. A paused run is a correct outcome, not a failure.
3. You answer by adding a section headed "## Answers" at the end of your request, one line per question number, and saving it.
4. The next run copies your answers next to the questions with the date, logs the resume, and the planner amends its plan instead of starting over. The amended plan begins with the questions and answers, so anyone reading it can see why the run went the way it did.
5. If an answer does not settle a question, the planner asks a follow-up the same way. After two rounds of follow-ups, the run stops and the report lists what is still missing.

### The question in the coffee shop run, and the answer

The planner asked:

> 1. You asked me to "rank the products by units", but two sheets in coffee-shop.xlsx have a column called "units", and they hold different numbers. In the Sales sheet, "units" is the number sold on each date (6 to 46 per row). Adding these up over November and December gives units sold per product. In the Costs sheet, "units" is one number per product (90 to 330, e.g. Latte 330), the units your cost sheet uses to work out total_cost. Which should I rank by? Please answer "Sales units" (units sold in Nov-Dec), "Costs units" (the cost sheet's units), or "both" (two separate rankings).

The answer, exactly as written in the request file:

```
## Answers
1. Sales. Rank them by units sold.
```

### The negative test: an answer that names a column that does not exist

The same unclear request ("Rank the products by units, highest first.") was answered with "Use the quantity column." There is no such column. The planner did not guess and did not build. It asked a follow-up:

> 2. Your answer said to use "the quantity column", but neither sheet in office-sales.xlsx has a column called "quantity", so I still can't tell which units you mean. The Sales sheet has the columns date, product, units and price. Its "units" is the number sold in each of 15 dated sales, so adding them up gives total units sold per product. The Costs sheet has the columns product, cost_per_unit, units and total_cost. Its "units" is one figure per product used to work out total_cost, for example Pen 150 and Notebook 60. Please reply with one word: "Sales" to rank products by total units sold, "Costs" to rank them by the units on the Costs sheet, or "both" to get two separate ranked tables.

### The two-round stop test

Three answers that settle nothing ("Use the quantity column.", "The blue one.", "I do not know.") were given in turn.

| Test run | What happened |
|---|---|
| First stop test | After the third answer the run stopped, as designed. Nothing was built. The report lists what is still missing. **But the automatic run check recorded FAIL**, because the still-missing question was listed without its number. The cause was fixed in the code afterwards, and the fix was checked on a copy of this run (it passed), not in a fresh live run. |
| Second stop test (same answers) | The planner did not ask a fourth time. It decided that asking again would not help, picked neither meaning, and built a page showing both rankings side by side, clearly labelled. The page passed its check. So the stop did not fire this time: whether a third unhelpful answer stops the run depends on the planner's judgement. |
| Negative test, later rounds | After "The blue one." got a third question, the answer "Not sure, you pick." handed the choice to the planner, which ranked by units sold and built a correct page. That run's status still reads "Step 2 of 3" because of a step-counting bug found during the build and fixed afterwards (section 11). |

### The automatic run checks

The hub checks each paused or resumed run itself, in plain Python. Results for the coffee shop run:

| Run | Check | Result |
|---|---|---|
| waiting (15:24) | work/questions.md exists with a numbered question | PASS |
| waiting (15:24) | status.md says WAITING FOR ANSWERS | PASS |
| waiting (15:24) | status.json says WAITING FOR ANSWERS | PASS |
| waiting (15:24) | nothing was written to output/ by this run | PASS |
| waiting (15:24) | conversation.md logs the pause, planner to you | PASS |
| resumed (15:25) | work/questions.md has the answers, marked answered with the date | PASS |
| resumed (15:25) | conversation.md logs the resume, you to planner | PASS |
| resumed (15:25) | work/plan.md was amended, not rewritten (earlier plan kept, amendment added) | PASS |
| resumed (15:25) | this run promoted output files | PASS |

Across all the step 3 test runs, every waiting check and every resumed check passed. The one recorded failure is the stop check described above.

## 5. Prototype: the coffee shop demo

**The request**, as a shop owner would write it:

> How did the shop do in November and December? Show me revenue for each product, the total cost per product from my cost sheet, and rank the products by units.

**The workbook** has two sheets. Sales: one row per product per sale day, 42 rows, with real Excel dates on seven days across November and December 2026. Costs: one row per product, with a cost per unit, a units figure, and a total cost column made of formulas whose saved results are in the file. The word "units" means units sold on one sheet and units costed on the other, which is why the planner had to ask.

**What happened:** the planner asked one question, the run paused, the answer went into the request file, the run resumed, built the dashboard, and passed its check.

**Revenue by product** (Sales sheet, units times price, sales dated 2026-11-01 to 2026-12-31):

| Product | Revenue | Share of revenue |
|---|---|---|
| Latte | $1,333.75 | 32.8% |
| Cappuccino | $827.25 | 20.3% |
| Drip Coffee | $781.00 | 19.2% |
| Croissant | $479.50 | 11.8% |
| Cold Brew | $365.50 | 9.0% |
| Blueberry Muffin | $282.75 | 6.9% |

**Total cost by product** (Costs sheet, the saved formula results; this sheet has no dates):

| Product | Total cost |
|---|---|
| Latte | $445.50 |
| Cappuccino | $240.00 |
| Croissant | $196.00 |
| Drip Coffee | $165.00 |
| Cold Brew | $104.50 |
| Blueberry Muffin | $99.00 |

**Products ranked by units sold** (Sales sheet):

| Rank | Product | Units sold |
|---|---|---|
| 1 | Drip Coffee | 284 |
| 2 | Latte | 274 |
| 3 | Cappuccino | 179 |
| 4 | Croissant | 137 |
| 5 | Blueberry Muffin | 87 |
| 6 | Cold Brew | 86 |

Cross-check against the values the report was asked to match: Latte revenue $1,333.75 (32.8%), Latte total cost $445.50, Drip Coffee 284 units sold. All three agree with the files.

**Effort, measured.** Each model call is logged with its size. Approximate tokens (characters divided by 4):

| Call | Role | Prompt | Response |
|---|---|---|---|
| planner | planner | ~2,151 | ~742 |
| planner-answers-1 | planner | ~3,311 | ~1,813 |
| builder-step-1 | builder | ~1,319 | ~265 |
| verifier-step-1 | verifier | ~2,381 | ~546 |

The page has no script in it: every number is written into the page itself. The dashboard covers only what the recipe list can compute; it shows no profit or margin.

## 6. Regression: the big CSV still gives the same totals

The same request ("Build me a dashboard of my best-selling products from my sales file.") on the same 100,000-row CSV, run before Iteration 5 (December 7) and after it, on the final code (December 8):

| Figure | Before Iteration 5 | After Iteration 5 | Same? |
|---|---|---|---|
| Total revenue | $4,133,327.60 | $4,133,327.60 | Yes |
| Total units | 650,291 | 650,291 | Yes |
| Rows (order lines) | 100,000 | 100,000 | Yes |
| Latte units | 59,003 | 59,003 | Yes |

**The totals are identical.** Both runs passed their checks, the page has no script, and no model read the CSV.

## 7. Independent number check

A separate checking script reads each Excel file straight from the zip with its own code (it shares nothing with the connector), works out every number a page could show, and compares each number on the dashboard with its own value. Rank positions (1, 2, 3...) are labelled as ranks, not data. "Weak" means the match is right but the label was not right next to the number on the page.

### The step 2 test dashboard

| On the page | Independent value | What it is |
|---|---|---|
| 156.50 | 156.5 | Sales: revenue sum for product=Notebook |
| 147.70 | 147.7 | Sales: revenue sum for product=Pen |
| 92.40 | 92.4 | Sales: revenue sum for product=Stapler |
| 63.90 | 63.9 | Sales: revenue sum for product=Folder |
| 108.00 | 108 | Costs: total_cost sum for product=Notebook |
| 67.50 | 67.5 | Costs: total_cost sum for product=Pen |
| 50.40 | 50.4 | Costs: total_cost sum for product=Stapler |
| 38.00 | 38 | Costs: total_cost sum for product=Folder |
| 106 | 106 | Sales: units sum for month=2026-11  (weak: its label is not next to it) |
| 93 | 93 | Sales: units sum for month=2026-12  (weak: its label is not next to it) |

Result: **every number matched**. The full output is in the appendix.

### The coffee shop dashboard

| On the page | Independent value | What it is |
|---|---|---|
| $1,333.75 | 1333.75 | Sales: revenue sum for product=Latte |
| 32.8% | 32.7723 | Sales: revenue share for product=Latte |
| $827.25 | 827.25 | Sales: revenue sum for product=Cappuccino |
| 20.3% | 20.3268 | Sales: revenue share for product=Cappuccino |
| $781.00 | 781 | Sales: revenue sum for product=Drip Coffee |
| 19.2% | 19.1904 | Sales: revenue share for product=Drip Coffee |
| $479.50 | 479.5 | Sales: revenue sum for product=Croissant |
| 11.8% | 11.7821 | Sales: revenue share for product=Croissant |
| $365.50 | 365.5 | Sales: revenue sum for product=Cold Brew |
| 9.0% | 8.9809 | Sales: revenue share for product=Cold Brew |
| $282.75 | 282.75 | Sales: revenue sum for product=Blueberry Muffin |
| 6.9% | 6.9476 | Sales: revenue share for product=Blueberry Muffin |
| 6 | 6 | Sales: min units  (weak: its label is not next to it) |
| $445.50 | 445.5 | Costs: total_cost sum for product=Latte |
| $240.00 | 240 | Costs: total_cost sum for product=Cappuccino |
| $196.00 | 196 | Costs: total_cost sum for product=Croissant |
| $165.00 | 165 | Costs: total_cost sum for product=Drip Coffee |
| $104.50 | 104.5 | Costs: total_cost sum for product=Cold Brew |
| $99.00 | 99 | Costs: total_cost sum for product=Blueberry Muffin |
| 1 | (rank) | position 1 in a ranked list, followed by 'Drip Coffee'; not a data number |
| 284 | 284 | Sales: units sum for product=Drip Coffee |
| 2 | (rank) | position 2 in a ranked list, followed by 'Latte'; not a data number |
| 274 | 274 | Sales: units sum for product=Latte |
| 3 | (rank) | position 3 in a ranked list, followed by 'Cappuccino'; not a data number |
| 179 | 179 | Sales: units sum for product=Cappuccino |
| 4 | (rank) | position 4 in a ranked list, followed by 'Croissant'; not a data number |
| 137 | 137 | Sales: units sum for product=Croissant |
| 5 | (rank) | position 5 in a ranked list, followed by 'Blueberry Muffin'; not a data number |
| 87 | 87 | Sales: units sum for product=Blueberry Muffin |
| 6 | (rank) | position 6 in a ranked list, followed by 'Cold Brew'; not a data number |
| 86 | 86 | Sales: units sum for product=Cold Brew |

Result: **every number matched**. The full output is in the appendix.

Notes on the coffee shop check: the lone "6" is from the page's note "over all 6 groups" (six products), which the checker paired with a different label of the same value. The dates 2026-11-01 and 2026-12-31 on the page are the date window the planner chose for "November and December", not dates in the file (the first and last sales are 2026-11-06 and 2026-12-18). The page words them as "sales dated 2026-11-01 to 2026-12-31", which is accurate.

## 8. Files changed

| File | What changed and why |
|---|---|
| connectors/excel_connector.py | New. Reads .xlsx with the standard library only: sheets, shared strings, cell types, saved formula results, dates (1900 and 1904 systems, the fake leap day), one profile per sheet, unusable sheets with reasons, .xls detection. |
| connectors/csv_connector.py | Small change so the Excel connector can reuse it: the profile code now also accepts rows handed to it (profile_rows), and the recipe runner accepts a function that returns rows. CSV results are unchanged (checked: CSV profiles came out identical). |
| loop.py | Data sources (one per CSV and per sheet), the source tag on recipe lines, planner prompts that list the sources, .xls refusal, questions in files (numbered questions, WAITING FOR ANSWERS, reading answers from ask.md, resume with an amended plan, at most two follow-up rounds), the hub's run check, a plain-words report for finished runs. Fixes made during the build: plan step counting after a questions block, numbering in the stop report, a repeated status word. |
| hub.py | Status file says WAITING FOR ANSWERS when paused; the Answers section of ask.md is not treated as part of the request. |
| status.html | Shows a paused run as waiting for answers. |
| tests/build_test_xlsx.py | New. Writes test workbooks by hand (step 2 test, coffee shop, edge cases, 1904 dates). |
| tests/verify_excel.py | New. The independent checker used in section 7. |
| file-talker-design.md | New sections: the Excel connector, and questions in files. The recipe vocabulary block is unchanged. |
| prompts/distill-iteration-4-next-steps.md | Steps 2 and 3 and the prototype marked done and verified December 8. |
| work/iteration-5-read.md | New. The Step 0 read report. |
| projects/step2-excel/ | New test project: the two-sheet dashboard. |
| projects/step2-excel-p90/ | New test project: the refusal test. |
| projects/step2-xls-refusal/ | New test project: the .xls refusal. |
| projects/it5-step5-rerun/, projects/it5-step5-rerun-final/ | New: the big CSV regression, run twice (after step 2, and again on the final code). |
| projects/step3-questions/ | New: pause, answer, resume. |
| projects/step3-questions-negative/ | New: the answer naming a column that does not exist. |
| projects/step3-questions-stop/, projects/step3-questions-stop-2/ | New: the two-round stop tests. |
| projects/demo-excel-shop/ | New: the prototype. Two earlier attempts were moved out of the projects folder (section 11). |
| projects/demo-try-it/ask.md | Edited for the step 3 regression check (a new request, re-run, completed). |
| iteration-5-report.md, iteration-5-report.pdf | This report. |

## 9. What is still open

- **Step 4, still unanswered:** whether running Claude Code unattended in the background fits a personal subscription.
- **Step 4, still Claude checking Claude:** the planner, builder and verifier are all Claude. A pass is one Claude model checking another. The plan is to move the verifier to a different model (Gemini).
- **The two-round stop has not been seen working end to end in a live run since its fix.** The fix was checked on a copy; a fresh live run that reaches the stop is still needed.
- **The text-reading bug from before this iteration** (an empty section in the planner's reply swallows the next heading) is not fixed. It left two junk notes in the refusal test.
- **The date window wording:** a filter like "November and December" is shown as 2026-11-01 to 2026-12-31, not the actual first and last sale days.
- **Not yet:** login item, menu bar icon, Mac app, code signing.

## 10. Discrepancies found while writing this report

Listed here and in the reply. None of them was fixed.

- In the build's chat reply, the second stop test was described as the planner treating "I do not know" as "permission to pick". The files say otherwise: the planner picked neither column and built a page with both rankings, clearly labelled. The files win.
- In the build's chat reply, the coffee shop page was quoted as saying "Sales cover 2026-11-01 to 2026-12-31". That wording was on an earlier attempt that was moved out of the project. The final page says "sales dated 2026-11-01 to 2026-12-31".
- The first stop test's run check is recorded as FAIL in its files (the still-missing question had no number). The roadmap says step 3 was verified in this project ("stopped after two follow-up rounds") without mentioning the failed check.
- The negative test's final status reads "Step 2 of 3 stopped before building" although its plan had one step. This is the step-counting bug, fixed after that run. The page it built is correct and passed.
- The 90th percentile refusal left two junk notes ("Cannot compute '=== CANNOT COMPUTE ===' ..."), from the older text-reading bug. The refusal itself was correct.
- Three of the projects this report was asked to read (the 90th percentile refusal, the .xls refusal and the first stop test) have no verification checklist, because nothing was built in them. That is expected, not missing data.
- Two earlier attempts at the coffee shop demo were moved out of the projects folder (to a temporary folder): the first asked two questions instead of one ("total cost" was also unclear, so the request was reworded to say "from my cost sheet"), the second was re-run after the plain-words report was added. Only the third, final run is in the project.
- The final big-CSV regression run happened before the last code change (the plain-words report). That change affects only the wording of the report file, not the numbers, but the regression run is not on the very last code.
- The Iteration 5 instructions said to stop and report when a step's check failed. During step 3 and the prototype, problems were fixed and re-run instead (the step count, the stop numbering, the repeated status word, the plain-words report). The build's reply said so.
- Text written by the models (page titles, questions, checklists) contains long and short dashes, for example the page title "Coffee shop - November & December 2026" uses a long dash. In this report every such dash is shown as a hyphen.

## Appendix A: who handed what to whom, coffee shop run (work/conversation.md, in full)

```
# Conversation

Every handoff between the models of this project, written by the hub as it happens. Each line: time | from | to | file handed over | what it is.

## Run started 2026-12-08 15:23:46

Project demo-excel-shop. Ask: How did the shop do in November and December? Show me revenue for each product, the total cost per product from my cost sheet, and rank the products by units. Models: planner claude, builder claude, verifier claude (see work/models.md).

- 2026-12-08 15:23:46 | hub (Python, no model) to planner (claude) | work/vision.md, work/profile-coffee-shop.json | The ask and the profiles of the data files (never the files themselves). The planner writes the plan and the step 1 prompt. (call: planner)
- 2026-12-08 15:24:03 | planner (claude) to you | work/questions.md | Question 1 for you (round 1). The run is paused, WAITING FOR ANSWERS under ## Answers in ask.md. Nothing was built.

## Run started 2026-12-08 15:24:26

Project demo-excel-shop. Ask: How did the shop do in November and December? Show me revenue for each product, the total cost per product from my cost sheet, and rank the products by units. Models: planner claude, builder claude, verifier claude (see work/models.md).

- 2026-12-08 15:24:26 | you to planner (claude) | ask.md, work/questions.md | Answers to question 1 in ask.md, under ## Answers. The planner continues from where it stopped and amends work/plan.md. (call: planner-answers-1)
- 2026-12-08 15:24:50 | planner (claude) to hub (Python, no model) | work/plan.md | Step 1: 3 recipes to run. The hub ran 3 in plain Python.
- 2026-12-08 15:24:50 | planner (claude) to builder (claude) | work/prompt-step-1.md, work/results/revenue_by_product.json, work/results/total_cost_by_product.json, work/results/units_sold_by_product.json | Step 1 of 1: the step prompt and the results the hub computed for it. (call: builder-step-1)
- 2026-12-08 15:25:09 | builder (claude) to verifier (claude) | work/builder-summary-step-1.md | Step 1: the builder's page, staged in output/.staging/step-1/run-1/, and its note on what it built. (call: verifier-step-1)
- 2026-12-08 15:25:22 | verifier (claude) to hub (Python, no model) | work/verification-step-1.md | Step 1: PASS. The hub promoted output/index.html. That was the last step.
- 2026-12-08 15:25:22 | hub (Python, no model) to you | work/summary.md, report.md | The run is over. report.md says in plain words what was asked, built and found; the summary has the detail.
```

## Appendix B: verification checklist, step 2 test dashboard (projects/step2-excel/work/verification-step-1.md, in full)

```
=== CHECKLIST ===
- [PASS] Required output file exists - output/.staging/step-1/run-1/report.html is present.
- [PASS] Nothing written outside the staging folder - output/ holds only output/.staging/step-1/run-1/report.html.
- [PASS] Vision part "date range of the sales" delivered - the page says "From 2026-11-03 to 2026-12-19", which matches sales_first_date.json and sales_last_date.json exactly.
- [PASS] Vision part "total revenue by product (units × price)" delivered - the rows read Notebook 156.50, Pen 147.70, Stapler 92.40, Folder 63.90, the same products in the same order as revenue_by_product.json; 63.900000000000006 is rounded to 63.90.
- [PASS] Vision part "total cost by product (total_cost column)" delivered - the rows read Notebook 108.00, Pen 67.50, Stapler 50.40, Folder 38.00, the same products in the same order as cost_by_product.json.
- [PASS] Vision part "units sold per month" delivered - the rows read 2026-11 106 and 2026-12 93, the same as units_by_month.json.
- [PASS] All four sections present in the planned order - the date range, revenue, cost and units per month sections appear in order, followed by Notes.
- [PASS] Every number on the page traces to a result file - every number appears in a result file once rounded to 2 decimals, or is part of a date or month label; there are no totals.
- [PASS] No number computed, derived or invented by the builder - there are no sums, totals or other derived values.
- [PASS] No profit, margin or revenue-minus-cost figures - none appear anywhere on the page.
- [PASS] No <script> tag and no external resources - the page has only an inline <style> block, and every number is written into the markup.
- [PASS] Money shown with exactly 2 decimals and no float noise - every revenue and cost cell has 2 decimals, and the 63.900000000000006 noise is not shown.
- [PASS] Units shown as whole numbers - the cells show 106 and 93.
- [PASS] Notes section complete - both required sentences are there word for word, and it correctly says that none of the result files has a "notes" field.
- [PASS] Not computed list - the hub's list is None, so nothing needed a [NOT COMPUTED] mark.
=== VERDICT ===
PASS
=== FAILED ITEMS ===
None
```

## Appendix C: verification checklist, coffee shop dashboard (projects/demo-excel-shop/work/verification-step-1.md, in full)

```
=== CHECKLIST ===
- [PASS] Required output file exists - output/.staging/step-1/run-1/index.html is present, and it is the only file the builder wrote.
- [PASS] Nothing written outside staging - Glob of output/** returns only output/.staging/step-1/run-1/index.html.
- [PASS] Vision: revenue for each product (Nov-Dec) - Section (a) has 6 rows ($1,333.75, $827.25, $781.00, $479.50, $365.50, $282.75), matching revenue_by_product.json to 2 decimals.
- [PASS] Vision: total cost per product from the cost sheet - Section (b) has 6 rows ($445.50, $240.00, $196.00, $165.00, $104.50, $99.00), matching total_cost_by_product.json.
- [PASS] Vision: rank products by units (Sales units, per the Q1 answer) - Section (c) ranks 1-6 with 284, 274, 179, 137, 87, 86, matching units_sold_by_product.json exactly.
- [PASS] Share shown as share × 100 to 1 decimal - 0.3277→32.8%, 0.2033→20.3%, 0.1919→19.2%, 0.1178→11.8%, 0.0898→9.0%, 0.0695→6.9%, all correct.
- [PASS] Each product appears exactly once per table, in the result file's order - all 3 tables list 6 products with no duplicates, drops or renames, and each follows its file's sort order.
- [PASS] Ranks run 1..n - ranks are 1, 2, 3, 4, 5, 6 by row position.
- [PASS] Title and h1 - both read "Coffee shop - November & December 2026".
- [PASS] Captions name sources and show notes - the Sales and Costs captions are present, the Costs caption carries the no-dates caveat, and the revenue notes are shown word for word.
- [PASS] Every number traces to a result file - the only other numbers are 2026 (in the title and dates), 2026-11-01 and 2026-12-31 (dates in the plan), "6 groups" (copied from the revenue notes) and the rank positions.
- [PASS] No computed, derived or invented figures - there are no totals, profit, margin or averages anywhere on the page.
- [PASS] Money shown with 2 decimals and no float noise - every dollar value has 2 decimals with $ and thousands separators, and there are no long float strings.
- [PASS] Static HTML with no <script> - there are no <script> tags or external resources; only an inline <style> block, and every number is written in the markup.
=== VERDICT ===
PASS
=== FAILED ITEMS ===
None
```

## Appendix D: full output of tests/verify_excel.py

Step 2 test dashboard:

```
Workbook projects/step2-excel/input/office-sales.xlsx: sheets Sales (15 rows), Costs (4 rows)
Formula cells on Costs (cached values read from <v>, never evaluated):
  D2 =B2*C2 cached 108
  D3 =B3*C3 cached 67.5
  D4 =B4*C4 cached 50.4
  D5 =B5*C5 cached 38
Dates in the workbook: 2026-11-03 to 2026-12-19 (15 distinct)

Page projects/step2-excel/output/report.html: 10 numbers, 4 dates, script tag: none
  dates on the page that are workbook dates or months: 4 of 4
     page number     independent value  from
          156.50                 156.5  Sales: revenue sum for product=Notebook
          147.70                 147.7  Sales: revenue sum for product=Pen
           92.40                  92.4  Sales: revenue sum for product=Stapler
           63.90                  63.9  Sales: revenue sum for product=Folder
          108.00                   108  Costs: total_cost sum for product=Notebook
           67.50                  67.5  Costs: total_cost sum for product=Pen
           50.40                  50.4  Costs: total_cost sum for product=Stapler
           38.00                    38  Costs: total_cost sum for product=Folder
             106                   106  Sales: units sum for month=2026-11  (weak: its label is not next to it)
              93                    93  Sales: units sum for month=2026-12  (weak: its label is not next to it)

RESULT: PASS, every number matches an independent value
```

Coffee shop dashboard:

```
Workbook projects/demo-excel-shop/input/coffee-shop.xlsx: sheets Sales (42 rows), Costs (6 rows)
Formula cells on Costs (cached values read from <v>, never evaluated):
  D2 =B2*C2 cached 445.5
  D3 =B3*C3 cached 240
  D4 =B4*C4 cached 165
  D5 =B5*C5 cached 104.5
  D6 =B6*C6 cached 196
  D7 =B7*C7 cached 99
Dates in the workbook: 2026-11-06 to 2026-12-18 (7 distinct)

Page projects/demo-excel-shop/output/index.html: 31 numbers, 4 dates, script tag: none
  DATE 2026-11-01: not a date or month in the workbook (check: it may be the run date)
  DATE 2026-12-31: not a date or month in the workbook (check: it may be the run date)
  DATE 2026-11-01: not a date or month in the workbook (check: it may be the run date)
  DATE 2026-12-31: not a date or month in the workbook (check: it may be the run date)
  dates on the page that are workbook dates or months: 0 of 4
  dates in words (month and year): 2, years ['2026'], all workbook years
     page number     independent value  from
       $1,333.75               1333.75  Sales: revenue sum for product=Latte
           32.8%               32.7723  Sales: revenue share for product=Latte
         $827.25                827.25  Sales: revenue sum for product=Cappuccino
           20.3%               20.3268  Sales: revenue share for product=Cappuccino
         $781.00                   781  Sales: revenue sum for product=Drip Coffee
           19.2%               19.1904  Sales: revenue share for product=Drip Coffee
         $479.50                 479.5  Sales: revenue sum for product=Croissant
           11.8%               11.7821  Sales: revenue share for product=Croissant
         $365.50                 365.5  Sales: revenue sum for product=Cold Brew
            9.0%                8.9809  Sales: revenue share for product=Cold Brew
         $282.75                282.75  Sales: revenue sum for product=Blueberry Muffin
            6.9%                6.9476  Sales: revenue share for product=Blueberry Muffin
               6                     6  Sales: min units  (weak: its label is not next to it)
         $445.50                 445.5  Costs: total_cost sum for product=Latte
         $240.00                   240  Costs: total_cost sum for product=Cappuccino
         $196.00                   196  Costs: total_cost sum for product=Croissant
         $165.00                   165  Costs: total_cost sum for product=Drip Coffee
         $104.50                 104.5  Costs: total_cost sum for product=Cold Brew
          $99.00                    99  Costs: total_cost sum for product=Blueberry Muffin
               1                (rank)  position 1 in a ranked list, followed by 'Drip Coffee'; not a data number
             284                   284  Sales: units sum for product=Drip Coffee
               2                (rank)  position 2 in a ranked list, followed by 'Latte'; not a data number
             274                   274  Sales: units sum for product=Latte
               3                (rank)  position 3 in a ranked list, followed by 'Cappuccino'; not a data number
             179                   179  Sales: units sum for product=Cappuccino
               4                (rank)  position 4 in a ranked list, followed by 'Croissant'; not a data number
             137                   137  Sales: units sum for product=Croissant
               5                (rank)  position 5 in a ranked list, followed by 'Blueberry Muffin'; not a data number
              87                    87  Sales: units sum for product=Blueberry Muffin
               6                (rank)  position 6 in a ranked list, followed by 'Cold Brew'; not a data number
              86                    86  Sales: units sum for product=Cold Brew

RESULT: PASS, every number matches an independent value
```

