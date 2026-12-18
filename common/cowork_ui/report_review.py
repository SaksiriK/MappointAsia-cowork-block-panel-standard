"""The AI agent's review of a results report (Cowork Panel Table T8; rewritten 2026-12-10).

The engine's report is the results only, opened in the browser. The AI agent's review is a page of its own:
  - the operator opens the report; with no current review the panel asks once per report whether the AI agent should
    review it (`asked`, `ask_needed`);
  - the AI agent reads the report (numbers and figures) and writes the review: a summary, a verdict and the possible
    problems ('check' = look before the next step, 'note'), each with why it matters and what to do, English and Thai;
  - `write` saves review.json and the pages review.html / review_th.html (signed by the project technical consultant,
    with a link to the report it read); an earlier review moves to review_history\\<date time>\\ and
    review_history\\index.html lists every review: they stay with the run, to revisit when a question comes up;
  - the panel shows one line (`line_text`, `line`): none / current / out of date, the count of points, Open the review,
    Earlier reviews. The review records the report's stamp it read; a new report makes it 'out of date'.

review.json:
    {"by": "the AI agent", "date": "...", "read": "<the report's stamp>", "report": {"en": path, "th": path},
     "summary": {"en", "th"}, "verdict": {"en", "th"},
     "issues": [{"level": "check" | "note", "item": "FS_16", "what": {"en", "th"}, "why": {"en", "th"},
                 "action": {"en", "th"}}]}

In the pages the AI agent is "the project technical consultant" (operator, 2026-12-08); in the panel, "the AI agent".
"""
import html
import json
import os
import shutil
import time

LEVELS = ("check", "note")
SIGN = {"en": "the project technical consultant", "th": "ที่ปรึกษาด้านเทคนิคของโครงการ"}
TXT = {
    "en": dict(title="Review of the report", by="Read and written by {sign} on {date}, from the report of {read}. "
               "This is advice: the operator decides.", stale="Out of date: the report changed after this review (it "
               "read the report of {read}; the report now is of {stamp}).", problems="Possible problems",
               check="check", note="note", why="Why it matters", action="What to do", verdict="Verdict",
               none_found="No problem found.", report="The report it read", other="ภาษาไทย",
               history="Earlier reviews", hist_title="Reviews of the report, newest first", current="the current one"),
    "th": dict(title="การทบทวนรายงาน", by="อ่านและเขียนโดย{sign} เมื่อ {date} จากรายงานวันที่ {read} "
               "เป็นคำแนะนำ ผู้ปฏิบัติงานเป็นผู้ตัดสินใจ", stale="ล้าสมัย: รายงานเปลี่ยนหลังการทบทวนนี้ (อ่านรายงานวันที่ "
               "{read} รายงานปัจจุบันวันที่ {stamp})", problems="ปัญหาที่อาจมี", check="ควรตรวจ", note="ข้อสังเกต",
               why="เหตุใดจึงสำคัญ", action="สิ่งที่ควรทำ", verdict="ความเห็น", none_found="ไม่พบปัญหา",
               report="รายงานที่อ่าน", other="English", history="การทบทวนก่อนหน้า",
               hist_title="การทบทวนรายงาน ล่าสุดก่อน", current="ฉบับปัจจุบัน"),
}
CSS = ("body{font-family:'Segoe UI','Leelawadee UI',Tahoma,'Noto Sans Thai',Arial,sans-serif;max-width:900px;"
       "margin:24px auto;padding:0 16px;color:#222;line-height:1.5}h1{border-bottom:2px solid #6a3d9a;padding-bottom:6px;"
       "color:#4a148c}h2{color:#6a3d9a;margin-top:26px}.by{color:#555;font-style:italic}.stale{background:#fdebd3;"
       "border:1px solid #b35806;padding:6px 10px;color:#7a3c00;font-weight:bold}.verdict{background:#f6f0fb;"
       "border-left:4px solid #6a3d9a;padding:6px 10px;font-weight:bold}.check{color:#b2182b}.issue{margin:10px 0}"
       ".lvl{font-weight:bold}a{color:#1f5fbf}")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def state(review, stamp):
    """'none' / 'current' / 'stale'."""
    if not review:
        return "none"
    return "current" if str(review.get("read")) == str(stamp) else "stale"


