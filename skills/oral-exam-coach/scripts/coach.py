#!/usr/bin/env python3
"""oral-exam-coach: course map, spaced practice, grading and flashcards.

The agent reads the course material and plays the examiner; this script keeps
the bookkeeping exact and portable:

  init     DIR --course NAME --scale 30|10 [--lang it]   create DIR/.oral-coach/
  topics   DIR MAP.json                                   save the topic map (keeps progress)
  next     DIR [--n 4] [--today YYYY-MM-DD]               which topics to ask now, and why
  record   DIR --topic ID --correctness N --completeness N --terminology N --connections N
           [--followups N] [--gaps TEXT]                  score one answered topic (0-4 each)
  close    DIR [--strengths TEXT] [--gaps TEXT] [--review TEXT]   grade today's session
  status   DIR                                            progress overview
  cards    DIR CARDS.json --format apkg|html --out FILE   build flashcards

Standard library only. Everything is stored as readable JSON in
DIR/.oral-coach/ (course.json, progress.json).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

CRITERIA = ("correctness", "completeness", "terminology", "connections")
WEIGHTS = {"correctness": 0.4, "completeness": 0.25, "terminology": 0.15, "connections": 0.2}
INTERVALS = [0, 1, 3, 7, 14, 30]          # days before a topic comes back, by box
STATE = ".oral-coach"


# ---------------------------------------------------------------- storage

def paths(d: str | Path) -> tuple[Path, Path, Path]:
    base = Path(d) / STATE
    return base, base / "course.json", base / "progress.json"


def load(d) -> tuple[dict, dict]:
    _, cpath, ppath = paths(d)
    if not cpath.exists():
        sys.exit(f"No course in {d}. Run: coach.py init {d} --course NAME --scale 30")
    course = json.loads(cpath.read_text(encoding="utf-8"))
    progress = json.loads(ppath.read_text(encoding="utf-8")) if ppath.exists() else {"topics": {}, "sessions": []}
    return course, progress


def save(d, course=None, progress=None):
    base, cpath, ppath = paths(d)
    base.mkdir(parents=True, exist_ok=True)
    if course is not None:
        cpath.write_text(json.dumps(course, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if progress is not None:
        ppath.write_text(json.dumps(progress, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def today(arg=None) -> dt.date:
    return dt.date.fromisoformat(arg) if arg else dt.date.today()


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower().encode("ascii", "ignore").decode()).strip("-")
    return s or "topic"


# ---------------------------------------------------------------- grading

def score_of(c: dict) -> float:
    """Weighted score in 0..1 from four 0-4 criteria."""
    return round(sum(WEIGHTS[k] * c[k] / 4 for k in CRITERIA), 3)


def to_grade(score: float, scale: int) -> dict:
    """Map a 0..1 score to an Italian grade. 30: 18 is the pass mark; 10: 6 is."""
    if scale == 30:
        if score < 0.5:
            value = max(0, round(score / 0.5 * 17))
            return {"value": value, "label": f"{value}/30", "passed": False}
        value = 18 + round((score - 0.5) / 0.5 * 12)
        value = min(value, 30)
        lode = score >= 0.97
        return {"value": value, "label": "30 e lode" if lode else f"{value}/30", "passed": True, "lode": lode}
    value = round(score * 20) / 2                     # half points
    value = max(1.0, min(10.0, value))
    shown = int(value) if value == int(value) else value
    return {"value": value, "label": f"{shown}/10", "passed": value >= 6}


# ---------------------------------------------------------------- commands

def cmd_init(a):
    _, cpath, _ = paths(a.dir)
    if cpath.exists():
        course, _ = load(a.dir)
        print(json.dumps({"status": "exists", "course": course["course"], "scale": course["scale"]}, ensure_ascii=False))
        return 0
    course = {"course": a.course, "scale": a.scale, "language": a.lang, "created": today(a.today).isoformat(),
              "topics": []}
    save(a.dir, course, {"topics": {}, "sessions": []})
    print(json.dumps({"status": "created", "path": str(paths(a.dir)[0])}, ensure_ascii=False))
    return 0


def cmd_topics(a):
    course, progress = load(a.dir)
    data = json.loads(Path(a.map).read_text(encoding="utf-8"))
    topics = data["topics"] if isinstance(data, dict) else data
    errors, seen, clean = [], set(), []
    for i, t in enumerate(topics):
        tid = t.get("id") or slug(t.get("title", f"topic-{i}"))
        if tid in seen:
            errors.append(f"duplicate id {tid}")
        seen.add(tid)
        if not t.get("title"):
            errors.append(f"topic {tid}: missing title")
        if not t.get("sources"):
            errors.append(f"topic {tid}: needs at least one source (file and slide/page)")
        clean.append({"id": tid, "title": t.get("title", tid), "points": t.get("points", []),
                      "sources": t.get("sources", []), "weight": t.get("weight", 1)})
    if errors:
        print(json.dumps({"errors": errors}, indent=2, ensure_ascii=False))
        return 1
    removed = [tid for tid in progress["topics"] if tid not in seen]
    course["topics"] = clean
    save(a.dir, course, progress)
    print(json.dumps({"topics": len(clean), "kept_progress": len([t for t in seen if t in progress["topics"]]),
                      "progress_for_removed_topics_kept": removed}, ensure_ascii=False))
    return 0


def topic_state(progress, tid):
    return progress["topics"].get(tid, {"box": 0, "attempts": [], "next_due": None})


def cmd_next(a):
    course, progress = load(a.dir)
    now = today(a.today)
    ranked = []
    for t in course["topics"]:
        st = topic_state(progress, t["id"])
        last = st["attempts"][-1] if st["attempts"] else None
        due = dt.date.fromisoformat(st["next_due"]) if st.get("next_due") else now
        overdue = (now - due).days
        if not last:
            reason, prio = "never practised", 1.8
        elif overdue >= 0:
            reason, prio = (f"due (box {st['box']}, last score {last['score']:.0%})",
                            1 + 2 * (1 - last["score"]) + overdue / 30)
        else:
            reason, prio = f"not due until {due}", 0.5 - st["box"] / 10
        ranked.append({"id": t["id"], "title": t["title"], "priority": round(prio * t.get("weight", 1), 3),
                       "reason": reason, "points": t["points"], "sources": t["sources"],
                       "last_gaps": last.get("gaps") if last else None})
    ranked.sort(key=lambda r: -r["priority"])
    print(json.dumps({"today": now.isoformat(), "ask": ranked[:a.n], "later": [r["id"] for r in ranked[a.n:]]},
                     indent=2, ensure_ascii=False))
    return 0


def cmd_record(a):
    course, progress = load(a.dir)
    ids = {t["id"] for t in course["topics"]}
    if a.topic not in ids:
        sys.exit(f"Unknown topic '{a.topic}'. Known: {', '.join(sorted(ids))}")
    crit = {k: getattr(a, k) for k in CRITERIA}
    for k, v in crit.items():
        if not 0 <= v <= 4:
            sys.exit(f"{k} must be 0-4")
    now = today(a.today)
    st = progress["topics"].setdefault(a.topic, {"box": 0, "attempts": [], "next_due": None})
    s = score_of(crit)
    st["attempts"].append({"date": now.isoformat(), "criteria": crit, "score": s, "followups": a.followups,
                           "gaps": a.gaps or ""})
    if s >= 0.75:
        st["box"] = min(st["box"] + 1, len(INTERVALS) - 1)
    elif s < 0.5:
        st["box"] = 0
    st["next_due"] = (now + dt.timedelta(days=INTERVALS[st["box"]] or 1)).isoformat()
    save(a.dir, progress=progress)
    print(json.dumps({"topic": a.topic, "score": s, "box": st["box"], "next_due": st["next_due"],
                      "grade_if_alone": to_grade(s, course["scale"])["label"]}, ensure_ascii=False))
    return 0


def cmd_close(a):
    course, progress = load(a.dir)
    now = today(a.today).isoformat()
    done = [(tid, st["attempts"][-1]) for tid, st in progress["topics"].items()
            if st["attempts"] and st["attempts"][-1]["date"] == now]
    if not done:
        sys.exit("Nothing recorded today: record at least one topic first.")
    score = round(sum(at["score"] for _, at in done) / len(done), 3)
    grade = to_grade(score, course["scale"])
    by_crit = {k: round(sum(at["criteria"][k] for _, at in done) / len(done), 2) for k in CRITERIA}
    session = {"date": now, "topics": [tid for tid, _ in done], "score": score, "grade": grade,
               "criteria": by_crit, "strengths": a.strengths or "", "gaps": a.gaps or "", "review": a.review or ""}
    progress["sessions"].append(session)
    save(a.dir, progress=progress)
    previous = progress["sessions"][-2] if len(progress["sessions"]) > 1 else None
    out = {**session, "weakest_criterion": min(by_crit, key=by_crit.get),
           "previous": {"date": previous["date"], "grade": previous["grade"]["label"]} if previous else None}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_status(a):
    course, progress = load(a.dir)
    now = today(a.today)
    rows, latest = [], []
    for t in course["topics"]:
        st = topic_state(progress, t["id"])
        last = st["attempts"][-1] if st["attempts"] else None
        if last:
            latest.append(last["score"])
        rows.append({"id": t["id"], "title": t["title"], "attempts": len(st["attempts"]), "box": st["box"],
                     "last_score": last["score"] if last else None,
                     "trend": (round(last["score"] - st["attempts"][-2]["score"], 3)
                               if len(st["attempts"]) > 1 else None),
                     "due": (st.get("next_due") or now.isoformat()) <= now.isoformat()})
    covered = len(latest) / len(rows) if rows else 0
    readiness = round(sum(latest) / len(rows), 3) if rows else 0       # untouched topics count as 0
    print(json.dumps({"course": course["course"], "scale": course["scale"], "topics": rows,
                      "coverage": round(covered, 3), "readiness": readiness,
                      "readiness_grade": to_grade(readiness, course["scale"])["label"] if latest else None,
                      "sessions": [{"date": s["date"], "grade": s["grade"]["label"], "topics": len(s["topics"])}
                                   for s in progress["sessions"]]}, indent=2, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------- flashcards

def load_cards(path) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cards = data["cards"] if isinstance(data, dict) else data
    errors = []
    for i, c in enumerate(cards):
        for k in ("front", "back", "source"):
            if not str(c.get(k, "")).strip():
                errors.append(f"card {i}: missing {k}")
    if errors:
        sys.exit("\n".join(errors))
    return cards


def stable_id(*parts, bits=40) -> int:
    h = int(hashlib.sha256("|".join(parts).encode()).hexdigest(), 16)
    return (1 << 40) + h % (1 << bits)        # positive, fits in 64 bits, far from Anki's default ids


BASE91 = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&()*+,-./:;<=>?@[]^_`{|}~"


def guid_for(*parts) -> str:
    n = int.from_bytes(hashlib.sha256("__".join(parts).encode()).digest()[:8], "big")
    out = ""
    while n:
        n, r = divmod(n, 91)
        out = BASE91[r] + out
    return out


def fmt_field(text: str) -> str:
    return html.escape(str(text), quote=False).replace("\n", "<br>")


# Collection layout for Anki's legacy package format (collection.anki2), as
# used by genanki (MIT licence). Anki imports it on all current versions.
SCHEMA = """
CREATE TABLE col (id integer primary key, crt integer not null, mod integer not null, scm integer not null,
 ver integer not null, dty integer not null, usn integer not null, ls integer not null, conf text not null,
 models text not null, decks text not null, dconf text not null, tags text not null);
