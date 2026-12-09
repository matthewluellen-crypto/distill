# Distill as a file talker - design notes

Written Dec 6, 2026, after Iteration 2. This is a thinking document. Nothing here is built yet.

## The idea in one paragraph

Distill stops being a website and becomes a small program that lives in a folder on your Mac. You put a file
in a project folder and write one line about what you want. The program notices, runs the same planner,
builder and verifier loop that Iteration 2 already runs, and puts the result back as a file. Every step leaves
a file behind, so the project folder is also the history. Apps never talk to each other directly. They only
read and write files, which they already know how to do.

Two words used below:
- **Hub**: the one small program that runs in the background and watches the folders.
- **Connector**: a small piece of the hub that knows how to read and write one family of file types (for
  example spreadsheets). It is not a link to the app's online service.

---

## 1. The hub

**What runs.** One Python program, `hub.py`, running quietly in the background. It has no window. It
watches one folder, the Distill folder (for now `~/Desktop/distill/projects/`), and every project folder
inside it.

**How it is started.** Three options, from simplest to most automatic:
1. Double-click a file named `Start Distill.command`. This opens a Terminal window that runs the hub. Simple,
   but the window must stay open, and closing it stops the hub.
2. A login item. macOS can start a program every time you log in, using a small settings file called a
   "launch agent" (a plain text file in `~/Library/LaunchAgents/` that tells macOS what to start). The hub
   then runs without the user thinking about it.
3. A menu bar app. Best feeling, most work (see section 6 and section 7).

My recommendation: start with option 1 for Iteration 3, because it is the easiest to see and to stop. Move to
option 2 once the hub has proven it behaves. Note that option 2 means writing one file outside the projects
folder (the launch agent file), so it must be a step the user approves, not something the hub does by itself.

**What it watches.** Every few seconds it looks at each project folder for:
- a new or changed file in `input/`
- a new or changed request file, `ask.md`, at the top of the project folder (one or more lines in plain words:
  "Build me a dashboard of my best-selling products from my sales file.")

The Python standard library has no built-in way to be told when a file changes, so the hub checks on a timer
(this is called polling). That is fine for a handful of folders. I do not know yet how it behaves with
hundreds of projects or very large folders; that needs a test.

**What it does when a file appears.**
1. Waits until the file stops changing (same size on two checks in a row), so it never reads a half-copied
   file.
2. Records the file in the project's manifest (`work/manifest.json`): name, size, and a fingerprint of its
   contents (a hash, which is a short code that changes if even one byte of the file changes).
3. If the project has an `ask.md` and no loop is running, starts the loop. If there is no `ask.md`, it does
   nothing except write a note in `work/status.md`: "File received. Waiting for ask.md to know what you want."

**How it stays running.** As a login item (option 2), macOS restarts it at login and can restart it if it
crashes. As a double-clicked file (option 1), it runs until the window is closed.

**How the user stops it.** Close the Terminal window (option 1), or click Stop on the status page (section 6),
or, as a login item, turn it off with the same switch that turned it on. Stopping must never leave a project
half-finished; see "a step failing halfway" in section 5.

---

## 2. The connector model

**What a connector is.** A small module inside the hub with three jobs for one family of file types:
1. **Recognize**: say whether it understands a file (by its extension and by checking the first bytes).
2. **Translate in**: turn the file into something a model can use without reading the whole thing. For a
   spreadsheet that is a profile: column names, column types, number of rows, a few sample rows, and totals the
   hub computed itself.
3. **Translate out**: turn a model's result into a file the app can open, and check the file is valid before
   it is handed over (for example, that an HTML page parses and a CSV has the same number of columns on every
   row).

**What it watches.** Nothing. Only the hub watches folders. Connectors are tools the hub calls. That one
decision removes a whole class of problems: two connectors can never race each other for the same file,
because neither of them is listening.

**How it hands a file to the next step.** It writes its translation into `work/` (for example
`work/profile-sales-sample.json`), and the hub passes that file's path to the next step in the prompt. Files
move by path, never by pasting their contents into a chat, which is how Iteration 2 already works.