def pages(review_json):
    """The review's pages: {'en': review.html, 'th': review_th.html} beside review.json."""
    d = os.path.dirname(review_json)
    return {"en": os.path.join(d, "review.html"), "th": os.path.join(d, "review_th.html")}


def history_dir(review_json):
    return os.path.join(os.path.dirname(review_json), "review_history")


def history(review_json):
    """The earlier reviews, newest first: [(folder, review dict)]."""
    h = history_dir(review_json)
    out = []
    for n in sorted(os.listdir(h), reverse=True) if os.path.isdir(h) else []:
        rv = load(os.path.join(h, n, "review.json"))
        if rv:
            out.append((os.path.join(h, n), rv))
    return out


def validate(d):
    """The problems with a review the AI agent wrote, or [] (both languages, known levels)."""
    bad = []
    for k in ("summary", "verdict"):
        if not all((d.get(k) or {}).get(l) for l in ("en", "th")):
            bad.append(f"{k}: needs en and th")
    for i, x in enumerate(d.get("issues") or []):
        if x.get("level") not in LEVELS:
            bad.append(f"issue {i + 1}: level must be one of {LEVELS}")
        for k in ("what", "why", "action"):
            if not all((x.get(k) or {}).get(l) for l in ("en", "th")):
                bad.append(f"issue {i + 1}: {k} needs en and th")
    return bad


def _rel(target, start_dir):
    try:
        return os.path.relpath(target, start_dir).replace("\\", "/")
    except ValueError:
        return "file:///" + target.replace("\\", "/")


def page_html(review, lang, stamp=None, here=None, title_of=""):
    """One review page (self-contained). here = the folder the page is written in (for its links)."""
    t, E = TXT[lang], html.escape
    other = "th" if lang == "en" else "en"
    here = here or "."
    L = [f"<!doctype html><html lang='{lang}'><head><meta charset='utf-8'><title>{E(t['title'])}"
         f"{(' - ' + E(title_of)) if title_of else ''}</title><style>{CSS}</style></head><body>",
         f"<h1>{E(t['title'])}{(': ' + E(title_of)) if title_of else ''}</h1>",
         f"<p class='by'>{E(t['by'].format(sign=SIGN[lang], date=review.get('date'), read=review.get('read')))}</p>"]
    if stamp is not None and state(review, stamp) == "stale":
        L.append(f"<p class='stale'>{E(t['stale'].format(read=review.get('read'), stamp=stamp))}</p>")
    rep = (review.get("report") or {}).get(lang)
    links = []
    if rep:
        links.append(f"<a href='{E(_rel(rep, here))}'>{E(t['report'])}</a>")
    links.append(f"<a href='{'review.html' if other == 'en' else 'review_th.html'}'>{E(t['other'])}</a>")
    L.append("<p>" + " · ".join(links) + "</p>")
    L += [f"<p>{E(review['summary'][lang])}</p>",
          f"<p class='verdict'>{E(t['verdict'])}: {E(review['verdict'][lang])}</p>", f"<h2>{E(t['problems'])}</h2>"]
    issues = sorted(review.get("issues") or [], key=lambda x: LEVELS.index(x["level"]))
    if not issues:
        L.append(f"<p>{E(t['none_found'])}</p>")
    for x in issues:
        c = "check" if x["level"] == "check" else ""
        item = f" <b>{E(x['item'])}</b>" if x.get("item") else ""
        L.append(f"<div class='issue'><span class='lvl {c}'>[{E(t[x['level']])}]</span>{item}: {E(x['what'][lang])}"
                 f"<ul><li>{E(t['why'])}: {E(x['why'][lang])}</li><li>{E(t['action'])}: {E(x['action'][lang])}"
                 f"</li></ul></div>")
    return "\n".join(L + ["</body></html>"])


