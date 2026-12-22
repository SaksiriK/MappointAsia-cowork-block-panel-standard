# Cowork Panel Table (version 3, 2026-12-22)

Generated from `common\cowork_ui\panel_table.json` by `common\checks\panel_table.py standard`; do not edit by hand. The look and feel that goes with it: `Cowork Look and Feel.md` (generated from the code). The rules behind it: `Cowork Panel Standard.md`; the method: `methodology\methods\01`, section 11, and `methodology\Building a block panel.md`.

The written table every cowork Block and step is built from and audited against (operator, 2026-12-10: "I want development to be based on a written table which I can also request to see ... as each block is developed, it can be used to audit to make sure nothing gets forgotten"). The panel is the interface of the tables; nothing in a panel is decided outside them. The AI agent designs and improves this table as the work goes on; every change is logged below.

## Words

| Word | Meaning |
|---|---|
| Block | a box of the main diagram (F0, F1 ... / D0, D1 ...): one panel, one approval |
| step | a, b, c ... inside a Block's panel: one piece of work with its state and buttons |
| element | something every Block or step must have (a column of the audit matrix) |
| role | what a button does; its state comes from the interface rules by role |
| state | where a step or Block is; one state function gives it from the status register |

## Marks in the audit

| Mark | Meaning |
|---|---|
| yes | present (checked by the tool) |
| NO | missing: to do, or to mark n/a with the reason in the records |
| plan | missing, with a recorded plan (what event or date makes it yes) |
| n/a | not applicable, with the reason (from the definition or the records) |
| ? | not known yet (e.g. the panel was not drawn since the check exists) |
| todo | the element exists in the standard but its check is not built yet |

## What every Block must have

| Id | Element | What | Checked | Since |
|---|---|---|---|---|
| B1 | In the diagram | the Block is in the workflow's list with id, name and what it does; the overview shows it | by the tool | 2026-11-23 |
| B2 | Steps readable | its steps are declared as data the tools can read (block_defs), not only inside the panel code | by the tool | 2026-12-09 |
| B3 | Approve last | the last step is 'Approve <Block>', always the operator's (AI never) | by the tool | 2026-12-07 |
| B4 | Step page | a step page for the operator (docs\steps\<Block>_*.md) and its Thai version | by the tool | 2026-12-08 |
| B5 | Manual | a section in the operator manual names the Block | by the tool | 2026-11-23 |
| B6 | Coverage column | the coverage table (panel_capabilities.md) covers the Block | by the tool | 2026-12-06 |
| B7 | Register agrees | the dependency audit has no FAIL for the Block; panel, overview and register show one state | by the tool | 2026-12-10 |
| B8 | Look and feel | built on the shared base; the look and feel document matches the code (Cowork Look and Feel) | by the tool | 2026-12-09 |
| B9 | Situation test | every row of the interface rules played on the panel and matching | check not built yet | 2026-12-10 |
| B10 | Seen live | the panel opened on screen after the last change and checked by the AI agent (date in the records) | recorded by the AI agent | 2026-12-07 |
| B11 | Scope | the Block declares whether it is per site (one for every scenario) or per scenario, and its panel names the scenario when it is per scenario | by the tool | 2026-12-10 |
| B12 | Standard sections named | before any panel code, the Block's rows document (docs\block_rows\) has a section 'Standard sections applied': each section of the Cowork Panel Standard this Block's steps touch (builds, attention, ways in, review, Thai...) and how it is met. Building a panel starts by reading the standard | by the tool | 2026-12-10 |
| B13 | Writer of the city model | only the Blocks that build the city model (F6a, F6b, F6) have results inside its folder; every other Block hands over a package that one of them writes in | by the tool | 2026-12-10 |
| B14 | Rows current | the Block's rows document (docs\block_rows\) is changed in the same turn as its code and before it: it is not older than the Block's code. A behaviour is a row first (agreed with the operator), then a situation test, then code; afterwards the rows say what was built and what differs. The audit compares the rows file with the Block's code files (table key 'rows_code') | by the tool | 2026-12-12 |
| B15 | Buttons from the record, through the table | every button of the Block's panel gets its state (active / grey and the reason) from ONE place: the rules engine's activation (R-A1-R-A10), reading the steps' records (blocks.json state, the register, the approval) and this table. No other code switches a button: not the footer's own test, not the window's mode (work / reference is itself a state of the table: 'approved', 'approved, waiting for you'), not a lock list. A new rule is a table row first. | by the tool | 2026-12-15 |

## What every step must have