**How the steps of one run hand work to each other (Iteration 4, step 1b).** The planner breaks a request into
at most 3 steps, and every step runs, in order. The planner writes the plan and the step 1 prompt (with its
recipes, for a CSV). The hub builds step 1 in a staging folder, verifies it, and promotes it into `output/`. Only
then does the planner write the step 2 prompt: it reads the step 1 results and output files by path, so a later
step can use what an earlier one found (for example, which products are the top products, before asking for their
monthly figures). Each step gets one fix retry. The run stops at the first step that fails after its retry, or
that the recipe list cannot compute; what earlier steps promoted stays in `output/`, and `work/summary.md` says
which steps ran, which passed, and what is missing. Every step's files are kept in `work/`: `prompt-step-N.md`,
`builder-summary-step-N.md`, `verification-step-N.md` (and `-fix` versions after a retry).

**Pages are static.** Output pages carry no `<script>` tags: every number a reader sees is written into the
HTML, so the page can be checked from the terminal by reading the file, without rendering it.

**Who may read what.** No model may read the raw files in `input/`: for a CSV, reading it is denied for every role,
planner, builder and verifier alike, and the fingerprint check catches any change. Models may read `work/` (the
plan, prompts, profiles, recipe results, summaries, transcripts and logs), because those files hold no raw rows
beyond the 10 profile samples, and `output/`. The verifier uses this to check what the builder wrote.

