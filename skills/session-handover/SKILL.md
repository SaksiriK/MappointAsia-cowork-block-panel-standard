---
name: session-handover
description: Write a complete session handover document at a natural break in a long working session, so a fresh session (or another agent) can continue without rediscovering anything. Use when the operator asks for a handover or a new session, when a session has run very long or been compacted, or before a big change of phase.
---

## In plain words

**What it does.** Writes one document that tells the next session everything it needs: where the work stands, what
was decided today and why, what is waiting for you, what to do next and in which order, where every file and tool
is, and what is not yet committed. The next session reads it first and carries on.

**When it is used.** When you ask for it, when a session has been very long (the AI's memory of early details gets
summarised and mistakes creep in), or before a new phase (e.g. a new repository).

**What you get.** `docs\SESSION_HANDOVER_<date>.md` in the project, a pointer to it in the project's `CLAUDE.md`,
and the steps to start the new session.

**What it never does.** Close running jobs started from this session (wait for them to finish first — closing the
session can stop them); commit anything without your say.

---

## Steps for the AI agent

1. **Wait for running jobs** started from this session (model runs, rebuilds, servers); finish their readback.
2. **Run the dependency audit** for each workflow and read the register's status (`controller.py status`).
2b. **Collect the facts from files, not memory:** status of every step (approvals, chain, status register / owed
   actions), the latest checks and tables, today's entries in `HANDOVER.md` / findings files, open requests,
   uncommitted changes (`git status`).
3. **Write the handover** with these sections:
   1. *Where things stand* — per Block: approved / provisional / needs redo, with the register's reason
      (`controller.py status`); owed actions; running or failed jobs; open AI requests (and when they were sent).
   1b. *The latest dependency audit* — the date, FAIL / WARN counts, what is new.
   1c. *Tables and standard* — what changed in the catalog, the interface rules table and the standard, and which
       rows are still drafts waiting for the operator.
   2. *Decisions made* (with dates and the operator's words where they matter) and *rules adopted*.
   3. *Waiting for the operator* — each decision or action, where to do it.
   4. *Next work, in order* — concrete tasks with the files involved and what "done" looks like.
   5. *Where everything is* — method documents, plans, check scripts, configs, data locations, viewers, model.
   6. *Lessons / do-not-repeat* — mistakes made and the rule that prevents them.
   7. *Not committed* — the list, and what must never be committed (data, secrets, operator layers).
   8. *How to start* — open the project folder, read this file first, re-arm background watchers if any. A watcher
      that keeps the panels "connected" must also report new requests; a heartbeat alone left a request waiting
      overnight (2026-12-10).
4. **Point to it** from the project's `CLAUDE.md` (one line) and add a dated line to `HANDOVER.md`.
5. **Update the reusable libraries** if a method or skill improved: `E:\HECRAS projects\thung_song\methodology\methods\`, `E:\AI skills\`, the
   Cowork Standard; copy the updated skills into the project's `.claude\skills\`.
6. **Tell the operator** in plain words: the file, the three most important open items, how to start the new session.

## Where the reference is
Thung Song, 2026-12-06: `E:\HECRAS projects\thung_song\docs\SESSION_HANDOVER_2026-12-06.md` (written at the end of
that session).