def _write_index(review_json, title_of=""):
    """review_history\\index.html: every review, newest first (the current one, then the earlier ones)."""
    h = history_dir(review_json)
    os.makedirs(h, exist_ok=True)
    cur = load(review_json)
    t, E = TXT["en"], html.escape
    rows = []
    if cur:
        rows.append(f"<li><b>{E(cur.get('date', ''))}</b> ({E(t['current'])}): <a href='../review.html'>English</a> · "
                    f"<a href='../review_th.html'>ภาษาไทย</a> - read the report of {E(str(cur.get('read')))}; "
                    f"{sum(1 for x in cur.get('issues') or [] if x['level'] == 'check')} to check</li>")
    for folder, rv in history(review_json):
        n = os.path.basename(folder)
        rows.append(f"<li><b>{E(rv.get('date', ''))}</b>: <a href='{E(n)}/review.html'>English</a> · "
                    f"<a href='{E(n)}/review_th.html'>ภาษาไทย</a> - read the report of {E(str(rv.get('read')))}; "
                    f"{sum(1 for x in rv.get('issues') or [] if x['level'] == 'check')} to check</li>")
    with open(os.path.join(h, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"<!doctype html><html><head><meta charset='utf-8'><title>{E(t['hist_title'])}</title><style>{CSS}"
                f"</style></head><body><h1>{E(t['hist_title'])}{(': ' + E(title_of)) if title_of else ''}</h1>"
                f"<p class='by'>{E(TXT['th']['hist_title'])}</p><ul>{''.join(rows)}</ul></body></html>")


def write(review_json, d, stamp, reports=None, by="the AI agent", title_of=""):
    """Save the review, stamped with the report it read, and its pages; an earlier review moves to the history first
    (never deleted). reports = {'en': path, 'th': path} of the report it read. Returns the saved review.
    Raises ValueError with what is missing."""
    bad = validate(d)
    if bad:
        raise ValueError("; ".join(bad))
    old = load(review_json)
    if old:                                       # V6: the earlier review (json + pages) to the history
        dst = os.path.join(history_dir(review_json),
                           (old.get("date") or time.strftime("%Y-%m-%d %H:%M")).replace(":", "").replace(" ", "_"))
        k = 1
        base = dst
        while os.path.exists(dst):
            k += 1
            dst = f"{base}_{k}"
        os.makedirs(dst)
        shutil.copy2(review_json, os.path.join(dst, "review.json"))
        for lang, p in pages(review_json).items():
            if os.path.exists(p):
                rv_old = dict(old)
                with open(os.path.join(dst, os.path.basename(p)), "w", encoding="utf-8") as f:
                    f.write(page_html(rv_old, lang, here=dst, title_of=title_of))
    d = dict(d, by=by, date=time.strftime("%Y-%m-%d %H:%M"), read=str(stamp), report=reports or d.get("report"))
    os.makedirs(os.path.dirname(review_json), exist_ok=True)
    for lang, p in pages(review_json).items():
        with open(p, "w", encoding="utf-8") as f:
            f.write(page_html(d, lang, here=os.path.dirname(p), title_of=title_of))
    _write_index(review_json, title_of)
    with open(review_json, "w", encoding="utf-8") as f:         # last: the register sees it made after the pages
        json.dump(d, f, indent=1, ensure_ascii=False)
    return d


# ---- V2: ask once per report
def _asked_path(review_json):
    return os.path.join(os.path.dirname(review_json), "review_asked.json")


def ask_needed(review_json, stamp):
    """True when the report of `stamp` has no current review and the operator was not asked about it yet."""
    if state(load(review_json), stamp) == "current" or not stamp:
        return False
    return str(stamp) not in ((load(_asked_path(review_json)) or {}).get("asked") or [])


def asked(review_json, stamp, answer):
    """Remember the operator's answer for the report of `stamp` ('yes' / 'not now')."""
    p = _asked_path(review_json)
    d = load(p) or {}
    d.setdefault("asked", [])
    if str(stamp) not in d["asked"]:
        d["asked"].append(str(stamp))
    d.setdefault("answers", {})[str(stamp)] = {"answer": answer, "date": time.strftime("%Y-%m-%d %H:%M")}
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)


# ---- V4, V5, V7: the step's line
LINE_COL = {"none": "#7f7f7f", "stale": "#b35806", "current": "#6a3d9a"}   # the review's line (rows F4 13 Q7)


