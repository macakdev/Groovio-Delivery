# The decision page

One local page with every decision that waits on the user: they click A, B or C, or write their own answer, press OK once, and the session goes on with the answers. The lanes that ask more than one thing use it: `decide`, `design`, `readiness`, `genesis`, and `ship` when several changes wait at gates. `scripts/decisions.py` collects, checks and serves it; you add what only judgement can: the question in plain words, the options, the recommendation.

**When not:** one question with short options → `AskUserQuestion`. A page is for two or more decisions, or for one that has to be seen (screens, an architecture).

## 1. Collect

`python3 -I "<plugin root>/scripts/decisions.py" collect [<IN-NNN | AD-NN | change-id> …]` prints the run folder and the items: gates of stopped workers, open `decision` rows (with the proposed AD they cite), other `proposed` ADs, already ordered by what they block. `backlog` lists the ids of ADs and `review` rows that block nothing: they are on the page too, folded at its end with accept / change / reject and one button for all. Add nothing to them and do not read them up; name one in `items.json` only when it matters now. A lane that brings its own items and wants none of these: `collect --empty`.

`unprocessed` not empty → answers the user already sent and nobody wrote down (a session that ended). Take those first: `serve <that run>` prints them at once; write them, mark them `done`, then collect again.

## 2. Write `<run>/items.json`

`{"title": "…", "intro": "…", "items": [ … ]}`, in the project's language. An item with the id of a collected one is laid over it, so name only what you add or change; any other id is a new item (`kind`: `design` or `question`); `"skip": true` leaves one out. Fields: `decisions.py --help`.

The user decides from this page alone, without opening the doc. So for each item:

- **`question`**: one sentence that can be answered, not the row's shorthand ("Confirm AD-03" → "How will documents sync between devices?"). **`context`**: at most two sentences, only what the choice depends on. Read `about` for it, and the cited section when that is not enough. An id the doc defines (`AD-03`, `R-012`, `IN-004`, `G2`, a change-id) becomes a link that shows its detail on the page, so name it as an id and never explain it twice; the sentence still has to make sense without the click. `refs` (a list of ids) puts them on a card of your own.
- **2 to 4 `options`** that really differ. `title` in a few words, `text` = what happens when they pick it, in one sentence. Add the rest only where it helps to compare: `pros` / `cons` (up to 3, short), `facts` (the same labels in every option: price, time, limits), `flow` (an architecture or a process as 2 to 6 boxes in order), `image` (the absolute path of a rendered board or screenshot).
- **`recommended`** and **`why`** in one sentence. `null` only when there honestly is no better option.
- An action outside the repo (an accountant, a purchase) → options "Done" and "Cancel". "Not yet", a note and an own answer are on every card already: never add them as options.
- A `BA-NN` row and a `proposed` AD come with Accept / Accept with changes / Reject. Say in `text` what accepting means. An AD that is really a choice between designs gets those as options instead.

Never put money, accounts, contracts, secrets, real users' data or a security warning behind a recommendation that "accept all" would fill in: `recommended: null` for those, with your view in `context`.

More than about 12 decisions outside the backlog → put the first 12 on this page and say in `intro` how many come after it (`"skip": true` for those).

`intro`: one or two sentences: how much gets unblocked, and what to look at first.

## 3. Serve and go on

Run `python3 -I "<plugin root>/scripts/decisions.py" serve <run>` with **`run_in_background: true`**. It opens the page in the user's browser and waits. Read its output once: exit 1 → fix the `error:` lines in `items.json` and serve again; `browser: it did not open` → give the user the address. Say in one line that the page is open and how many decisions it has (the backlog apart), then go on with work that does not depend on them, or end the turn. Never poll it and never ask the same questions in the chat.

The command ends the moment the user presses OK, and its output is the answers. **Start on them at once, without asking to confirm:** the click was the answer.

| Exit | Do |
|---|---|
| 0 | Write the answers (step 4) |
| 3 | Nobody answered in time; the clicks are kept. Say so in one line; the same `serve <run>` opens it again |
| 4 | No page here (a remote or a headless session, no local port): ask the same items with `AskUserQuestion`, up to four per call, the recommended option first |

The user answers in the chat instead → take that, and stop the background task.

## 4. The answers

Each has `state`: `answered`, `later` ("Not yet") or `open` (not touched). Only `answered` rows are written. `titles` is what they picked, `note` their words: a note beside a choice changes it ("B, but without the header"), a note without a choice is the answer. `why` is there when they took your recommendation: use it for the AD's **Why:**, else the note. An answer you cannot apply as it stands → write the others first, then ask about that one.

Write them where the lane says (`decide` step 4 for rows and ADs). Then `decisions.py done <run>`, so no later session takes them for unwritten.

A gate's answer is already in the worker's `report.json` as `gate.answer`. In the session that runs the wave, resume the worker with it (`ship` step 5). In any other session leave it there and say so: the wave's integrator picks it up.