**The folder is the channel between models (Iteration 4, step 1c).** Models never talk to each other directly. Each
one reads files and writes files, and the hub carries the work from one to the next. An optional `models.md` at the
top of a project (next to `ask.md`) names who plays each role, one line per role: `planner: claude`,
`builder: claude`, `verifier: gemini`. Without it every role is claude. A role can only run on a model whose
command-line tool is installed on this Mac and wired into the hub (today that is claude only). A named model that is
not installed falls back to claude, and `work/status.md` says so in plain words. The hub writes what it actually
used into `work/models.md` when the run starts. `work/conversation.md` is the record of who talked to who: the hub
appends one line for every handoff, in both directions (planner to builder with the step prompt, builder to
verifier with the staged page, verifier to planner with a pass or a failed check, builder to planner when it asks
for a number it does not have, and the hub's own hand-ins and hand-outs), naming the file handed over. The models
never write it. It is plain Markdown, readable with `cat`.

**The demo flow (Iteration 4, step 1d).** Drop a file into `input/` and write a short ask in `ask.md`. Before any
model starts, the hub sets up the room: `work/conversation.md`, `work/models.md` and `work/usage.md`. The planner
reads the ask and the file's profile and expands the short ask into a long, detailed plan in `work/plan.md`: for
every step, what is read, what is computed, what file is written, and how the next model checks it. That plan is
what travels from model to model, and the folder holds it and every handoff. The hub writes one line per model
call into `work/usage.md` (sizes, approximate tokens, the files the call read, and a total), to measure spend, not
to limit it. When the run ends, pass or fail, the hub writes `report.md` next to `ask.md`: one page in plain words
with the numbers copied from the result files. Change the ask and save it, and the hub runs again and replaces the
report. The only time a run waits for the person is when the planner cannot plan without an answer; it writes the
question to `work/questions.md` and waits for the answer in `ask.md`.

**Questions in files (Iteration 5, step 3).** The hub asks follow-ups without turning into a chatbot: the only
channel is files. When the planner cannot plan because something is ambiguous or missing (for example a column
name that is on two sheets with different meanings), it writes numbered questions, and the hub puts them in
`work/questions.md`. Each question says what is unclear, the options the planner can see, and exactly what answer
it needs. The run then stops: `work/status.md` and `work/status.json` say WAITING FOR ANSWERS, `work/conversation.md`
logs the pause as planner to you, and nothing is written to `output/`. That is a correct outcome, not a failure.
The person answers by editing `ask.md` only: a section at the end headed `## Answers`, one line per question number
(`1. Use the units column on the Sales sheet.`). Saving `ask.md` starts the next run, and the hub sees the open
questions (kept in `work/questions.json`) and resumes instead of starting over: it copies the answers into
`work/questions.md` marked answered with the date, logs the resume as you to planner, and gives the planner its
earlier plan with the questions and answers. The planner amends `work/plan.md` (the earlier plan stays, the
amendment is added under it and starts with the questions and answers), and the run goes on to build and verify.
The `## Answers` section is never part of the ask itself. If an answer does not settle its question (it answers a
different question, or names a column that is not in the file), the planner writes a follow-up question the same
way instead of guessing. Question numbers continue across rounds. There are at most two rounds of follow-up
questions: if the answers still do not settle it after that, the run stops and `report.md` lists what is still
missing and what the person needs to answer. If the ask itself or an input file changes while questions are open,
the old questions are set aside in `work/questions-archive/` and the planner starts over. The hub checks each of
these outcomes in plain Python and writes the result to `work/run-check.md`: a paused run has its questions, the
WAITING FOR ANSWERS status, no new output and the pause in the conversation; a resumed run has the answers, the
resume in the conversation, an amended plan and new output; a run stopped after two unanswered rounds has a report
naming what is missing.

**The first three connectors, in order:**
1. **Spreadsheets (CSV first, then Excel).** Most small-business data starts in a spreadsheet, CSV is the
   simplest format there is, and Iteration 2 already proved a CSV-to-dashboard loop works.
2. **Documents (plain text and Markdown, then Word).** People describe what they want, and receive reports,
   in documents. A document connector also lets `ask.md` be a Word file for someone who never touches a text
   editor.
3. **Web pages as output (HTML).** Every computer can open an HTML file by double-clicking it. It is the
   cheapest way to deliver a dashboard or a report that looks finished, and Iteration 2 already produces one.

**What a connector must never do:**
- Never send a file anywhere off this Mac unless the user said so for that project.
- Never change or delete the user's original file. It only ever reads a copy.
- Never run a command. A connector reads and writes files inside its project folder, nothing else.
- Never pretend it read a file it did not understand (section 4).
- Never write outside the project folder it was called for.

---

## 3. File flow: one real example, end to end

A shop owner wants a dashboard of best-sellers.

1. The owner makes a project folder (or the hub makes one when a file lands in a shared inbox folder; see the
   open question below) and drops `sales.csv` into `input/`.
2. The hub sees the new file, waits for it to stop changing, fingerprints it, and records it in
   `work/manifest.json`. It makes `input/sales.csv` read-only on disk.
3. The hub asks the CSV connector to translate in. The connector writes `work/profile-sales.json`: the columns
   (product, units, price, date), the row count, ten sample rows, and the totals per product that the hub
   computed itself in plain Python.
4. The owner writes `ask.md`: "Build me a dashboard of my best-selling products from my sales file." The hub
   sees it, copies it to `work/vision.md`, and writes `work/status.md`: "Planning."
5. **Planner.** The hub runs the planner (`claude -p`, read-only tools) with the vision, the file list and the
   profile path. Result: `work/plan.md` and `work/prompt-step-1.md`. This is unchanged from Iteration 2.
6. **Builder.** The hub runs the builder with the step 1 prompt. The builder writes into a staging folder,
   `output/.staging/run-1/`, not straight into `output/`. Result: `output/.staging/run-1/dashboard.html` and
   `work/builder-summary.md`.
7. **Check by the hub, not a model.** The hub re-fingerprints everything in `input/` (it must be unchanged)
   and checks that nothing new appeared outside `output/.staging/` and `work/`. Then the HTML connector checks
   that the page is valid.
8. **Verifier.** The hub runs the verifier (read-only tools). Result: `work/verification.md` with a checklist
   and PASS or FAIL. One fix retry on FAIL, the same as Iteration 2.
9. **Promote.** On PASS, the hub moves `dashboard.html` from staging into `output/`. If an older
   `output/dashboard.html` exists, it is moved to `output/history/` first, never overwritten.
10. **Summary.** The hub writes `work/summary.md` and updates the status surface (section 6): "Done. Verified:
    PASS. output/dashboard.html."

**How the hub decides who handles which file.** Two layers:
- The file type picks the connector (CSV goes to the spreadsheet connector). That rule is fixed and plain.
- The request in `ask.md` picks the work. The planner reads it and decides the steps. In Iteration 3 every
  model step is Claude Code, so there is no model choice yet. When other models arrive, the planner's plan
  should name a role for each step (writing, building, checking), and a small fixed table should map roles
  to models. That table should be a file the user can read.

**When two apps both want the same file.** Under this design they never compete for it, because only the hub
watches folders. If two projects need the same original, each project gets its own copy in its own `input/`.
If the user wants two things from one file ("a dashboard and a summary letter"), that is two steps in one plan,
run one after another, not two loops at once.

**Open question.** I do not know yet whether owners will make project folders themselves or prefer one inbox
folder that the hub sorts into projects. The inbox feels easier, but then the hub has to guess which project a
file belongs to, and guessing wrong is worse than asking. I lean toward one folder per project, made by the
owner, with a template folder they can duplicate.

---

## 4. Formats

**Order to support, and why:**
1. **CSV.** Plain text, so the hub can read it with the standard library and compute from it exactly. Most
   apps can export it.
2. **Excel (.xlsx).** The most common real-world format. An .xlsx file is a zip of XML files, so the standard
   library can open it, but there are real traps: dates are stored as numbers, formulas may have no saved
   result, and there can be several sheets. Real work, but doable.
3. **Text and Markdown, then Word (.docx).** Text is trivial. Word is also a zip of XML. Reading its words
   is doable; keeping its formatting is much harder, so start read-only.
4. **PDF.** Hard to read reliably with the standard library alone. Claude Code can read PDFs itself, so the
   first version can pass a PDF to the model by path and label anything taken from it as "read by the model,
   not computed by the hub". I do not know yet how accurate that is on tables inside PDFs.
5. **Images.** The model can look at an image by path. The hub itself can only record the name, size and type.
   Useful for receipts and screenshots, but every number taken from an image is a model reading, so it must be
   labelled that way.

**Big files.** A big file cannot be put into a prompt, and a model should not be trusted to add up a hundred
thousand rows by reading them. The rule: **the hub computes, the model decides what to compute.**
- The connector builds a profile (columns, types, row count, samples, min, max, missing values).
- The planner asks for numbers as a short recipe written in a fixed, small vocabulary. The hub runs that recipe
  in plain Python and writes the result to `work/`. The model never runs code. The vocabulary (v2, Iteration 4
  step 1) is below. Its one copy in code is `VOCABULARY` in `connectors/csv_connector.py`, which `loop.py` shows
  to the planner; `tests/check_vocabulary.py` checks that this block matches it word for word.

<!-- recipe-vocabulary:start -->
```
Steps, in the only order allowed, joined with " | ":
1. filter(column, operator, value), zero or more. operator is one of =, !=, >, <, >=, <=.
2. compute(new_col, col_a, *, col_b), zero or more. Makes a new numeric column by multiplying two numeric
   columns row by row, for example compute(revenue, units, *, price). Later steps use new_col like any numeric
   column. It is never written back to the CSV.
3. Exactly one of:
   - one number: sum(column), average(column), median(column), min(column), max(column), count(), or
     distinct(column), the number of distinct non-missing values in a column.
   - group_by(key, aggregation, target): key is a column, or month(date_column) to group by YYYY-MM (date
     columns only). aggregation is sum, count, average or median. target is the numeric column to aggregate
     (for count, any column or *).
4. share(column), optional, only after a group_by with sum, where column is the summed target. Adds a share
   column to each group row: the group's value divided by the total over all groups, from 0 to 1.
5. sort(column, asc or desc), optional, after a group_by. column is the key, the target (or count), or share.
6. top(n) or limit(n), optional, after a group_by.
Results:
- One number comes back as {"value": ...}. A group_by comes back as a table whose columns are the key (named
  month for month(date_column)), the target (or count), and share if asked.
- Recipes never return raw rows. A group_by with more than 500 groups needs top(n) or limit(n).
  top(n) or limit(n) with n at or above the number of groups returns all groups.
- Rows with a missing group key go in a "(missing)" group, and the result's notes say how many. Missing or
  non-numeric values are left out of sums, averages, medians, min and max, and the notes say how many.
- share's total is the sum over all groups, including the "(missing)" group.
- On a page, money and revenue are shown with 2 decimals. Raw float noise (for example 648659.9299999999) is
  never shown as a number.
- Nothing else can be computed: no other arithmetic (no adding, subtracting or dividing columns or results),
  no percentiles other than the median, no other statistics.
```
<!-- recipe-vocabulary:end -->

- The builder makes the page from the computed result, not from the raw rows. (In the Iteration 2 demo, the
  builder copied all 10 raw rows into the page and computed in the browser. That is fine at 10 rows and wrong
  at 100,000.)
- Honest limit: a fixed recipe vocabulary cannot do everything a person might ask (v1 could not do revenue,
  shares, medians or distinct counts; v2 adds them, and still has no division, percentiles or other statistics). When the plan needs
  something outside it, the hub should say so plainly rather than let a model improvise numbers.

I also believe Claude Code's file-reading tool only reads part of a very long file at a time. If that is right,
a builder in Iteration 2 that was handed a big CSV could quietly compute from part of it. I have not tested
this; it should be tested before any big file goes through the loop.

**The Excel connector (Iteration 5, step 2).** `connectors/excel_connector.py` reads `.xlsx` with the standard
library only (zipfile and xml.etree), no openpyxl and no pandas.
- *The file format.* An .xlsx is a zip of XML files. `xl/workbook.xml` lists the sheets in order (name and sheet id)
  and says whether the workbook uses the 1904 date system. `xl/_rels/workbook.xml.rels` points each sheet to its
  `xl/worksheets/sheetN.xml`, which holds the rows and cells. `xl/sharedStrings.xml` is the table of strings that
  cells point into. `xl/styles.xml` holds the number formats.
- *Cell types.* `s`: an index into the shared strings. `str`: a formula's text result. `inlineStr`: text stored in the
  cell itself. `b`: a boolean, shown as TRUE or FALSE. `e`: an error value, which is unreadable. `n` or no type: a
  number.
- *Dates.* A number cell is a date only when its number format is a built-in date format (ids 14 to 22, 27 to 36,
  45 to 49, 50, 57) or a custom format whose code has y, m or d as date parts (text in quotes, brackets and escaped
  characters do not count). Never from a column name. In the 1900 system serial 1 is 1900-01-01, serial 60 is the
  fake 1900-02-29 that Excel wrongly includes (reported as unreadable), and serials above 60 shift back one day. In
  the 1904 system serial 0 is 1904-01-01. A time of day is dropped. Every date is written YYYY-MM-DD, in the profile
  and in results. A date that cannot be converted is unreadable, never guessed.
- *Formulas.* A formula cell (an `f` element) is read from its cached value (the `v` element). Formulas are never
  evaluated. A formula cell with no cached value is unreadable: it is left empty and listed, never invented.
- *Several sheets.* Each sheet is profiled separately (name, row count, column names and types, up to 10 sample
  rows, which columns hold formulas, and the unreadable cells with their reason). A sheet with no header row (a
  number or an empty cell in row 1), a blank first row, duplicate column names, or no data rows is listed as
  unusable with a plain reason, never skipped silently and never guessed at.
- *The profile contract.* The same as the CSV connector: one file, `work/profile-<name>.json`, with a profile per
  sheet, and never raw rows beyond the 10 samples per sheet. Numbers come from recipes in the same vocabulary as a
  CSV (it does not grow for Excel): the connector turns a sheet into the same rows of text a CSV would give, and the
  CSV connector's recipe runner runs over them. Money is shown with 2 decimals.
- *Sources.* Each CSV and each sheet is a data source, named `input/sales.csv` or `input/shop.xlsx#Sales`. A recipe
  names its source in square brackets, `revenue [input/shop.xlsx#Sales]: compute(...) | group_by(...)`, so one run
  can read several sheets, or a CSV next to a workbook, and the plan says which source each step reads. With one
  source the brackets may be left out. Each result file records its source.
- *Old .xls.* The old binary format is refused before planning, with a plain note to save it as .xlsx. It is never
  parsed.
- *Checked by* `tests/build_test_xlsx.py` (writes test workbooks by hand) and `tests/verify_excel.py` (an
  independent reader that shares no code with the connector and checks every number on a page).

**Messy data (Iteration 6).** Real shop files are messy, and the rules for the mess are fixed, so the same file
always gives the same numbers. The cleaning happens in the Excel connector and the hub, in plain Python, before
any recipe runs. The recipe vocabulary above does not change, and no model runs code or sees raw rows beyond the
10 profile samples.
- *Duplicates are counted once, and the count is reported.* A row that is identical in every cell to an earlier
  row on the same sheet is removed. The profile and the report say how many were removed.
- *Name variants are merged only with a stated reason, and every merge is listed.* The profile lists the distinct
  values of each short text column with a count for each (counts, not rows), so the planner can see every
  spelling. The planner merges spellings in its own plan section, `=== SAME PRODUCT ===`, one line per merge:
  `Caffe Latte = Latte because ...`. The hub applies the merges on every sheet before the recipes run and lists
  each merge and its reason in the report. A merge without a reason is refused and the run stops with a plain
  note. Anything the planner is not sure of is a question for the person, not a merge.
- *Rows with a missing price are excluded from revenue, and counted.* They drop out of units times price, the
  result's notes say how many, and the report says so. Their units still count.
- *Text dates are parsed, or listed as unreadable.* In a date column, a text date written YYYY-MM-DD, "Nov 3, 2026"
  or "3 Nov 2026" is read as that date. A text date without a year ("Nov 3") is never guessed: it is left empty
  and listed as unreadable.
- *Weekday and weekend.* The connector adds two columns from the date: `weekday` (Monday to Sunday) and
  `day_type` (weekday or weekend, where Saturday and Sunday are the weekend). Recipes use them like any column.
- *Unmatched products are named.* The profile compares the names in a column that appears on two sheets (for
  example product on Sales and Costs) and lists the names found on only one. After the merges the hub compares
  again, and the report names every product still on one sheet only. They are never dropped silently and never
  matched by guessing.
- *Changes between two results.* A month-to-month change (December minus November) is computed by the hub, not
  by a recipe and not by a model: the planner names two results in a `=== CHANGES ===` plan section,
  `weekend_change: dec_weekend - nov_weekend`, and the hub writes a result file with both numbers and the change.
- *All of this is in one result file,* `work/results/data_cleaning.json`, so the page, the verifier and the report
  can cite the cleaning numbers like any other result.
- *Checked by* `tests/build_messy_shop_xlsx.py` (writes the messy workbook and an answer key from the intended clean
  data, kept in tests/ where the hub never looks), `tests/check_messy_workbook.py` (re-reads the workbook
  independently and recomputes the key) and `tests/check_answer_key.py` (compares every number in a run's result
  files with the key).

**A format nobody understands.** The hub leaves it untouched, records it in the manifest, and writes a plain
line in the status and the summary: "photo.heic was not read. Distill does not understand this file type yet."
No step may describe its contents. The verifier's checklist should include "nothing is claimed about files
marked as not read".

---

## 5. Conflicts and safety

**Fixed rule: the user's original file is never modified.** How to enforce it, in layers, because one layer
alone is not enough:
1. The hub fingerprints every file in `input/` when it arrives and stores the fingerprint in
   `work/manifest.json`.
2. The hub makes the file read-only on disk.
3. The builder and verifier are told in their rules not to touch `input/`. Claude Code supports permission rules
   that refuse writes to certain paths; I believe a deny rule for `input/` is possible, but I have not tested it,
   so treat it as unproven.
4. After every step the hub re-checks the fingerprints. Any change fails the step, and the hub restores the
   file from a backup copy kept in `work/originals/`.

Today, in Iteration 2, none of this is enforced. The builder can write anywhere in the project folder,
including `input/`. The server only notices afterwards and writes a warning to the log. That is the first
thing to fix.

**Two models writing the same file.** Only one step writes at a time, and each step writes into its own staging
folder. Nothing reaches `output/` except through the hub's promote step, which never overwrites: an existing
file moves to `output/history/` first, with the time in its name.

**A file changing while a loop is running.** The loop works on the fingerprinted copy it started with. If the
user drops a new version mid-run, the hub notes it ("sales.csv changed at 14:32, after this run started") and
queues one new run to start after the current one finishes. It does not stop the running loop halfway.

**A model writing outside its project folder.** Prevention: every model call runs with its working folder set to
the project, with limited tools (no shell commands), and with your connected services (email, calendar) switched
off, the same as Iteration 2. Detection inside the project: the before-and-after check from step 7 of the
example. Detection outside the project: honestly, the hub cannot check the whole disk after every step. It relies
on Claude Code's own rule that edits stay inside the working folder. macOS has older tools for locking a program
inside a folder, but I do not know whether they are still reliable, so this is listed as a hard problem below.

**A step failing halfway.** The staging folder for that run is set aside, never promoted, so `output/` only ever
holds results that passed. The error goes to `work/error-<step>.md`, and the status says which step failed and
why in one line. Nothing is retried silently more than once. The user retries by saving `ask.md` again.

**Status that survives a restart.** Iteration 2 keeps loop status in memory only, so restarting the server
forgets everything. The hub should write `work/status.json` after every change, so a restart can see that a run
was cut off and mark it "stopped before finishing" instead of leaving it looking busy.

---

## 6. The smallest surface

The options:
- **A summary file in each project.** Already exists (`work/summary.md`). Good record, but it cannot tell you
  whether the hub is running right now, and you have to know which folder to open.
- **A menu bar icon with a log.** The best feeling: the icon is there or it is not. But the Python standard
  library cannot make a menu bar icon. It needs either an extra library or a small native Mac app, plus app
  signing work. Too much for the next step.
- **A status page on localhost.** One page at `http://127.0.0.1:<port>/` served by the hub itself.

**Pick: the status page on localhost**, kept read-only apart from a Stop button, because:
- It reuses what Iteration 2 already has (the server, the port handling and the safety checks).
- It needs nothing new installed.
- It can show "stopped" honestly. The page checks in with the hub every few seconds. If the hub does not answer,
  the page turns grey and says "Hub stopped. Last heard from at 14:32."

It shows, at minimum:
- **Running or stopped**, with the time of the last check-in.
- **What ran last**: project name, request, start and end time.
- **Passed or failed**: the verdict, and the one-line reason if it failed.
- A link to each project's `work/summary.md` and `output/` files.

The per-project `work/summary.md` stays as the lasting record. The menu bar icon is a later upgrade.

---

## 7. Distribution

**What a family member downloads.** For a first trial: one zip file containing the Distill folder (the hub, the
status page, a `Start Distill.command`, and an empty project template). Later, a proper Mac app. Making a real
app that opens without security warnings needs Apple code signing, which needs a paid Apple developer membership.
I do not know the current price, so it is not stated here.

**What they need installed.**
- **Claude Code, logged in.** This is the big one. The loop calls the `claude` program, so each person needs it
  installed and signed in to their own Claude account on a plan that includes Claude Code.
- **Python 3.** I believe recent versions of macOS do not include a ready-to-use Python 3 and offer to install
  Apple's developer tools the first time it is used. I am not sure of the current behavior, so this needs a test
  on a clean Mac. Bundling Python inside the app would remove the step, at the cost of a bigger download.
- Nothing else. No account with Distill, no server.

**How it updates.** Simplest: download the new zip and replace the folder, with projects kept in their own folder
so nothing is lost. An automatic update check would mean the hub contacting the internet, which breaks
"nothing leaves this Mac without the user saying so". If added, it must be off until the user turns it on.

**How it stays free, and what the real costs are.**
- Distill itself costs nothing to run: no server, no account, no per-use fee from Distill.
- The real cost is model use, paid by each user through their own Claude subscription. Every loop uses that
  person's plan allowance, and a heavy day could hit their plan's limits. I do not know the exact limits.
- When other models arrive (Iteration 3 and later, through API keys), those calls are billed per use by each
  provider to whoever owns the key. That is not free, and the product should say so before the first key is
  added.
- One thing I do not know and must check: whether running Claude Code unattended in the background, started by
  a file appearing, fits the terms of a personal Claude subscription. This should be read in the actual terms
  before anyone else is given the program.

---

## 8. What changes in the Iteration 2 code

**Stays:**
- **The loop** in `server.py`: `run_loop`, `run_claude`, the three prompt builders, the one fix retry, the
  timeout handling, the cleaned environment (no API-key variables), the per-role tool limits, and the
  `--strict-mcp-config` and `--no-session-persistence` flags. This is the heart, and it worked first time on
  the demo.
- **The project folder layout**: `input/`, `work/`, `output/`.
- **The safety helpers**: `inside()`, `safe_write()`, `clean_name()`, the slug rules.

**Moves (same code, new home):**
- `server.py` splits into:
  - `loop.py` (the loop and prompts, no HTTP)
  - `hub.py` (new: watcher, manifest, promote step, `status.json`)
  - a slimmed `server.py` that serves only the status page and read-only file links

**Goes away, or becomes optional:**
- The upload endpoint and the start-loop endpoint (`POST /api/projects/.../upload` and `.../vision`). Files and
  requests now arrive as files in the folder.
- `mockup/index.html` as the main interface. Its chat, step plan, simulated verification, model pickers, mic
  and Connect panel do not belong in a file talker. I would keep the file in the repository as the record of the
  mock-up stage, not serve it. Note: its simulated "Checked by Gemini: Passed" badge already contradicts what
  actually ran, which is one more reason not to serve it next to a real loop.

**Gets added:**
- `hub.py`: the polling watcher, the stable-file wait, fingerprints, read-only inputs, `work/manifest.json`,
  `work/status.json`, staging and promote with `output/history/`, and queueing one re-run when an input changes.
- `connectors/csv_connector.py`: profile and recipe runner (standard library `csv` only).
- `connectors/html_connector.py`: a validity check before promote.
- `status.html`: the one small status page (section 6).
- `Start Distill.command` and a `project-template/` folder with an empty `input/` and a sample `ask.md`.

---

## 9. The hard problems

1. **Knowing what the user wants without an interface.** A file says what the data is, not what the person wants.
   `ask.md` solves the simple case, but people will drop files with no request, write vague ones, or change their
   mind halfway. A chat box can ask a follow-up question; a folder cannot easily. **Solvable with real work**:
   templates, clear status messages ("waiting for ask.md"), and the planner writing its questions into
   `work/questions.md` for the user to answer in `ask.md`. It may still feel clumsy compared with chatting, and
   that is a design risk worth testing early with one real person.

2. **Keeping models inside the lines on a real computer.** The hub can check inside the project folder, but not
   the whole machine, and it leans on Claude Code's own rules and flags to stay in the folder and not run
   commands. I trust those rules for this prototype, but I have not tested them against a model that is trying
   to break out, and I do not know how they change between versions. Handing this to family members raises the
   stakes. **Solvable with real work** for the inside-the-folder part (fingerprints, staging, read-only inputs).
   **A genuine risk** for the outside-the-folder part until it is tested properly.

3. **"Free" and "easy to install" pull against each other, and both depend on someone else.** Every user needs
   Claude Code installed and signed in to a paid plan, maybe Python, and has to get past macOS security warnings
   for an unsigned program. The background-use question in section 7 is unanswered. Other models later mean API
   keys and per-use bills. **A genuine risk that could sink the "give it to family" goal**, though not the idea
   itself: it works fine as a tool for one technical person today.

Smaller but real: large files and the fixed recipe vocabulary (section 4), and reading Excel and PDF correctly.
Both are solvable with real work.

---

## 10. The next build: Iteration 3, smallest real step

One sentence: **run the existing loop from a file dropped in a folder, with no browser, and make it impossible to
damage the original.**

1. **Watcher.** Add `hub.py`. It polls the projects folder and starts the existing loop when a project has a
   settled file in `input/` and an `ask.md`. *Check:* copy the demo CSV and an `ask.md` with the demo vision into
   a new project folder with no browser open, and `output/dashboard.html` appears with the same numbers as
   Iteration 2 ($1,060.50 total; Latte top at $375.25).
2. **Protect the original.** Add fingerprints, read-only inputs, a backup copy, and a check after every step that
   fails the run if anything in `input/` changed. *Check:* use an `ask.md` that tells the builder to edit
   `input/sales.csv`. The run must fail with a clear message, and the original must still match its fingerprint.
3. **Staging and history.** The builder writes to `output/.staging/`, the hub promotes only after PASS, and old
   results move to `output/history/`. *Check:* run the demo twice; the second run keeps the first dashboard in
   history. Force a FAIL (an `ask.md` that cannot be met from the data) and confirm nothing reaches `output/` and
   the one fix retry ran.
4. **Status that survives.** Write `work/status.json` on every change and serve the small read-only status page.
   *Check:* the page shows running, the last run and its verdict. Stop the hub and the page says stopped within
   a few seconds. Restart the hub mid-run and the run is marked "stopped before finishing".
5. **Big CSV.** Add the CSV profile and the fixed recipe runner, and have the builder make the page from computed
   results. *Check:* generate a large CSV of made-up sales, run the loop, and compare every number on the page
   against a plain Python calculation of the same file.

Not in Iteration 3: the login item, the menu bar icon, Excel, PDF, other models, and API keys.

**Since then (Iteration 4).** Step 1 grew the recipe list to v2 (median, compute, distinct, share, month). Step 1b
made the loop run every step of the plan instead of only step 1 (see "How the steps of one run hand work to each
other" in section 2), made output pages static HTML, and made the verifier fail any part of the request that was
not delivered at the last step, unless the hub recorded it as not computable with the recipe list.