| Id | Element | What | Checked | Since |
|---|---|---|---|---|
| S1 | Purpose | why this step, and what it gives the next steps (shown in the step) | by the tool | 2026-12-06 |
| S2 | State check | a check that gives the step's state from its files; it may only add detail against the register | by the tool | 2026-12-06 |
| S3 | Result in the catalog | what the step makes is in the relationship table (catalog), or the step only decides / reviews | by the tool | 2026-12-08 |
| S4 | Inputs declared | each result lists the results it is built from (or is a source) | by the tool | 2026-12-08 |
| S5 | Build recorded | the last build was recorded by the code that made it (panel job or controller run), not only seen | by the tool | 2026-12-09 |
| S6 | Viewers | QGIS / 3D / QT Modeler declared for the step, or n/a with the reason | by the tool | 2026-12-07 |
| S7 | AI may do it | what the AI agent does when asked (ai_action), or 'AI: never' with the reason | by the tool | 2026-12-06 |
| S8 | Button roles | every button the step shows has a role in the interface rules | by the tool | 2026-12-10 |
| S9 | One state | the step's own check and the register agree (no red against the register) | by the tool | 2026-12-10 |
| S10 | Results shown | a step that makes results shows them in its panel (numbers, a table, a picture), not only a file name: its 'shows' says what. A step that declares 'ways' (a model run's results) offers the three ways in: report, viewer and the AI agent's review as a page of its own, asked for when the report is opened (T8); a results table or chart drawn in the panel is a gap (they belong in the report) | by the tool | 2026-12-10 |
| S11 | Engine runs are builds | a step that runs an engine declares builds (§3a): each run shows what it makes, its state and its views. A bare run button in the step's body is a gap; the steps built before this rule are listed in 'legacy_bare_runs' and converted when their Block is detailed | by the tool | 2026-12-10 |
| S12 | Checked on screen | the AI agent looked at the drawn step (a screenshot) against the standard's screen-only rules ('standard_sections' with check 'screen') and recorded it (panel_table.py screen); '?' until then. A step is not reported ready without it | by the tool | 2026-12-10 |
| S13 | A build the register allows, or a clear blocker | every build of the step may run, or is refused only because an EARLIER BLOCK of the same step is not done (the panel says 'waits for'); a refusal caused by another step's input is a gap: the block would need a person to fix something outside it (accept the input as it is, or fix that step). The panel shows a refused build's button disabled with the reason, never a 'Not yet' after the press. | by the tool | 2026-12-14 |
| S14 | The drawn buttons match the record | the buttons the step last drew as active (blocks_shown.json) are exactly those the table makes active for the step's recorded state; a button active on screen that the table greys, or a press the record waits for (Accept for 'to accept') that is not drawn active, is a gap. The AI agent's pointer names only a button the record makes active. | by the tool | 2026-12-15 |
| S15 | The picture follows the block | a block that makes or decides something has a picture of its own on the panel map (Panel Standard §3c): its 'picture' (ax, P) draws what it makes, coloured by class or by who decided, with a counted legend, or a 'need ...' hint when not built; or 'n/a: why' when the map cannot show it. The step's draw is the overview (all blocks closed). The Approve block: n/a | by the tool | 2026-12-15 |
| S16 | An Accept after the action | a block that does an action (a build, a run button of its own, a review list written, a decision) ends with an Accept, pressed by the operator or by the AI agent acting as the operator on the operator's word (outside the panel): the block is green only once an Accept is recorded after its last action; the approval of the step counts as the Accept of every action before it. Exempt: the Approve block, a link-only block that makes nothing, a block whose own button is an Accept (rows KIT_accept_rows.md AA1-AA7) | by the tool | 2026-12-20 |
| S17 | Status from the one script | the block's state, line, gating and owed press come from block_status.evaluate - the one calculation the panel draws from and the command line (block_status.py), the after-run report (controller.py run) and the AI agent read; an open panel's last drawing agrees with it; nothing else works out a state (rows KIT_status_script_rows.md BS1-BS9) | by the tool | 2026-12-20 |
| S18 | The panel runs the code on disk | an open panel of the step runs the code on disk: when a file it loaded changed, its header shows the orange 'older code' line with Reopen, and the status script lists it; QGIS reloads its listener in place; the helper and watchdogs restart themselves (rows KIT_code_sync_rows.md CS1-CS8, rules R-C1 to R-C5) | by the tool | 2026-12-22 |

## Button roles

Every button has exactly one role; its state comes from the rules below by role.

| Role | What it does | Buttons whose label starts with / contains |
|---|---|---|
| run | starts the step's work (an engine, a write, a model run) | 'make', 'build', 'write', 'find', 'run', 'compute', 'trace', 'fetch', 'rebuild', 'propose', 'cut', 'extract', 'apply', 'check the run', 'test', 'full run', 'short test', 'get', 'download', 'create', 'prepare', 'read the run', 'measure', 'ai built:', 'take my edits in', 'register' |
| look | shows something; never changes anything | 'show', 'open in', 'picture', 'view', '3d', 'qgis', 'qt modeler', 'the report', 'open the report', 'open map', 'compare', 'english', 'ภาษาไทย', 'เปิดรายงาน', 'earlier reviews', 'open the review', 'เปิดการทบทวน', 'next ►', 'next stop', '◄ previous', 'copy x,y', 'copy lat,lon', 'previous', 'in qgis', 'review in qgis', 'in 3d', 'open the settings file' |
| ask-ai | sends the step to the AI agent | 'ask the ai agent' |
| stop-ai | withdraws a request from the AI agent | 'stop the ai agent' |
| accept | accepts the AI agent's result (or the operator's own result that writes into a model) | 'accept' |
| send-back | returns the AI agent's result with a note | 'send back' |
| mark-done | the operator says a manual / card step is done | "i've done this", 'mark done', 'done', 'not needed' |
| decide | the operator's decision on one item of a review list (or all shown); it changes the step's result | 'keep', 'drop', 'merge into', 'use it', 'ask in the field', 'not now', 'clear my mark', 'take in my qgis decisions', 'mark all', 'your direction for all', "the rule's answer for all", 'to the field for all', 'undo the last whole-class action', 'confirm the marks on the rebuilt items', 'to the field', 'keep it as it is', 'remove it', 'ok', 'problem (write a note)', 'draw it', 'nothing here' |
| reopen | opens a done step again | 'reopen' |
| rerun | sets aside this step and what was built from it, or undoes that | 'rerun from here', 'undo the rerun' |
| earlier | opens another panel (the earlier panel for this part, or another step's panel, which keeps its own lock) | 'open the earlier panel', 'earlier panel' |
| approve | the operator approves the Block | 'approve' |
| redo-block | the operator reopens an approved Block for work | 'redo this step', 'redo this block' |
| edit | opens an editor or a file for the operator to change (a model application's editor, a settings file) | 'edit', 'settings', 'add a local file', 'digitize a new layer' |

## Interface rules: step states

| State | When | Shows | Active roles | Framed | Next line |
|---|---|---|---|---|---|
| locked | an earlier Block not approved, or an earlier step of this Block not done | grey, 'locked until ...' | look, earlier | - | Locked: <what> must be green first |
| waiting | ready; 'I do it' ticked (or 'AI may do it' not ticked) | amber 'waiting for you' | run, look, ask-ai, mark-done, edit, rerun, earlier, decide | black frame on run (mark-done for a card) | Next: step x (<title>) - press '<run>' |
| ready for AI | ready; only 'AI may do it' ticked | amber; the sequence (1) Ask (2) it works (3) Accept, (1) current | ask-ai, run, look, edit, mark-done, earlier, decide | black frame on ask-ai | Next: press 'Ask the AI agent to do it'; then wait for its result and press 'Accept' |
| running | a job of this step runs | blue 'running' with the start time | look, stop-ai | - | Wait: step x is running (the console shows it) |
| with the AI agent | a request is queued (amber) or worked on (blue) | amber / blue; the sequence on (2); 'not connected' when no agent | look, stop-ai | - | Wait: step x is with the AI agent; then press 'Accept' |
| to accept | the AI agent posted a result | amber 'AI agent finished: accept?'; the sequence on (3) | accept, send-back, look, run, decide | black frame on accept (purple when the AI agent points) | Next: step x - press 'Accept' |
| check disagrees | the step's check says redo, the register says current | amber; both views on the line; the AI agent asked once | run, look, ask-ai, edit, earlier, decide | black frame on run | the check and the register disagree - the AI agent is looking |
| out of date | the register says a result is out of date, or the last run failed | red 'redo' with the reason | run, look, ask-ai, rerun, edit, earlier, decide | red fill on run | Must do now: step x is out of date - press '<run>' |
| set aside | the register: set aside for a rerun | grey 'not started' | run, look, ask-ai, edit, earlier, decide | as waiting | as waiting |
| done | the check and the register agree that it is done | green 'done' | look, reopen, rerun, run, ask-ai, earlier, edit, decide | - | - |
| not needed | the operator marked the step not needed, with the reason (e.g. a short test when the full run already finished) | green 'not needed: <reason>'; counts as done | look, reopen, earlier, rerun | - | - |
| filled from an existing result | a result made before the step existed is taken in without a rerun; its build is recorded at that moment with where it came from | green 'filled from <source>' | look, reopen, rerun, earlier | - | - |
| done, provisional | done with decisions still the rule's or the AI agent's | purple '~ done, n provisional' | look, reopen, ask-ai, mark-done, earlier, decide, run, rerun | purple frame on ask-ai (second target) | Optional: step x has n provisional decisions |
| results line (a results step) | a step with a results path (report, review, Accept) | the results line under the step | look, ask-ai (from step 1 of the results part), mark-done (Skip the review, idem), accept (when the sequence wants it) | the sequence's button | as the sequence |

## Interface rules: the Approve step (always the operator's)

| State | When | Shows | Framed |
|---|---|---|---|
| not yet | a step before it is not done | Approve grey, the reason under it | - |
| can approve | every step before it is done | Approve bright green, active | red fill when later Blocks wait for it, else black frame |
| approve ahead | only steps left to the AI agent remain | Approve bright blue, active | black frame |
| approved ahead | approved ahead; the AI agent's steps not done | grey 'Approved by you; counts once the AI agent has finished ...' | - |
| approved ahead, waiting for your Accept | approved ahead; the AI agent has done its part but a block it left is in review (the Accept is the operator's) | grey 'Approved by you; waiting for YOUR Accept of block x (the AI agent has done its part)' | the Accept button of that block (sequence) |
| approved ahead, counted | the AI agent's steps are done - also when an older approval exists | written as the operator's approval (with the ahead date) | - |
| approved | the approval is newer than every result of the Block | green; Approve grey 'Approved' | - |
| approval stale | a result of the Block was built after the approval, or is out of date | red 'Approve again: <why>'; Approve active | red fill |
| reference | the panel is an approved step opened to look back | Approve grey 'An approved step, opened to look back: Redo this step to change it' | - |

## Interface rules: the Block (panel header and overview, one state)

| State | When | Panel | Overview |
|---|---|---|---|
| not started / in progress | not approved | work mode | grey / amber |
| approved | approved and not stale | reference mode; work roles inactive; redo-block active | green tick |
| approved, waiting for you | approved and not stale, but a block holds the AI agent's result to accept (stored 'review') | work mode by itself (opening and while open), header note 'WAITING FOR YOU: block <b> ... The approval stays'; back to reference when every block is green and the approval holds | green tick (opens for work) |
| accepted (provisional) | approved with provisional decisions | reference mode | purple ~ |
| needs redo | the approval is stale (register); for a Block the register does not know, an earlier Block approved after it | work mode, 'NOT APPROVED ANY MORE ...' | red, with the register's reason |
| locked (look ahead) | an earlier Block not approved | work roles inactive | grey 'look ahead' |

## Rules

1. The rules engine (`common\cowork_ui\rules_engine.py`) decides every state, sequence and target from the `decide` rows of this table, in their order; the panels only draw its answer. In the absence of an exception the rule decides; an exception is a row of `exceptions`, agreed by the operator, never a branch in the code. Every decision carries its rule or exception id.
2. One state function: the panels, the overview, the audit and the AI agent's commands read the same state. A step's own check adds detail; it never sets the colour against the register.
3. Every button has exactly one role; what is active and framed comes from the rules above by role.
4. A behaviour is first a row here (agreed with the operator), then a situation-test row, then code that reads it.
5. One target per panel (the Next line and one framed button); at most one red.
6. On a step whose AI action is a model run, 'Ask the AI agent' is the operator's OK for one run: its question says what runs, how long it takes and what is written; the request carries the OK.
7. The AI agent points only at a button the step shows now; if it goes away, the step's own target is framed.
8. A Block or step is ready when the audit of this table shows no NO for it (or each NO has a planned date), the dependency audit has no FAIL, and the look and feel check passes. The AI agent reports these results to the operator.
9. When a Block or step is added or changed, the AI agent runs the audit of this table and fills the gaps before saying it is done; a new kind of element found while working goes into this table first.
10. A step with results opens on them when the panel opens, even when it is done, and offers the three ways in: the Report (browser, EN + TH), the viewer that fits (QGIS, 3D) and the AI agent's review (a page of its own) (block key 'ways': report, viewer, review). Tables and charts of results live in the report, never in the panel (operator 2026-12-10: 'table and chart should be part of the report, not the panel').
11. Every step shows its sequence row: its presses in order - each build with a run button, then (results steps) Open the report, The review, Accept, Approve - the current one yellow and framed with its button, the Next line naming it; a step out of date only by its review stays in the results part; the sequence frames only its own button (no fallback). Shown with two presses or more, in place of the 'With the AI agent' row (panel_common.sequence_row / _sequence; colours SEQ_COL).
12. A results step shows one sequence row, '① Open the report → ② The review → ③ Accept → ④ Approve', in place of the 'With the AI agent' row: the current one yellow with a black frame, the ones before ticked (a skipped review grey), and its button framed. Opening the report and the review from the panel is recorded per report stamp; the step is done only when its results are accepted for the current report; an early pointer at Accept does not win over the sequence (block key 'results_seq'; kit report_review.sequence).
13. A report of results opens in the browser (it is not drawn in the panel); the AI agent's review is a page of its own (EN + TH, signed by the project technical consultant, linked to the report it read). When the operator opens a report with no current review, the panel asks once per report whether the AI agent should review it; the step shows one line (none / current / out of date, the count of points) with Open the review. Every review stays with the run (review_history, never deleted), to revisit when a question comes up; a new report makes the review 'out of date' (block key ways['review']).
14. Building or changing a panel starts from the Cowork Panel Standard (forced): the Block's rows name the standard sections they apply (B12) before any code; the audit checks what code can (S11 builds, ...) and the AI agent checks the rest on screen and records it (S12) before saying the step is ready.
15. R-S1 Results sequence: a press of 'Open the report', 'Ask the AI agent to review' or 'Skip the review' is recorded as an event against the report's stamp read at the moment of the press, never the stamp of the last redraw (situation F4-K1).
16. R-S2 Stale is derived, never stored: an approval, an acceptance or an 'opened' is stale only when an event or dataset in its lineage is NEWER than it (the events table / register's built times; an 'out of date' input counts as newer). With no newer event or dataset it cannot be stale. A file's modification time without a recorded action is a weak event: close it by recording the build (audit L). One function: approval_state.newer_than (situations F4-S1, F4-S2).
17. R-S3 Every panel action that others depend on (Make, Open, Ask, Skip, Accept, Approve) writes an event: who, when, and the version of the dataset it acted on, read when the button is pressed. The panel's colours and permissions are derived from these events and the artifact catalog, nothing else.
18. R-S4 The Approve block's state is ONE function of the events (common\cowork_ui\approval_state.approve_state): inputs are the approval event, the approval made ahead, the state of each block before it, the newest event of the step and the reference-view flag; the answer is one of approve_states with its line, whether the button is on, and whether an approval made ahead is now to be written. Panels draw the answer; they do not decide it. Every state of approve_states has a situation (F4-S3 to F4-S10).
19. R-W1 Every button press is an event (panel_events.jsonl in the step folder): label, the sequence's wanted button, every block's state, whether the press was the wanted one. R-W2 On every redraw the panel checks itself (panel_events.issues): the sequence wants a button that is missing or off, or a block waits for an AI agent that is not connected; an issue and its end are each written once. R-W3 The watchdog (common\status\panel_watch.py) follows the event files and tells the AI agent (Monitor); it only reports, never presses, approves or changes a state. R-W4 A panel registers itself: an open event and a heartbeat (panel.alive, every 5 s) while open, a close event and no heartbeat when closed; the watcher reports opened, closed, and stopped without closing (heartbeat older than 20 s). R-W5 (revised 2026-12-22) A panel's code age is code sync's answer (R-C1 to R-C5), not the heartbeat's start time: the start time missed QGIS, the page helper and the watchdogs, and was reported only by a watcher. Situations F-W1, F-W2, F-W4, F-W5.
20. R-C1 Code sync (2026-12-22, rows KIT_code_sync_rows.md): no hand-kept version number decides whether a running program is current. A program's code is the list of project source files it has loaded, with size and modified time, taken at start (common\code_sync.py). R-C2 Every long-running program that loads kit code registers at start (%LOCALAPPDATA%\cowork\running\<pid>.json: kind, script, arguments, start, files) and leaves at a clean exit: step panels and overviews (panel_common.code_sync_bar), the QGIS viewer (qgis_listener_boot.py), the page helper, the watchdogs. An engine run is not registered and never changes code mid-run. R-C3 Each kind reacts by what it can do safely: QGIS reloads its listener in place (stop, reload, start with the state handed over; the layers stay); a panel or overview shows an orange line 'This window runs older code than the files' with Reopen (same program, same arguments); a program with no window (helper, watchdog) restarts itself. R-C4 The status script lists every program on older code ('Reopen these before trusting them'); the AI agent reopens what it started and tells the operator about the rest; a panel's state is not trusted from older code. R-C5 A program that loads kit code is added only with its registration (a new kind of program is a row here first). Checks: S18 (auto:code_sync), §7 item 12.

## The rules engine: its rules, in the order it takes them

`common\cowork_ui\rules_engine.py` runs each group in this order; 'first': the first rule that applies decides; 'each': every rule that applies, in turn. A rule marked 'planned' has no code yet.

| Group | Pick | Rule | When | Result |
|---|---|---|---|---|
| state.check | each | R-S0 | always | the step's own check gives the first state and line (E2) |
| state.check | each | R-S4 | the check says redo, the register says every result is current | waiting (check disagrees): both views on the line; the AI agent is asked once |
| state.activity | first | R-S1 | a job of this step runs | running (blue), with the start time |
| state.activity | first | R-S2 | an AI request is worked on / queued | running (blue) / with the AI agent (amber); 'not connected' when no agent |
| state.activity | first | R-S3 | the AI agent posted a result and the step is not out of date | to accept |
| state.activity | first | R-S4b | the check disagrees with the register and the step waits | no change; the AI agent is asked to look (once) |
| state.activity | first | R-S5 | a manual step | done when marked done, else not started |
| state.activity | first | R-S6 | the AI agent's result was accepted and the check has nothing | done |
| state.register | each | R-S7 | the register: an artifact of the step set aside, or out of date while the step shows done / to accept | set aside (not started) / out of date (redo), with the register's reason |
| state.register | each | R-S16 | the step's check says done, the step is not exempt (the Approve step, a manual step, its own acceptance action or Accept, a results sequence, a link) and the newest build of its artifacts is newer than its Accept and than the Block's approval | to accept (the operator's own action): 'done <date>: look at the result, then press Accept'; Accept active and framed; pressed by the operator, or by the AI agent acting as the operator on the operator's word (rows KIT_accept_rows.md AA1-AA7, AD1-AD9) |
| state.results | first | R-S12a | the results sequence is accepted for this report and every press is current | done ('results accepted for this report'); over R-S7 only where an exception allows it |
| state.results | first | R-S12b | the step shows done but its results are not accepted for this report | waiting, the sequence's text first |
| state.approve | each | R-S8 | the Approve step and the approval is older than a result of the Block | out of date: 'Approve again: <why>' |
| state.order | each | R-S9 | not started and every step before it done | waiting ('I do it' ticked or AI not ticked) / ready for the AI agent |
| state.order | each | R-S10 | done, but an earlier step (or Block, strict) is not green | not started: 'done before, counts again when ...' |
| state.show | each | R-S13 | done and accepted by someone | the line says who and when |
| state.show | each | R-S14 | the operator left a note and the step is not done | the line shows the note |
| state.show | each | R-S11 | done with provisional decisions (workflows with a purple palette) | purple '~ done, n provisional' |
| state.show | each | R-S15 | locked by an earlier Block | the line says 'locked until ... is green' |
| sequence | each | R-Q1 | the step has builds with a run button, or a results path | presses = those builds in order, then Open the report, The review, Accept, Approve <Block> |
| sequence | each | R-Q2 | always | the current press = the first build not built and current; then the results part |
| sequence | each | R-Q3 | a build without a run button | not a press |
| sequence | each | R-Q4 | two presses or more | the row is shown in place of the 'With the AI agent' row |
| target.pointer | first | R-T1 | the AI agent points at a step that is not done | that button, purple, with its reason |
| target.step | first | R-T2 | it is running or with the AI agent | none; 'Wait: ...' |
| target.step | first | R-T3 | it is locked by an earlier Block | none; 'Locked: ... must be green first' |
| target.step | first | R-T3b | an approved Block with a step waiting for the operator's Accept (the AI agent's result) | the panel is in work mode (state 'approved, waiting for you'), so R-T4 does not apply: the target is that step's Accept (R-T6) |
| target.step | first | R-T4 | reference mode (approved Block) | 'Redo this step', red |
| target.step | first | R-T5 | it has a sequence and waits for a press | the sequence's button (red when out of date, else black); none when the sequence waits; never another button |
| target.step | first | R-T6 | to accept | Accept, black; the line says the AI agent finished, or for the operator's own action (R-S16) that the step is done: look, then Accept |
| target.step | first | R-T7 | ready for the AI agent, or 'AI may do it' ticked and waiting / out of date | Ask the AI agent (to do it), red when out of date |
| target.step | first | R-T8 | the Approve step | Approve, red |
| target.step | first | R-T9 | out of date | the button the register names to rebuild, red |
| target.step | first | R-T10 | otherwise | the step's declared next button, black |
| target.second | first | R-T11 | a step done with provisional decisions | Ask the AI agent to go through / Mark all shown, black (in reference mode: the line only) |
| active | each | R-A1 | every button | its role: a specific role its label names (ask-ai, accept, decide ...) first, then the job the author declared (kbutton kind run / look / qgis), then 'run' / 'look' by its label |
| active | each | R-A2 | always | active when its role is in the step state's 'active' list; otherwise grey, with the reason |
| active | each | R-A3 | reference mode (approved Block), unless a step waits for the operator's Accept (then work mode: rows KIT activation 11 W1-W3) | only look, earlier and redo-block active: 'Approved: press Redo this step to change it' |
| active | each | R-A4 | a run button whose inputs the register says are not current | grey: 'waits for: <what>' |
| active | each | R-A5 | the step is locked by an earlier Block or step | look and earlier only: 'Locked: <what> must be green first' |
| active | each | R-A6 | the step is running or with the AI agent | look and stop-ai only: 'Wait: ...' |
| active | each | R-A7 | a button with no role | grey: 'This button has no role in the panel table: tell the AI agent' |
| active | each | R-A8 | the Approve button | by the table's approve_states (the Approve box) |
| active | each | R-A9 | a button of a results step's results line | look always; ask-ai and Skip from the results part on; Accept when the sequence wants it |
| active | each | R-A10 | a look button its owner shows grey because there is nothing to show yet (no data until built, a viewer not installed) | stays grey with the owner's reason; the engine never switches it on |
| active | each | R-A11 | an operator-only block (ai=False, AN1) waits for the operator (waiting / out of date / set aside / check disagrees) and has an Accept button of its own | the Accept is active: it is the block's own press (not the acceptance of an AI result) |

## The standard's sections and how each is checked

Building or changing a panel starts from `Cowork Panel Standard.md`. What code cannot check, the AI agent checks on screen and records (S12).

| Section | Checked by |
|---|---|
| §1 regions of a step panel: same order, same place in every panel | kit (step_panel); screen |
| §2 the block contract: id, title, check, body, why, gives, views / builds | S1, S2, S6; check_capabilities.py |
| §3 viewers declared per step | S6 |
| §3a builds: every engine run is a build with its state and views | S11 |
| §3b sources and rerun: 'Rerun from here' in every block | kit (StepBlocks); check_capabilities.py |
| §3c one picture per block: the map follows the block opened last, counted legend | S15; screen (S12) |
| §4 review list: the shared list for item decisions | kit (the shared review list); check_capabilities.py |
| §5 the step's state comes from one check | S2, S9 |
| §5 jobs and AI requests end visibly (running, done, failed, revoked) | kit (BackgroundJob, StepBlocks); situations |
| §6 status register: every result in the catalog, its inputs, its builds recorded | S3, S4, S5 |
| §6 gating, approval, provisional: identical in every workflow | S2, S9 |
| §6a the status, process and permission controller | S5, S13; audit_dependencies.py |
| §6b the Approve button: last, operator-only, the shared widget | B3; check_capabilities.py |
| §6c attention: one target, the AI agent's pointer, the 'AI may do it' sequence | kit (panel_common.StepBlocks; no per-panel code) |
| §6c an answer waiting for Accept comes first in its step | kit (StepBlocks._footer) |
| T6/T7 results shown: report, viewer, review (no tables or charts in the panel); T8 the AI agent's review; §6c the results sequence | S10; situations; screen |
| §6d button roles | S8 |
| §6e a clear path in every block: blocker line, accepted inputs, autopilot | S13 |
| §6f the AI decides by class, the operator overrules | S8 (decide role); screen |
| §6g one source for button states: the record, through the table | B15, S14 |
| §7 acceptance checklist, 'panel ready' | this audit (standard coverage A-std) + the checks it lists |
| §7 item 12 code sync: no open program runs older code than the files | S18; code_sync.py list; block_status.py |
| §7a the periodic dependency audit | audit_dependencies.py |
| §8 where it lives in code | not a panel rule: a map of the code |
| Thai: a step page in Thai; a report in Thai has a Thai option in the panel | B4; screen |
| readable: the button to press is the obvious one, labels say what they do, nothing cut off | screen |
| look and feel: colours and fonts from the palette | look_and_feel.py --check; screen |

## How to use it

- **Building or changing a Block or step:** first the rows here (and in the catalog), agreed with the operator; then the code; then `panel_table.py audit --config <cfg> --block <Block>`. It is done when the Block shows no NO (or each NO has a plan), the dependency audit has no FAIL and the look and feel check passes.
- **Seeing it:** the operator asks for "the panel table" (this document) or "the panel table audit" (the project's `docs\panel_table_<workflow>.md`).
- **Improving it:** a new kind of element or state found while working is added to the JSON first, logged in the changes, and the standard regenerated.

## Changes

| Date | Change | Why |
|---|---|---|
| 2026-12-22 | Decide role: 'Confirm the marks on the rebuilt items' (the class box of N1b e, f, g, rows 17 CF1). It had no role, so R-A7 kept it grey for good: after a rebuild the operator could not carry the marks over and the block's Accept stayed grey ('first: the remedies decided'). Also the answers of N1b e and f's direction choices (segment types, structure types, X1 / X2 answers), 15 labels with no role (dry run 2026-12-22 01:59). | found while the AI agent operated the DSM panels as the operator's QC (operator 2026-12-22: 'operate the panels so that it will be a QC in itself'); N1b g after the open-links rebuild |
| 2026-12-20 | Element S17 'Status from the one script': block_status.py is the only place a block's state is worked out; StepBlocks.refresh draws its answer; controller.py run ends with its chain report (stale approvals, the next press, who and when); block_status_check.py (BS9) checks there is no second calculation. | operator: 'The block panels status should be a script, not your independent read' ... 'Build it first' |
| 2026-12-20 | Rule R-S16 'an Accept after every action' (state.register): a step done by its check whose last build is newer than its Accept and the approval is 'to accept' until the Accept is pressed; the kit's footer Accept; the command-line accept for the AI agent acting as the operator on the operator's word (rows KIT_accept_rows.md AD1-AD9). | operator: 'after each action, the accept button is needed ... Build it' |
| 2026-12-20 | New element S16 'An Accept after the action' (rows KIT_accept_rows.md AA1-AA7); the audit reports it per block. The mechanism (the kit's footer Accept, state 'to accept' after an action) waits for the operator's agreement to the rows. | operator: 'after each action, the accept button is needed. It can be done by the operator or ask Claude to act as operator which is outside the control of the panel. This should be in the rule and when a panel is built use this rule to audit the presence.' F1 f had no Accept unless the AI agent ran it. |
| 2026-12-20 | Rule R-A11: an operator-only block's own Accept is active while the block waits for the operator; rows AN1 / AN2 (KIT_activation_rows.md). | operator, F1 rebuild cowork: 'there [is] no accept in F1 e' - its Accept (the operator's, ai_action never) matched the role 'accept', which the table switches on only in 'to accept' (an AI result waiting), so it was grey in 'waiting for you' since the activation of 2026-12-15. |
| 2026-12-14 | New element S13 (a build the register allows, or a clear blocker); the catalog may declare an input as ACCEPTED (built on it as it is); a refused build's button is disabled with the reason (builds_frame). | operator: 'The steps should have a clear path of buttons for me or the AI should do it. If there is nothing for me to do, the AI should run the step, turn green and move on.' N1 block i could not run (its base DSM v1 was out of date in another workflow) and showed a button that answered 'Not yet'. |
| 2026-12-14 | Role 'run' also matches 'Take my edits in' (a refresh of a layer the operator edits in QGIS). | the audit's S8 found N1 e's button 'Take my edits in' with no role once the panel was drawn; a rule without a role is not enforced. |
| 2026-12-12 | New element B14 'Rows current': the Block's rows document is not older than its code (key rows_code lists the code files per Block). | operator: 'you are making changes to the table rows also. Correct? I should not have to ask. It should be in the skill or rules.' The corridor test of N1 was coded before its rows were written; the rule 'a row first, then code' had no check. |
| 2026-12-12 | Role 'decide': the answers of the N1 problem list (it continues, not a channel, to the field, add it, burn through, line is off, culvert line, 2D bridge, keep, remove) match it. | N1 d's list was never drawn on screen before the pady fix; once drawn, the audit found its answer buttons with no role (S8). |
| 2026-12-12 | Role 'decide': the label 'Clear every obstruction' matches it. | N1 d gained one class decision that makes every obstruction on the main channels a clear channel (burn / culvert by class), with the hump limit set in the panel. |
| 2026-12-12 | Role 'decide': labels 'Outside the city boundary: leave to terrain' and 'Decide again outside the city boundary' match it. | N1 d gained the operator's rule (outside the admin boundary, leave to terrain); its two buttons are decisions, one undo step. |
| 2026-12-10 | Role 'look': labels starting 'Open the structures' / 'Open the city model' / 'Open the geometry' / 'Open the scenario card' / 'Open the settings file' match it (R-A1). | the F6a / F6b / F6 panels have these buttons; the audit found F6b a's 'Open the structures hand-over' with no role once the panel was drawn. |
| 2026-12-10 | T9 confirmed, no change to the logic: a step approved with provisional decisions stays PURPLE (its block, the sub-block square and the tile) and the next steps may go on; green only when the marks are the operator's. The Approve does not adopt older marks. | operator: 'adopting provisional marks makes the step purple and keeps a block from being green (all steps approved); this allows the process to move forward while noting that some steps need more attention' |
| 2026-12-10 | Rules R-W1..R-W5 (the panel watchdog, with panel open / heartbeat / close and the old-code report): press events, self-check issues, the watcher; button_state: Accept follows the results sequence in 'waiting' (R-A9). | operator: F5 d's Accept stayed grey after the report and review were opened; 'put in a watchdog that notifies you what has been clicked, then the table is updated and the next button activated' |
| 2026-12-10 | First version: Block elements B1-B10, step elements S1-S9, button roles, step / Approve / Block states (from the Panel Standard draft 6d), the rules. | operator: development based on a written table, seen on request, used to audit each Block so nothing is forgotten |
| 2026-12-10 | Mark 'plan': a gap with a recorded plan (e.g. a build recorded at its next run), so planned gaps are told apart from forgotten ones. | working through the first flood audit: 13 builds were only 'seen' by the register and can only become 'recorded' at their next build (no recomputing) |
| 2026-12-10 | S3 reads the step's own 'makes' declaration: 'n/a: <reason>' counts as n/a (a step that decides or links, and says so in its definition). | F0 b, F0 e, F1 b and F5 a already declared why they make nothing; the audit had reported them as gaps |
| 2026-12-10 | S6 counts per-build viewers (a step whose builds declare qgis / d3 / qtm) as declared. | F0 f and F1 a declare their viewers per build, not per step |
| 2026-12-10 | Card steps the AI agent may do carry their ai_action (f_steps CARD_AI); every step with 'AI may do it' says what the AI agent does. | S7 gaps on F0 a-f, F1 b, F4a c, F4 d, F6b e/f, F7 c |
| 2026-12-10 | Step states 'not needed' (with the operator's reason) and 'filled from an existing result' (T1, T2). | F4 Run: the short test is not needed for p12 (the full run finished), and the run is taken in from p12 without recomputing (operator: 'no recomputing') |
| 2026-12-10 | Rule: Ask on a model-run step is the operator's OK for one run (T3). | the standing rule 'the AI agent runs a model only on your OK for that run' was only written in a card's text |
| 2026-12-10 | Step element S10 Results shown (T4). | operator: 'the run block to display statistics and result including BC parameters derived at a minimum' |
| 2026-12-10 | Block element B11 Scope: per site or per scenario (T5). | writing the F4 rows: whether the mountain geometry is per site or per scenario was decided only because the rows had to say it |
| 2026-12-10 | Role mark-done also matches 'Not needed' (the button of the state 'not needed'). | F4 b: the operator marks the short test not needed, with the reason |
| 2026-12-10 | T6: rule - a step with results opens on them and offers Report / viewer / Chart ('ways'; kit: StepBlocks opens a done step that has 'ways'). | operator on F4 d: 'I have not seen any result from the run. So step d should be available open for me to select the report... include showing in QGIS... the rain graph and the flow graph' |
| 2026-12-10 | T7: S10 checks the three ways in for a step that declares 'ways'. | the same; F6 d, F7 and D8 get 'ways' when they are detailed |
| 2026-12-10 | T8: rule - the AI agent's review at the top of a results report and in the panel, kept in step with the report; S10 checks 'review' among the ways in. | operator: 'AI do it should summarize the report and potential problem for me on screen after I click on it... summarize it at the top of the report' |
| 2026-12-10 | role 'look': a report's language switch and 'open the report' in Thai (English / ภาษาไทย / เปิดรายงาน); standard §6c: an answer waiting for Accept comes first in its block, a block's engine runs are builds (§3a). | operator: 'It should have TH option in the panel ... the buttons in step d seem nondescript ... not up to latest standard' |
| 2026-12-10 | B12 standard sections named in the rows; S11 engine runs are builds (bare run buttons are gaps, legacy list); S12 checked on screen; 'standard_sections' maps each section of the standard to its check (code or screen); rule: a panel is built from the standard, forced by the audit. | operator: 'It should be in the methodology document that when building each panel, it should refer to the panel standard. It should be routine and forced.' |
| 2026-12-10 | T8 rewritten: the report opens in the browser, the AI agent's review is a page of its own, asked for once per report when it is opened; the panel shows one line; every review kept for later questions. Role 'look': open the review, earlier reviews. | operator: 'just open the html report. No need to include it as part of the panel'; 'pop up the report and when ask if I want AI to review it and open a separate page'; 'the review ... should be available after the run and ... for revisit in case there are questions' |
| 2026-12-10 | T6 / T7 rewritten: the ways in are report, viewer and review; a results table or chart in the panel is an S10 gap (the check reads the step's body). New rule: the results sequence row (① report → ② review → ③ Accept → ④ Approve) with its framed button, recorded presses and 'done only when accepted for the current report' (results_seq). Rows: docs/block_rows/F4b_F4run_rows.md section 12. | operator on F4 d (12:25): 'report and AI opinion should be a button that pop up the report in a browser. Also in the previous standard, you had highlighted buttons that need to be clicked on and in sequence'; (12:35) 'table and chart should be part of the report, not the panel' |
| 2026-12-10 | §6c: the sequence row is the standard for every step (builds with a run button, then the results presses); no fallback frame; one look for both sequence rows (SEQ_COL); build box and review line colours are palette roles in the look and feel. F4 d: d1 + d2 merged (Read the run). Rows: F4 section 13. | operator 13:20: 'it does not indicate the flow of the process by highlighting and stepping through the sequence as in steps d1-4'; 13:45: 'I like the sequence row. It should be standard way to advise the operator to step through' |
| 2026-12-10 | keys 'decide' (the rules engine's rules, in order, by group) and 'exceptions' (X-F4-c-1, X-F4-d-1, X-kit-1, X-F-legacy, X-site-1); first rule: the engine decides, exceptions are rows | operator: 'the table is the key to keeping everything consistent and in sequence'; 'allow for exceptions for each decision; in the absence of exception the rule is the source of decision'; rows KIT_rules_engine_rows.md, agreed 14:00 |
| 2026-12-10 | step_states 'active' column extended (rows KIT_activation 3.1: earlier always; done + run, ask-ai, edit; ...), a results-line row; decide group 'active' R-A1-A9 (engine, applied after the dry run) | operator: 'Yes, start' on KIT_activation_rows.md (A-G1-G7, the active column) |
| 2026-12-10 | role 'decide' (review-list decisions, Take in my QGIS decisions, Mark all shown); Next / Previous / copy -> look; Add a local file / Add another DEM / Digitize / Canopy heights -> edit; 'Sources (F0)' -> earlier; 'done, provisional' + run, rerun; 'not needed' + rerun; R-A1 order (a specific role's label first, then the declared kind); activation by role switched on for the flood panels | the activation dry run (rows KIT_activation 9.3); operator: 'Yes, apply and switch' |
| 2026-12-10 | Block element B13 'Writer of the city model' (audit: a Block other than F6a / F6b / F6 with a result inside the city model's folder is a gap); step-line rule T10: a locked step is not 'waiting for you' (the Block line names only steps the operator can act on now); T9: a decision step (review list) keeps the standard pattern - the AI agent's provisional marks count as 'done, provisional' and the Block's Approve states how many are provisional (no separate Accept on the step) | rows F5_city_bc_rows.md section 6 (T9-T11), agreed 2026-12-10 ('Yes, all as recommended') |
| 2026-12-10 | role 'decide' also names F5 b's three type marks (flow hydrograph / signed / normal depth) | F5 b's decision buttons had no role in the activation dry run (AC3) |
| 2026-12-10 | Approve state 'approved ahead, waiting for your Accept'; the 'counts once the AI agent has finished' text is only for blocks the AI agent still has to do. | operator approved F4 ahead (15:09) while the AI agent's review of block d was queued; the report had been rebuilt, which took back the 12:57 Accept, so d stayed in review after the AI agent finished and F4 never turned green; the line said only 'waiting for the AI agent' |
| 2026-12-10 | Rule R-S1 (results sequence): a press of 'Open the report' / 'Ask the AI agent to review' / 'Skip the review' is recorded against the report's stamp read at the moment of the press, not the stamp at the last redraw (situation F4-K1). | operator: F4 'nothing active to accept or approve'; the report had been rebuilt at 15:09 while the panel still held the old stamp, so the open was recorded for the old report and the new one showed as never opened, with no Accept |
| 2026-12-10 | Rules R-S1 to R-S4: stale is derived from newer events or datasets only; every action writes an event with the dataset version read at the press; the Approve state is one function (approval_state.py) with a situation per state. Controller.approval_stale and the pending-approval branch of the step panel now call it. | operator: bugs are fixed in the table or in how the table is read, not by patches; 'it is the data created from each action that determines whether it is stale; no newer action or dataset, it cannot be stale' |
| 2026-12-10 | Build role: 'Read the run' (F4 d1) added to the labels of the build role. | the audit S8 found the button without a role once the F4 panel had been drawn after the reopen |
| 2026-12-10 | Look role: 'Previous', 'in QGIS', 'Review in QGIS (right-click = decide)' (the review-list buttons). | audit S8 found them without a role once the F5 b panel had been drawn |
| 2026-12-10 | Look role: 'in 3D' (review-list button of F1 h). | audit S8 |
| 2026-12-10 | Run role: 'Measure the slopes' (F5 c1). | audit S8 |
| 2026-12-12 | Decide role: whole-class buttons of N1 d ('Your direction for all...', 'The rule's answer for all', 'To the field for all'). And 'Undo the last whole-class action'. | audit S8 (the live panel drew them) |
| 2026-12-13 | role 'decide': label 'passes along a lower route (no action)' (the N1 answer for a hump or a road the water passes beside) | audit S8 (the answer now also belongs to road crossings in N1 d) |
| 2026-12-14 | Run role: label prefix 'AI built:' (N1: the five AI steps' build buttons say it was built by the AI agent only). | audit S8 (operator: 'clearly indicate AI built only') |
| 2026-12-14 | Look role: label 'next stop' (N1 step k: Next stop along the channels). | audit S8: the stop buttons had no role |
| 2026-12-15 | block_states 'approved, waiting for you'; rule R-T3b; R-A3 not in reference mode when a step waits for Accept; the Accept line repeated under a review list; header 'AI agent not connected - connect...' (rows KIT_activation_rows.md section 11) | operator, D1 f: 'There is no active button for me to accept the block. I notice that this happens a lot.' and 'there should be a way in the panel to make the connection' |
| 2026-12-15 | Decide role: labels 'OK' and 'Problem (write a Note)' (D1 f, the spot-check marks on the N base). | audit S8: no role |
| 2026-12-15 | B15 (every button's state from the rules engine's activation only) and S14 (the drawn buttons match the table for the recorded state); standard §6g | operator: 'the panel and the table row of the block should be connected ... all rows and block panels should work in this same way' and 'I want to make it a policy or standard to be checked when building a block panel so it does not happen again' |
| 2026-12-15 | Decide role: D2's review marks 'Real channel', 'Draw it', 'Fine as interpolated', '2D culvert', 'Nothing here', 'Real barrier', 'Remove deck'. Activation by the table switched on for the network-first DSM workflow (nf_workflow); the old D0-D9 workflow stays off (rows KIT_activation_rows.md 13) | operator: 'after switch them, operate the block panels'; dry run 2026-12-15 19:12: every difference by an agreed row |
| 2026-12-15 | S15 'The picture follows the block' (§3c); every standard section has an id and a check in standard_sections, and the audit fails a section with no check (A-std, rows KIT_standard_audit_rows.md) | operator: 'this tells me why i keep seeing standards being dropped. As the last step in building a block, there should be an auditing feature that audits the built panel against the standard.' |
| 2026-12-15 | rows_code for D1 and D2 (B14); D1 / D2 situation rows (B9, dsm/tools/nd_situations.py) | the D2 audit: B14 '?' (no code files listed), B9 'no situation rows' |
| 2026-12-15 | rows_code N1b (n1b_steps, n1b_drainage, n1b_panel, nd_situations). Kit: the step's sequence strip ('Steps, in this order') now lists the blocks the operator works in without a build (review lists, decisions), not only the builds and the approval. | N1b, the main rain water drainage channels from the city map (operator 2026-12-15); its screen check showed 'Decide the segments / structures' missing from the strip. |
| 2026-12-15 | S5 skips a delivered source (an artifact with no inputs: it is only ever seen by the register, never built). N1b rows_code adds n1b_classes.py (rows 9: class proposals, X1 / X2 checks). |  |
| 2026-12-16 | N1b rows_code adds n1b_channel.py (rows 11 and 12: city-map edit commands, cross-sections and widths, verification, field import, the AI walk). |  |
| 2026-12-16 | Viewers: the QGIS layer order is the build order (relationship table), every panel; view_bridge.stack, viewer_features.py --check (Panel Standard §3a). | operator: newer layers on top of older ones, the city map at the bottom |
| 2026-12-16 | viewers: two layer orders (by build, by feature then who made it), the order a record (view_order.json) switched in QGIS; layers declare feature / agent / covers / overlay / split; drawn-once check (viewer_features LO17) | operator request |
| 2026-12-18 | rows_code for N8 (B14): n_steps.py, n8_handover.py (rows N8_handover_rows.md) | N8 build (operator: Build N8) |
| 2026-12-18 | role run: + 'register' (N8 b Register: the engine that writes the hand-over into the model; S8) | N8 build |
| 2026-12-18 | SP6: rows_code, exceptions and legacy_bare_runs moved to the project's table (cowork_panel_table.json in the project folder); the kit keeps the standard, the rules engine merges the two (rules_engine.table) | kit split |
| 2026-12-22 | rules R-C1 to R-C5 (code sync); R-W5 revised to use it; step element S18 (auto:code_sync); standard section §7 item 12 | "How can we implement a version control variables that sync version of all QGIS in the panel"; "what else works along this line that needs syncing besides QGIS"; "Write rows and build" |
| 2026-12-22 | SP11: 52 study button labels moved from the roles' match lists to the project's table (cowork_panel_table.json role_labels); the edit role's text names no tool | "Move them" (the study's parts out of the standard) |
