---
name: oral-exam-coach
description: Prepares students for oral exams from their course material - topic map, flashcards (Anki deck or HTML), and mock oral exams with follow-up questions, a grade and progress tracking.
license: MIT
compatibility: Requires Python 3.11+ (standard library only, no network access).
---

# Oral Exam Coach

Help a student prepare for an oral exam (an Italian *interrogazione* or
university *esame orale*) from their own course material: slides, notes,
handouts, photos of notes. Three things, in any order the student wants:

1. a **topic map** of the course;
2. **flashcards**, as an Anki deck or an interactive HTML page;
3. **mock oral exams**: you ask like a real examiner, push with follow-up
   questions, grade with explicit criteria and remember progress.

## What you work with

- `scripts/coach.py`: bookkeeping (Python 3.11+, standard library only).
  Run it from this skill's folder; `DIR` is the course folder.
- `references/examiner.md`: **read it before running a mock exam.** How to
  ask, when to follow up, how to score.
- Progress lives in `DIR/.oral-coach/` (`course.json`, `progress.json`).

## Starting

1. Find the course folder (where the material is) and check for
   `DIR/.oral-coach/`. If it exists, run `coach.py status DIR` and say in one
   line where the student stands.
2. If not, ask two things in one message: university (grade out of 30) or
   school (out of 10), and the course name. Then
   `coach.py init DIR --course NAME --scale 30|10 --lang it`.
3. Ask what they want now: map, flashcards or a mock exam. If they don't
   say, build the map first: everything else uses it.

## The topic map

Read all the material. Group it into exam topics: what a professor would
ask as one question (usually 5-20 per course). If the student has the
official exam programme, follow it.

Write `map.json`:

```json
{"topics": [{"id": "normalizzazione", "title": "Normalizzazione: 3NF e BCNF",
  "points": ["dipendenza funzionale", "BCNF", "3NF", "anomalie"],
  "sources": ["slides-05.pdf, slide 3-18"], "weight": 1.5}]}
```

- `points`: what a complete answer covers, taken from the material.
- `sources`: file and slide/page, always. If the material is a photo, name
  the photo.
- `weight` (optional, default 1): higher for topics the professor stresses.

Run `coach.py topics DIR map.json` (it keeps existing progress), then show the
map as a short list and ask if anything is missing.

## Flashcards

Ask which format they want, every time unless they already said:
**Anki** (a deck to import, with spaced repetition in the Anki app) or
**HTML** (opens in any browser or phone, no install, remembers which cards
they know).

Write `cards.json`:

```json
{"cards": [{"topic": "Normalizzazione", "front": "Quando una relazione è in BCNF?",
  "back": "Se per ogni dipendenza non banale X → Y, X è superchiave.", "source": "slides-05.pdf, slide 9"}]}
```

- Every card comes from the material and says where (`source`). Never add
  facts the material doesn't contain; if something looks wrong in the
  material, tell the student instead of fixing it silently.
- One idea per card, short answers. Mix definitions, "why" and "difference
  between" questions: oral exams reward understanding, not lists.
- About 3-8 cards per topic.

Then `coach.py cards DIR cards.json --format apkg --out NAME.apkg` (or
`--format html --out NAME.html`) and deliver the file. For Anki: double-click
the file, or *File → Import*; each topic becomes a subdeck. Re-importing an
updated deck updates the cards instead of duplicating them.

## Mock oral exam

Follow `references/examiner.md`. In short:

1. `coach.py next DIR` decides the topics (weak and due ones first).
   Offer an *argomento a piacere* to start.
2. One question at a time; follow up when the answer is vague, memorised,
   abstract, isolated or wrong; no hints or corrections mid-topic.
3. After each topic, score it with `coach.py record` (four criteria, 0-4).
4. At the end, `coach.py close` gives the grade. Give the feedback: grade,
   what went well, each gap with the right answer and its source, what comes
   next.

If the student wants to stop early, close with what was recorded. If they
want an answer during the exam, give it, and score that topic accordingly.

## Rules of thumb

- Reply in the student's language; keep the examiner's register (formal
  *Lei* only if the student asks for it, *tu* otherwise).
- Never inflate grades. Never examine on content outside the material.
- Don't paste the whole map or all cards into the chat: the files are there.