def line_text(review, stamp, n_history=0):
    """(colour, text) of the step's one line."""
    st = state(review, stamp)
    h = f"; {n_history} earlier" if n_history else ""
    if st == "none":
        return LINE_COL["none"], "The AI agent's review: none yet (open the report: you are asked; or 'Ask the AI agent to review')" + h
    nc = sum(1 for x in review.get("issues") or [] if x["level"] == "check")
    nn = sum(1 for x in review.get("issues") or [] if x["level"] == "note")
    if st == "stale":
        return LINE_COL["stale"], (f"The AI agent's review: out of date (it read the report of {review.get('read')}); "
                           f"{nc} to check, {nn} notes - still open to revisit" + h)
    return LINE_COL["current"], f"The AI agent's review of {review.get('date')}: current, {nc} to check, {nn} notes" + h


# ---- the results sequence (rows F4 section 12, 2026-12-10 PM; Cowork Panel Standard §6c): ① Open the report ->
# ② the review -> ③ Accept -> ④ Approve. The panel's presses are recorded per report stamp next to review_asked.json
def record(review_json, key, ident, lang=""):
    """key 'opened' (ident = report stamp), 'review_opened' (ident = the review's date) or 'accepted' (report stamp)."""
    if not ident:
        return
    p = _asked_path(review_json)
    d = load(p) or {}
    d.setdefault(key, {})[str(ident)] = (time.strftime("%Y-%m-%d %H:%M") + (" " + lang if lang else "")).strip()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)


def _rec(review_json, key, ident):
    return bool(ident) and str(ident) in ((load(_asked_path(review_json)) or {}).get(key) or {})


SEQ = ("Open the report", "The review", "Accept", "Approve")
SEQ_TH = ("เปิดรายงาน", "การทบทวน", "ยอมรับ", "อนุมัติ")


def sequence(review_json, stamp, st, live=False, approved=False, th=False):
    """Where the step is in the results sequence. st = the block's state ('done', 'review', 'redo', 'todo',
    'waiting', 'running', 'ai_wait', ...); live = an AI request on the block; approved = the step's Approve is done.
    Returns {cur: -1 (builds first) | 0..3 | 4 (all done), skipped: bool, wanted: the button to frame or None,
    text: the Next line, accepted: bool}."""
    rv = load(review_json)
    rs = state(rv, stamp)
    opened = _rec(review_json, "opened", stamp)
    accepted = _rec(review_json, "accepted", stamp)
    seen = rs == "current" and _rec(review_json, "review_opened", (rv or {}).get("date"))
    ans = (((load(_asked_path(review_json)) or {}).get("answers") or {}).get(str(stamp)) or {}).get("answer")
    skipped = rs != "current" and ans == "not now"
    rep = "เปิดรายงาน (ภาษาไทย)" if th else "Open the report (English)"
    out = dict(skipped=skipped, accepted=accepted, review=rs, opened=opened)
    if st in ("todo", "redo", "locked", None) or not stamp:
        return dict(out, cur=-1, wanted=None, text="first the builds above: the report is made from them")
    if accepted and approved:
        return dict(out, cur=4, wanted=None, text="the results are read, reviewed, accepted and approved")
    if accepted:
        return dict(out, cur=3, wanted="Approve", text="Approve the step: the results are read and accepted")
    if not opened:
        return dict(out, cur=0, wanted=rep, text=("Open the run report and read it (it opens in the browser)"
                                                  + ("; it changed since you last opened it" if
                                                     (load(_asked_path(review_json)) or {}).get("opened") else "")))
    if rs != "current" and (live or st in ("running", "ai_wait")):
        return dict(out, cur=1, wanted=None, text="The AI agent is writing its review of the report: wait")
    if rs == "current" and not seen:
        return dict(out, cur=1, wanted="เปิดการทบทวน (ภาษาไทย)" if th else "Open the review (English)",
                    text="Read the AI agent's review of the report (its own page)")
    if rs != "current" and not skipped:
        return dict(out, cur=1, wanted="Ask the AI agent to review",
                    text="Ask the AI agent to review the report, or 'Skip the review'")
    return dict(out, cur=2, wanted="Accept", text="Accept the step's results" + (
        " (the review was skipped: 'Ask the AI agent to review' still works)" if skipped else ""))