CREATE TABLE notes (id integer primary key, guid text not null, mid integer not null, mod integer not null,
 usn integer not null, tags text not null, flds text not null, sfld integer not null, csum integer not null,
 flags integer not null, data text not null);
CREATE TABLE cards (id integer primary key, nid integer not null, did integer not null, ord integer not null,
 mod integer not null, usn integer not null, type integer not null, queue integer not null, due integer not null,
 ivl integer not null, factor integer not null, reps integer not null, lapses integer not null, left integer not null,
 odue integer not null, odid integer not null, flags integer not null, data text not null);
CREATE TABLE revlog (id integer primary key, cid integer not null, usn integer not null, ease integer not null,
 ivl integer not null, lastIvl integer not null, factor integer not null, time integer not null, type integer not null);
CREATE TABLE graves (usn integer not null, oid integer not null, type integer not null);
CREATE INDEX ix_notes_usn on notes (usn);
CREATE INDEX ix_cards_usn on cards (usn);
CREATE INDEX ix_revlog_usn on revlog (usn);
CREATE INDEX ix_cards_nid on cards (nid);
CREATE INDEX ix_cards_sched on cards (did, queue, due);
CREATE INDEX ix_revlog_cid on revlog (cid);
CREATE INDEX ix_notes_csum on notes (csum);
"""
CARD_CSS = """.card{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-size:20px;line-height:1.45;
text-align:left;color:#191919;background:#fff;max-width:640px;margin:0 auto;padding:12px}
.nightMode .card,.night_mode .card{color:#efefef;background:#191919}
.topic{font-size:13px;color:#888;margin-bottom:8px}.source{font-size:13px;color:#888;margin-top:14px}
hr#answer{border:none;border-top:1px solid #ddd;margin:14px 0}"""


def build_apkg(cards: list[dict], deck_name: str, out: Path, now: int | None = None):
    now = int(now or dt.datetime.now().timestamp())
    model_id = stable_id("oral-exam-coach-model-v1")
    model = {
        "css": CARD_CSS, "did": None, "id": str(model_id), "latexPost": "\\end{document}",
        "latexPre": "\\documentclass[12pt]{article}\n\\special{papersize=3in,5in}\n\\usepackage{amssymb,amsmath}\n"
                    "\\pagestyle{empty}\n\\setlength{\\parindent}{0in}\n\\begin{document}\n",
        "latexsvg": False, "mod": now, "name": "Oral Exam Coach", "req": [[0, "all", [0]]], "sortf": 0,
        "tags": [], "type": 0, "usn": -1, "vers": [],
        "flds": [{"name": n, "ord": i, "font": "Arial", "media": [], "rtl": False, "size": 20, "sticky": False}
                 for i, n in enumerate(["Front", "Back", "Topic", "Source"])],
        "tmpls": [{"name": "Card 1", "ord": 0, "did": None, "bafmt": "", "bqfmt": "", "bfont": "", "bsize": 0,
                   "qfmt": '<div class="topic">{{Topic}}</div>{{Front}}',
                   "afmt": '{{FrontSide}}<hr id="answer">{{Back}}<div class="source">{{Source}}</div>'}],
    }
    decks = {"1": {"collapsed": False, "conf": 1, "desc": "", "dyn": 0, "extendNew": 10, "extendRev": 50, "id": 1,
                   "lrnToday": [0, 0], "mod": now, "name": "Default", "newToday": [0, 0], "revToday": [0, 0],
                   "timeToday": [0, 0], "usn": 0}}
    deck_ids = {}
    for c in cards:
        name = f"{deck_name}::{c['topic']}" if c.get("topic") else deck_name
        for full in ([deck_name, name] if name != deck_name else [deck_name]):
            if full not in deck_ids:
                did = stable_id("deck", full)
                deck_ids[full] = did
                decks[str(did)] = {"collapsed": False, "conf": 1, "desc": "", "dyn": 0, "extendNew": 0,
                                   "extendRev": 50, "id": did, "lrnToday": [0, 0], "mod": now, "name": full,
                                   "newToday": [0, 0], "revToday": [0, 0], "timeToday": [0, 0], "usn": -1}
    conf = {"activeDecks": [1], "addToCur": True, "collapseTime": 1200, "curDeck": 1, "curModel": str(model_id),
            "dueCounts": True, "estTimes": True, "newBury": True, "newSpread": 0, "nextPos": 1,
            "sortBackwards": False, "sortType": "noteFld", "timeLim": 0}
    dconf = {"1": {"autoplay": True, "id": 1, "lapse": {"delays": [10], "leechAction": 0, "leechFails": 8,
                                                        "minInt": 1, "mult": 0},
                   "maxTaken": 60, "mod": 0, "name": "Default",
                   "new": {"bury": True, "delays": [1, 10], "initialFactor": 2500, "ints": [1, 4, 7], "order": 1,
                           "perDay": 20, "separate": True},
                   "replayq": True, "rev": {"bury": True, "ease4": 1.3, "fuzz": 0.05, "ivlFct": 1,
                                            "maxIvl": 36500, "minSpace": 1, "perDay": 100},
                   "timer": 0, "usn": 0}}
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "collection.anki2"
        con = sqlite3.connect(db)
        con.executescript(SCHEMA)
        con.execute("INSERT INTO col VALUES (null,?,?,?,11,0,0,0,?,?,?,?,?)",
                    (now - now % 86400, now * 1000, now * 1000, json.dumps(conf), json.dumps({str(model_id): model}),
                     json.dumps(decks), json.dumps(dconf), "{}"))
        next_id = now * 1000
        for i, c in enumerate(cards):
            deck = f"{deck_name}::{c['topic']}" if c.get("topic") else deck_name
            fields = [fmt_field(c["front"]), fmt_field(c["back"]), fmt_field(c.get("topic", "")),
                      fmt_field(c["source"])]
            tags = " " + " ".join(slug(t) for t in [c.get("topic", "")] + c.get("tags", []) if t) + " "
            next_id += 1
            nid = next_id
            con.execute("INSERT INTO notes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (nid, guid_for(deck_name, c["front"]), model_id, now, -1, tags, "\x1f".join(fields),
                         fields[0], int(hashlib.sha1(fields[0].encode()).hexdigest()[:8], 16), 0, ""))
            next_id += 1
            con.execute("INSERT INTO cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (next_id, nid, deck_ids[deck], 0, now, -1, 0, 0, i + 1, 0, 0, 0, 0, 0, 0, 0, 0, ""))
        con.commit()
        con.close()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(db, "collection.anki2")
            z.writestr("media", "{}")


HTML = r"""<!DOCTYPE html>
<html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>__TITLE__</title>
<style>
:root{color-scheme:light;--bg:#f6f6f4;--card:#fff;--border:#e3e3e0;--text:#191919;--muted:#666;--accent:#257de0;--good:#0a7d1c;--bad:#c62f30;--chip:#f0f0ee}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#111;--card:#191919;--border:#2e2e2e;--text:#efefef;--muted:#9c9c9c;--accent:#6aabf1;--good:#3ccf52;--bad:#eb6263;--chip:#242424}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:760px;margin:0 auto;padding:22px 16px 40px}h1{font-size:22px;margin:0 0 4px}.muted{color:var(--muted)}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:14px 0}
select,button{font:inherit;color:var(--text);background:var(--card);border:1px solid var(--border);border-radius:8px;padding:7px 12px;cursor:pointer}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.progress{height:6px;background:var(--chip);border-radius:3px;overflow:hidden;margin:6px 0 16px}.progress i{display:block;height:6px;background:var(--good);width:0}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;min-height:280px;padding:26px 24px;cursor:pointer;display:flex;flex-direction:column;outline:none}
.card:focus-visible{box-shadow:0 0 0 3px var(--accent)}
.topic{font-size:13px;color:var(--muted);margin-bottom:10px}.q{font-size:21px;font-weight:600}.a{margin-top:18px;padding-top:16px;border-top:1px solid var(--border);font-size:18px}
.src{margin-top:auto;padding-top:16px;font-size:13px;color:var(--muted)}.hint{font-size:13px;color:var(--muted);margin-top:auto;padding-top:16px}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}.actions button{padding:12px}
.know{border-color:var(--good)!important;color:var(--good)}.again{border-color:var(--bad)!important;color:var(--bad)}
.done{text-align:center;padding:40px 10px}kbd{background:var(--chip);border-radius:4px;padding:1px 5px;font-size:12px}
</style></head><body><div class="wrap">
<h1>__TITLE__</h1><div class="muted" id="sub"></div>
<div class="bar"><select id="topic" aria-label="topic"></select><button id="only"></button><button id="shuffle"></button><button id="reset"></button></div>
<div class="progress" aria-hidden="true"><i id="pbar"></i></div>
<div id="stage"></div>
<p class="muted" style="font-size:13px;margin-top:18px" id="keys"></p>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
(function(){"use strict";
const D=JSON.parse(document.getElementById("data").textContent);const L=D.lang==="it"?"it":"en";
const T={it:{all:"Tutti gli argomenti",only:"Solo da ripassare",allCards:"Tutte le carte",shuffle:"Mescola",reset:"Azzera",
 know:"Lo so",again:"Da ripassare",flip:"Tocca o premi spazio per vedere la risposta",source:"Fonte",of:"di",known:"sapute",
 done:"Finito! Hai ripassato tutte le carte di questa selezione.",restart:"Ricomincia",keys:"Tastiera: <kbd>spazio</kbd> gira · <kbd>1</kbd> da ripassare · <kbd>2</kbd> lo so"},
 en:{all:"All topics",only:"Only to review",allCards:"All cards",shuffle:"Shuffle",reset:"Reset",know:"I know it",again:"Review again",
 flip:"Tap or press space to see the answer",source:"Source",of:"of",known:"known",done:"Done! You went through every card in this selection.",
 restart:"Start again",keys:"Keys: <kbd>space</kbd> flip · <kbd>1</kbd> review again · <kbd>2</kbd> I know it"}}[L];
const KEY="oral-exam-coach:"+D.deck;let state={};try{state=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){state={}}
const persist=()=>{try{localStorage.setItem(KEY,JSON.stringify(state))}catch(e){}};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])).replace(/\n/g,"<br>");
const cards=D.cards.map((c,i)=>({...c,key:c.front}));const topics=[...new Set(cards.map(c=>c.topic).filter(Boolean))];
const sel=document.getElementById("topic");sel.innerHTML=`<option value="">${T.all}</option>`+topics.map(t=>`<option>${esc(t)}</option>`).join("");
let onlyReview=false,order=[],pos=0,flipped=false;
document.getElementById("shuffle").textContent=T.shuffle;document.getElementById("reset").textContent=T.reset;document.getElementById("keys").innerHTML=T.keys;
function pool(){return cards.filter(c=>(!sel.value||c.topic===sel.value)&&(!onlyReview||state[c.key]!=="k"))}
function build(shuffle){order=pool();if(shuffle)for(let i=order.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[order[i],order[j]]=[order[j],order[i]]}pos=0;flipped=false;draw()}
function stats(){const p=cards.filter(c=>!sel.value||c.topic===sel.value);const k=p.filter(c=>state[c.key]==="k").length;
 document.getElementById("sub").textContent=`${k} ${T.of} ${p.length} ${T.known}`;document.getElementById("pbar").style.width=(p.length?k/p.length*100:0)+"%";
 document.getElementById("only").textContent=onlyReview?T.allCards:T.only}
function draw(){stats();const st=document.getElementById("stage");
 if(pos>=order.length){st.innerHTML=`<div class="card done"><p>${T.done}</p><p><button class="primary" id="again">${T.restart}</button></p></div>`;
  document.getElementById("again").onclick=()=>build(false);return}
 const c=order[pos];st.innerHTML=`<div class="card" tabindex="0" id="c" role="button" aria-label="${T.flip}"><div class="topic">${esc(c.topic||"")} · ${pos+1}/${order.length}</div>
 <div class="q">${esc(c.front)}</div>${flipped?`<div class="a">${esc(c.back)}</div><div class="src">${T.source}: ${esc(c.source)}</div>`:`<div class="hint">${T.flip}</div>`}</div>
 ${flipped?`<div class="actions"><button class="again" id="bA">${T.again}</button><button class="know" id="bK">${T.know}</button></div>`:""}`;
 const el=document.getElementById("c");el.onclick=()=>{flipped=!flipped;draw()};
 if(flipped){document.getElementById("bA").onclick=()=>mark("r");document.getElementById("bK").onclick=()=>mark("k")}}
function mark(v){state[order[pos].key]=v;persist();pos++;flipped=false;draw()}
document.addEventListener("keydown",e=>{if(e.target.tagName==="SELECT")return;if(e.key===" "){e.preventDefault();flipped=!flipped;draw()}
 else if(flipped&&e.key==="1")mark("r");else if(flipped&&e.key==="2")mark("k")});
sel.onchange=()=>build(false);document.getElementById("only").onclick=()=>{onlyReview=!onlyReview;build(false)};
document.getElementById("shuffle").onclick=()=>build(true);document.getElementById("reset").onclick=()=>{state={};persist();build(false)};
build(false)})();
</script></body></html>"""


def build_html(cards: list[dict], deck_name: str, lang: str, out: Path):
    data = json.dumps({"deck": deck_name, "lang": lang, "cards": [
        {k: c.get(k, "") for k in ("front", "back", "topic", "source")} for c in cards]},
        ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out.write_text(HTML.replace("__LANG__", lang).replace("__TITLE__", html.escape(deck_name))
                   .replace("__DATA__", data), encoding="utf-8")


def cmd_cards(a):
    course = json.loads(paths(a.dir)[1].read_text(encoding="utf-8")) if paths(a.dir)[1].exists() else {}
    cards = load_cards(a.cards)
    deck = a.deck or course.get("course") or "Flashcards"
    lang = a.lang or course.get("language", "it")
    out = Path(a.out)
    if a.format == "apkg":
        build_apkg(cards, deck, out)
    else:
        build_html(cards, deck, lang, out)
    by_topic = {}
    for c in cards:
        by_topic[c.get("topic", "")] = by_topic.get(c.get("topic", ""), 0) + 1
    print(json.dumps({"out": str(out), "format": a.format, "cards": len(cards), "by_topic": by_topic},
                     ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("dir"); p.add_argument("--course", required=True)  # noqa: E702
    p.add_argument("--scale", type=int, choices=[30, 10], required=True); p.add_argument("--lang", default="it")  # noqa: E702
    p.add_argument("--today")
    p = sub.add_parser("topics"); p.add_argument("dir"); p.add_argument("map")  # noqa: E702
    p = sub.add_parser("next"); p.add_argument("dir"); p.add_argument("--n", type=int, default=4); p.add_argument("--today")  # noqa: E702
    p = sub.add_parser("record"); p.add_argument("dir"); p.add_argument("--topic", required=True)  # noqa: E702
    for k in CRITERIA:
        p.add_argument(f"--{k}", type=int, required=True)
    p.add_argument("--followups", type=int, default=0); p.add_argument("--gaps"); p.add_argument("--today")  # noqa: E702
    p = sub.add_parser("close"); p.add_argument("dir")  # noqa: E702
    for k in ("strengths", "gaps", "review", "today"):
        p.add_argument(f"--{k}")
    p = sub.add_parser("status"); p.add_argument("dir"); p.add_argument("--today")  # noqa: E702
    p = sub.add_parser("cards"); p.add_argument("dir"); p.add_argument("cards")  # noqa: E702
    p.add_argument("--format", choices=["apkg", "html"], required=True); p.add_argument("--out", required=True)  # noqa: E702
    p.add_argument("--deck"); p.add_argument("--lang")  # noqa: E702
    a = ap.parse_args(argv)
    return {"init": cmd_init, "topics": cmd_topics, "next": cmd_next, "record": cmd_record, "close": cmd_close,
            "status": cmd_status, "cards": cmd_cards}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
