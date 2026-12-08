<h1 align="center">Oral Exam Coach</h1>

<p align="center">
  An agent skill that prepares you for an <b>oral exam</b> from your own course material:
  a topic map, flashcards (Anki or HTML), and mock exams with a real examiner's
  follow-up questions, a grade and progress across sessions.
</p>

<p align="center">
  <a href="#english">English</a> · <a href="#italiano">Italiano</a>
</p>

<p align="center">
  <a href="https://github.com/andrealb022/oral-exam-coach/actions/workflows/ci.yml"><img src="https://github.com/andrealb022/oral-exam-coach/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license">
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
</p>

<p align="center">
  Part of <a href="https://github.com/andrealb022/skills"><b>andrealb022/skills</b></a>, a catalog of agent skills for everyday work and life.
</p>

---

## English

### Why

Flashcard tools test whether you remember a definition. An oral exam tests
whether you can **explain**: the professor asks a broad question, listens,
and then pushes ("why?", "give me an example", "how does this relate to…?").
Oral Exam Coach trains exactly that, from your own slides and notes.

### What it does

| | |
|---|---|
| 🗺️ **Topic map** | Turns slides, notes, handouts (even photos) into the list of exam topics, each with its key points and where they are in the material |
| 🃏 **Flashcards** | Asks you every time: an **Anki deck** (one subdeck per topic, re-import updates instead of duplicating) or an **HTML page** that works offline on any phone and remembers what you know |
| 🎓 **Mock oral exam** | One question at a time. Vague, memorised or wrong answers get a **follow-up question**, not a correction. Optional *argomento a piacere* to start |
| 📝 **Honest grade** | Four explicit criteria (correctness, completeness, terminology, connections), **out of 30** (university, 18 to pass, *lode*) or **out of 10** (school), with feedback: what went well, each gap with the right answer and its source |
| 📈 **Progress** | Remembers every session. Weak topics come back first (spaced practice), strong ones less often, and you see your trend |

<p align="center"><img src="docs/flashcards.png" width="560" alt="HTML flashcards: topic filter, review-only mode, progress bar"></p>

### A mock exam, in short