def line(parent, review_json, stamp, reports, opener, ask, extra=(), on_change=None):
    """The step's results row (rows section 12, A1-A2): Open the report (English / Thai) - recorded, and asking once
    per report for a review (V2) - and `extra` buttons [(label, kind, command)] such as Show in QGIS; under it the
    review's line with Open the review (English / Thai, recorded), Ask the AI agent to review / Skip the review while
    there is no current review, Earlier reviews (N). opener(path) opens a file in the browser; ask(lang) sends the
    request to the AI agent; on_change() refreshes the panel after a recorded press. Returns the frame."""
    import tkinter as tk
    from tkinter import messagebox
    from cowork_ui import panel_common as pc
    # 2026-12-10 (operator: F4 'nothing active to accept'): the stamp may be a function, read when a button is
    # PRESSED. A value fixed at draw time let an 'open' be recorded against the report before a rebuild (the panel had
    # not redrawn), so the new report counted as never opened and Accept never came.
    stamp_arg = stamp

    def cur():
        return stamp_arg() if callable(stamp_arg) else stamp_arg
    stamp = cur()
    rv = load(review_json)
    hist = history(review_json)
    fr = tk.Frame(parent)
    fr.pack(fill="x", anchor="w", pady=(4, 2))
    r1 = tk.Frame(fr)
    r1.pack(fill="x", anchor="w")

    def changed():
        if on_change:
            try:
                on_change()
            except Exception:  # noqa: BLE001 - never stops the panel
                pass

    def open_report(lang):
        p = (reports or {}).get(lang)
        if not p or not os.path.exists(p):
            messagebox.showinfo("The report", f"Not there yet: {p}", parent=fr)
            return
        opener(p)
        stamp = cur()
        record(review_json, "opened", stamp, lang)
        if ask_needed(review_json, stamp):
            yes = messagebox.askyesno(
                "Review this report?", "Ask the AI agent to review this report?\n\nIt reads the numbers and the "
                "figures and writes a summary and the possible problems, on a page of its own (a few minutes). The "
                "review stays with the run, to revisit later.\n\nNo = skip the review for now (you are not asked "
                "again for this report; 'Ask the AI agent to review' on the step still works).", parent=fr)
            asked(review_json, stamp, "yes" if yes else "not now")
            if yes:
                ask(lang)
        changed()

    def open_review(lang):
        opener(pages(review_json)[lang])
        record(review_json, "review_opened", (load(review_json) or {}).get("date"), lang)
        changed()

    def ask_now():
        asked(review_json, cur(), "yes")
        ask("en")
        changed()

    def skip():
        asked(review_json, cur(), "not now")
        changed()
    pc.kbutton(r1, "Open the report (English)", "look", lambda: open_report("en")).pack(side="left", padx=(0, 4))
    pc.kbutton(r1, "เปิดรายงาน (ภาษาไทย)", "look", lambda: open_report("th")).pack(side="left", padx=(0, 4))
    for lab, kind, cmd in extra or ():
        pc.kbutton(r1, lab, kind, cmd).pack(side="left", padx=(0, 4))
    col, txt = line_text(rv, stamp, len(hist))
    tk.Label(fr, text=txt, fg=col, font=("Segoe UI", 9, "bold"), anchor="w", justify="left",
             wraplength=640).pack(fill="x", anchor="w", pady=(3, 1))
    r2 = tk.Frame(fr)
    r2.pack(fill="x", anchor="w")
    if rv:
        pc.kbutton(r2, "Open the review (English)", "look", lambda: open_review("en")).pack(side="left", padx=(0, 4))
        pc.kbutton(r2, "เปิดการทบทวน (ภาษาไทย)", "look", lambda: open_review("th")).pack(side="left", padx=(0, 4))
    if state(rv, stamp) != "current" and stamp:
        pc.kbutton(r2, "Ask the AI agent to review", "ai", ask_now).pack(side="left", padx=(0, 4))
        ans = (((load(_asked_path(review_json)) or {}).get("answers") or {}).get(str(stamp)) or {}).get("answer")
        if ans != "not now":
            pc.kbutton(r2, "Skip the review", "move", skip).pack(side="left", padx=(0, 4))
    if hist:
        idx = os.path.join(history_dir(review_json), "index.html")
        pc.kbutton(r2, f"Earlier reviews ({len(hist)})", "look", lambda: opener(idx)).pack(side="left", padx=(0, 4))
    return fr