> **Coach:** Let's start with normalisation, which went worst last time. Tell me about it.
>
> **You:** It's for making tables better organised.
>
> **Coach:** Better organised in what sense? What problems does it avoid?
>
> **You:** Redundancy… and the insertion, deletion and update anomalies.
>
> **Coach:** Good. When is a relation in BCNF?
>
> … three topics later …
>
> **Coach:** **24/30.** Clear on transactions and ACID. To fix: the difference between 3NF and BCNF
> (3NF also allows X → Y when Y is a prime attribute; BCNF doesn't): notes §2, lesson 5.
> Next time we start from normalisation and indexes.

### What makes it different

- **Examines like a person, not a quiz.** Follow-up questions when the
  answer is vague, abstract, memorised or isolated, as in a real oral exam.
- **Grades with stated criteria, in the Italian scales.** No inflated
  marks; every gap comes with the right answer and the slide or page.
- **Only your material.** Every card and every question comes from the
  course files and cites them. Nothing invented from outside.
- **Anki or browser, your choice each time.** The Anki deck is built with
  the Python standard library and tested against the official Anki library.
- **Remembers you.** Progress stays in a readable folder next to your notes
  (`.oral-coach/`), so the next session starts where you are weakest.

### Installation

<details open>
<summary><b>Claude Code: plugin (recommended)</b></summary>

```text
/plugin marketplace add andrealb022/skills
/plugin install oral-exam-coach@andrealb022-skills
```

The first command adds the [whole catalog](https://github.com/andrealb022/skills),
so you can install the other skills from it later.
</details>

<details>
<summary><b>Claude Code: manual copy</b></summary>

```bash
git clone https://github.com/andrealb022/oral-exam-coach.git
mkdir -p ~/.claude/skills
cp -r oral-exam-coach/skills/oral-exam-coach ~/.claude/skills/
```
</details>

<details>
<summary><b>claude.ai and Claude Desktop</b></summary>

1. Download `oral-exam-coach.zip` from the [latest release](https://github.com/andrealb022/oral-exam-coach/releases/latest).
2. Make sure **Code execution and file creation** is enabled in *Settings → Capabilities*.
3. Go to *Customize → Skills*, click **+**, then **Create skill → Upload a skill**, and choose the zip.
4. Toggle the skill on.

On claude.ai progress lasts as long as the files do: download the
`.oral-coach` folder (or keep the course in a Project) to continue later.
</details>

<details>
<summary><b>Cursor, Codex, Gemini CLI, Copilot and other agents</b></summary>

```bash
npx skills add andrealb022/oral-exam-coach        # current project
npx skills add andrealb022/oral-exam-coach -g     # all projects
```

The agent needs to be able to run Python 3.11+.
</details>

<details>
<summary><b>Agensi: one-click install</b></summary>

Oral Exam Coach is also on [Agensi](https://agensi.io), the skill marketplace for
Claude Code, Codex, Cursor and other agents. Install it from there and new
versions reach your agent automatically.
</details>

### Usage

Open the folder with your course material, then ask, for example:

- *"I have my Databases oral next week: here are the slides. Make me the topic map."*
- *"Make flashcards for Anki."* / *"Make flashcards I can use on my phone."*
- *"Give me a mock oral exam, 4 topics, out of 30."*
- *"How am I doing? What should I review?"*

Try it on the sample course: [examples/](examples) has invented notes, the
topic map and cards built from them, an [HTML deck](examples/flashcards.example.html)
and an [Anki deck](examples/basi-di-dati.example.apkg).

### Repository layout

```text
skills/oral-exam-coach/
├── SKILL.md                 instructions for the agent
├── scripts/coach.py         map, spaced practice, grading, Anki and HTML decks
├── references/examiner.md   how to ask, follow up and score
└── evals/                   test cases for the agent (not in the zip)
tests/                       unit tests (plus an import test with the official Anki library)
examples/                    sample notes, map, cards and decks
```

### Development

```bash
python3 -m unittest discover -s tests         # unit tests
pip install anki && python3 -m unittest discover -s tests   # also imports the deck in real Anki
python3 scripts/validate.py                   # validate the skill
./scripts/package.sh                          # build dist/oral-exam-coach.zip
cd skills/oral-exam-coach && claude plugin eval .   # agent test cases (Claude Code)
```

### License

[MIT](LICENSE) © andrealb022. The Anki package layout follows
[genanki](https://github.com/kerrickstaley/genanki) (MIT).

---

## Italiano

### Perché serve

Le app di flashcard verificano se ricordi una definizione. L'orale verifica
se sai **spiegare**: il professore fa una domanda ampia, ascolta, e poi
incalza ("perché?", "mi fai un esempio?", "come si collega a…?"). Oral Exam
Coach allena proprio questo, partendo dalle tue slide e dai tuoi appunti.

### Cosa fa

| | |
|---|---|
| 🗺️ **Mappa degli argomenti** | Trasforma slide, appunti, dispense (anche in foto) nell'elenco degli argomenti d'esame, ognuno con i punti chiave e dove trovarli nel materiale |
| 🃏 **Flashcard** | Te lo chiede ogni volta: **mazzo Anki** (un sottomazzo per argomento; reimportandolo si aggiorna senza duplicati) o **pagina HTML** che funziona offline su qualsiasi telefono e ricorda cosa sai già |
| 🎓 **Simulazione d'esame** | Una domanda alla volta. Le risposte vaghe, imparate a memoria o sbagliate ricevono una **domanda di approfondimento**, non una correzione. Si può partire da un *argomento a piacere* |
| 📝 **Voto onesto** | Quattro criteri dichiarati (correttezza, completezza, terminologia, collegamenti), **in trentesimi** (università, 18 per passare, lode) o **in decimi** (scuola), con il feedback: cosa è andato bene, ogni lacuna con la risposta giusta e la fonte |
| 📈 **Progressi** | Ricorda ogni sessione. Gli argomenti deboli tornano per primi (ripetizione dilazionata), quelli forti più di rado, e vedi l'andamento |

### Un'interrogazione, in breve

> **Coach:** Partiamo dalla normalizzazione, che l'ultima volta è andata peggio. Me ne parli?
>
> **Tu:** Serve a organizzare meglio le tabelle.
>
> **Coach:** Meglio in che senso? Quali problemi evita?
>
> **Tu:** La ridondanza… e le anomalie di inserimento, cancellazione e aggiornamento.
>
> **Coach:** Bene. Quando una relazione è in BCNF?
>
> … tre argomenti dopo …
>
> **Coach:** **24/30.** Chiaro su transazioni e ACID. Da sistemare: la differenza tra 3NF e BCNF
> (la 3NF ammette X → Y anche quando Y è un attributo primo, la BCNF no): appunti §2, lezione 5.
> La prossima volta partiamo da normalizzazione e indici.

### Cosa la rende diversa

- **Interroga come una persona, non come un quiz.** Domande di
  approfondimento quando la risposta è vaga, astratta, mnemonica o isolata,
  come a un vero orale.
- **Voto con criteri dichiarati, nelle scale italiane.** Niente voti
  gonfiati; ogni lacuna ha la risposta giusta e la slide o la pagina.
- **Solo il tuo materiale.** Ogni flashcard e ogni domanda vengono dai file
  del corso e li citano. Niente aggiunto da fuori.
- **Anki o browser, scegli ogni volta.** Il mazzo Anki è generato con la
  libreria standard di Python e testato con la libreria ufficiale di Anki.
- **Si ricorda di te.** I progressi restano in una cartella leggibile accanto
  ai tuoi appunti (`.oral-coach/`): la sessione dopo riparte dai punti deboli.

### Installazione

<details open>
<summary><b>Claude Code: plugin (consigliato)</b></summary>

```text
/plugin marketplace add andrealb022/skills
/plugin install oral-exam-coach@andrealb022-skills
```

Il primo comando aggiunge l'[intero catalogo](https://github.com/andrealb022/skills),
così in seguito puoi installare da lì anche le altre skill.
</details>

<details>
<summary><b>Claude Code: copia manuale</b></summary>

```bash
git clone https://github.com/andrealb022/oral-exam-coach.git
mkdir -p ~/.claude/skills
cp -r oral-exam-coach/skills/oral-exam-coach ~/.claude/skills/
```
</details>

<details>
<summary><b>claude.ai e Claude Desktop</b></summary>

1. Scarica `oral-exam-coach.zip` dall'[ultima release](https://github.com/andrealb022/oral-exam-coach/releases/latest).
2. Controlla che **Esecuzione di codice e creazione di file** sia attiva in *Impostazioni → Funzionalità*.
3. Vai in *Personalizza → Skill*, clicca **+**, poi **Crea skill → Carica una skill** e scegli lo zip.
4. Attiva la skill.

Su claude.ai i progressi durano quanto i file: scarica la cartella
`.oral-coach` (o tieni il corso in un Progetto) per continuare più avanti.
</details>

<details>
<summary><b>Cursor, Codex, Gemini CLI, Copilot e altri agenti</b></summary>

```bash
npx skills add andrealb022/oral-exam-coach        # progetto corrente
npx skills add andrealb022/oral-exam-coach -g     # tutti i progetti
```

L'agente deve poter eseguire Python 3.11 o successivo.
</details>

<details>
<summary><b>Agensi: installazione in un clic</b></summary>

Oral Exam Coach è anche su [Agensi](https://agensi.io), il marketplace di skill per
Claude Code, Codex, Cursor e altri agenti. Installala da lì e le nuove
versioni arrivano all'agente in automatico.
</details>

### Come si usa

Apri la cartella con il materiale del corso e chiedi, per esempio:

- *"La settimana prossima ho l'orale di Basi di dati: ecco le slide. Fammi la mappa degli argomenti."*
- *"Fammi le flashcard per Anki."* / *"Fammi le flashcard da usare sul telefono."*
- *"Interrogami su 4 argomenti, voto in trentesimi."*
- *"Come sto andando? Cosa devo ripassare?"*

Provala sul corso di esempio: in [examples/](examples) ci sono appunti
inventati, la mappa e le carte create da questi, un [mazzo HTML](examples/flashcards.example.html)
e un [mazzo Anki](examples/basi-di-dati.example.apkg).

### Sviluppo

```bash
python3 -m unittest discover -s tests         # test unitari
pip install anki && python3 -m unittest discover -s tests   # importa anche il mazzo in Anki vero
python3 scripts/validate.py                   # valida la skill
./scripts/package.sh                          # crea dist/oral-exam-coach.zip
cd skills/oral-exam-coach && claude plugin eval .   # casi di test per l'agente (Claude Code)
```

### Licenza

[MIT](LICENSE) © andrealb022. La struttura del pacchetto Anki segue
[genanki](https://github.com/kerrickstaley/genanki) (MIT).
