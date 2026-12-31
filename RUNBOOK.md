# Daily "Rust Zero to Pro" Short: runbook

Each daily run is a fresh Claude Code cloud session that makes **one beginner-friendly lesson** and
posts it to go public at **10:00 IST**. Follow these steps in order.

`TODAY` = today's date in **Asia/Kolkata** (YYYY-MM-DD). Episode folder: `episodes/TODAY/`.

**Golden rules**
- Audience: someone learning Rust from zero. One concept per video, plain words, define any jargon.
- Everything taught must match the official docs (The Rust Book / std docs / the crate's docs).
  Read the lesson's `source` page today before writing. If unsure, leave it out.
- All code shown must compile; `pipeline/check_code.py` enforces it (it runs in the build).
- Never post twice in one day: if `state/history.json` already has an entry with `date` == TODAY,
  stop and report. If any step fails and you can't fix it, **do not publish**; report what failed.

## 1. Setup (about 1 min)
```bash
bash pipeline/setup.sh
```

## 2. Pick today's lesson
Open `state/curriculum.json` and take the **first lesson whose `day` is not in `state/history.json`**
(field `day`). Also note the lesson after it (for the "Tomorrow:" teaser). Read its `source` URL
(WebFetch or the web-fetch agent) and, if needed, the matching std docs page.

## 3. Write `episodes/TODAY/spec.json`
Look at **`samples/kiri-ocean`** and **`samples/ownership-matrix`**: these are the owner's reference
styles (theme + motion graphics). **`episodes/2026-11-19-day5/spec.json` (Day 5) is the model for the level of detail** (its hook and title predate the
Day 9 hook/title rules below; follow the rules, not its opening line). Day parity picks the theme: **odd day → `"ocean"`, even day → `"matrix"`**.

Required top level:
```jsonc
{
  "day": 4,
  "topic": "Variables & mutability",            // lesson title
  "theme": "matrix",                             // odd=ocean, even=matrix
  "brand": "LEARN  ·  RUST",                   // no day number on screen (reach rule)
  "sources": ["<lesson source url>", "..."],
  "youtube": { "title": "...", "description": "...", "tags": [...] },
  "scenes": [ ... ]
}
```

### Bolt, the channel robot (owner, Dec 14)
Always set top-level `"mascot"`: `"fox"` with `"voice": "af_heart"`, `"voice_fx": "fox"`, `"speed": 1.05` (default from Dec 22: the owner's fox astronaut, `pipeline/mascot_fox.py`,
lips synced to the voice, blinks) or the older `true` (Bolt) / `"oxide"`. The mascot TEACHES the lesson (owner, Dec 22: no thought cloud):
in every scene except `hook` and `cta` the scene (heading, code, terminal, diagram) sits on a teaching board at the top,
and the mascot stands below it, alternating left/right each scene, pointing up at the board with a pointer stick
while the other hand gestures with the voice (`teach` pose; `think`/`talk`/`point` overrides become `teach`).
Bolt's face follows the scene type (sad on a mistake, star eyes after a successful run); override per scene with
`"bolt": {"pose": "...", "face": "..."}` (poses/faces in `pipeline/mascot.py`). Keep the hook `big` ≤ 11 chars so it stays on one line above Bolt.

### Look: clean (owner, Nov 26)
Every Short uses the **clean** style (the default; `"style": "clean"`): a plain dark background, no moving background, no camera moves,
flashes or glow, and every scene shown finished (no pop-in or slide-in). The only motion is the code-line highlight that follows the voice,
plus plain captions. Don't set `"style": "cinematic"` unless the owner asks for it.

### Scene structure: detailed and flawless (8-10 scenes, 60-79 s, still a Short)
The owner wants every lesson **very detailed**. Target **140-185 words** of narration and **60-79 s**
(`voice.py` refuses anything over 1:19; the title still ends with `#Shorts`). Use this structure:
**Reach rule (Dec 22 audit: Days 31-35 got 5-15 views; standalone curiosity Shorts got 30-94).** Almost every
viewer is a stranger from the Shorts feed, so every Short must stand alone: never show "Day N" on screen or say
it in the narration; the "Day N" only lives in the title suffix and description. No "Tomorrow:" ending: end on a
question that invites a comment (comments are what make YouTube push a Short further).
1. `hook` with a `visual` from the lesson's list: `top` "Rust in 60s", `big` a 1-3 word tension line (≤ 11 chars so it stays
   on one line above the mascot, e.g. "v[99] crash", "Skip match").
   **The first 2 seconds decide whether people swipe away.** The hook narration (≤ 16 words) must open with the
   payoff, NOT "Rust, day N": a surprising result, a scary error, or a question a learner actually has.
   Good: "This compiles in C. Rust refuses it. Here's why." / "255 plus 1 in Rust? Not 256." /
   "Why can't I change x? Rust says no." Bad: "Rust, day seven. Today we learn bool and char."
2. `code`: the main example with **`steps`**: a line-by-line walkthrough. Each step = `{"lines": [n], "note": "≤ 34 chars", "at": "<exact phrase from this scene's say>"}`;
   the highlight switches when that phrase is spoken, so pick the words that introduce each line.
3. `visual`: the concept animated (what the code does in memory / in flow).
4. `run` with `"from_code": <index of the code scene>`: a terminal running `cargo run` with the **real output**
   (captured by `check_code.py`; never type outputs by hand). Set top-level `"crate"` to a short project name.
5. `code` + `expect_error`: the classic beginner mistake.
6. `run` from that mistake scene: the **real compiler error**, then say the fix.
7. Optional: a second `code` / `visual` for the next nuance (e.g. how it differs from what came before).
8. `bullets` "Recap": 3-4 items (≤ 30 chars each).
9. `cta`: heading "Your turn", `question` = a 2-line opinion/experience question about this lesson (each ≤ 20 chars,
   e.g. ["get or [ ]:", "which do you use?"]), sub "Answer in the comments", say = the question + "Tell me in the comments, and follow for more Rust."

Rules the spec check enforces: ≥ 1 `run` scene, ≥ 1 `code` scene with `steps`, each visual at most twice,
heading ≤ 30 chars, sub ≤ 40, caption ≤ 34, big ≤ 26, ≥ 2 `visual` scenes, hook has a `visual`.

### Flawless review (do this every day before the full render)
Open `build/preview.png` and check **every** tile: no text touching or overlapping other text or animations,
nothing cut at the edges, terminal text readable, highlighted code lines match what the narration says at that
moment, captions show code spelled correctly (add `captions` to a scene whenever `say` spells code out loud),
numbers in narration equal the real output. Fix and re-preview until there is nothing left to fix.
For a closer look at a scene, render single frames: `python3 pipeline/render.py EP --preview 0.2,0.5,0.8`.

### Visuals (pick what *shows* the narration)
| visual | shows | params |
|---|---|---|
| `vars` | variable boxes; `mut` ones change value, immutable ones shake + "cannot assign twice" | `items` [{name, value, mut, change, kw, type, shadows, plain}] ≤ 4 (`plain`: just a label + box, for things like `tup.0` that aren't `let` bindings) |
| `flow` | a value tests match/if arms in order, lands on the matching one | `input`, `kind` ("match"/"if"), `arms` [{pattern, result}] ≤ 4, `hit` (index) |
| `pipeline` | iterator stages, values flow down and transform | `stages` [{name, out: [values]}] ≤ 4 (values must be correct!) |
| `ownership` | stack vars → heap value; `mode: "move"` (default) strikes the old owner, `"borrow"` draws a dashed reference | `a`, `b`, `value`, `note`, `mode` |
| `shield` | memory grid, a bad pointer gets blocked | `label` |
| `compiler` | file → gears → binary ✓ | `file`, `output`, `badge` |
| `layers` | isometric stack, highlighted layer drops in | `layers` [bottom→top] ≤ 5, `highlight` |
| `tree` | tree growing from a root | `root`, `children` [{name, children: [..]}] |
| `lanes` | runtime dispatching tasks/threads | `labels` ≤ 5, `hub` |
| `network` | hub + nodes + packets | `center`, `nodes` |
| `race` / `gauge` | comparisons / one big number | see `pipeline/visuals.py` (real numbers only) |
| `containers` | isometric containers | `label`, `count` |

Other scene types: `code` (`heading`, `sub`, `file`, `code` ≤ 12 lines × ≤ 34 chars, `highlight`
[line numbers], `caption`, `check`, `expect`, `expect_error`), `bullets` (`heading`, `items`), `cta`.
Every scene needs `say`. Narration length follows the scene-structure section above: **140-185 words** in total (hook ≤ 16, any scene ≤ 55); `voice.py` refuses anything over 79 s. On-screen text must match what's said.
Spell out symbols for the voice: "let mut x", "x equals five", "ampersand s" for `&s`,
"double colon" for `::`, "vec bang" for `vec!`, "println bang".

### Code scenes must compile
`code` is what's shown (short lines). If it's a snippet, put a **full program** in `check` that
contains it, e.g. code `let mut x = 5;\nx = 6;\nprintln!("{x}");` with
check `fn main() {\n    let mut x = 5;\n    x = 6;\n    println!("{x}");\n}` and expect `6`.
Mistake scenes: `expect_error: "E0384"` (the build fails if it compiles or the code differs).

### Thumbnail (cover frame)
YouTube does not accept uploaded thumbnails for Shorts, so the pipeline renders a designed cover
(`build/thumbnail.png`) and uses it as the **first frames** of the video. Add to the spec:
```jsonc
"thumbnail": { "lines": ["WHY LEARN", "RUST?"],   // 1-2 punchy lines, ≤ 11 chars each, CAPS; line 2 is accent-coloured
               "visual": "shield",                 // the most telling visual for the lesson
               "params": { "label": "memory safe · no GC" } }   // optional overrides for that visual
```
`DAY N`, `IN 60 SECONDS` and the series name are added automatically. The render also writes
`build/thumbnail_16x9.jpg` (1280×720) and `build/thumbnail_vertical.jpg` (1080×1920), both < 2 MB,
for the owner to upload by hand in YouTube Studio. Check `thumbnail.png` (it is
also the first tile of `preview.png`) before rendering.

### Titles: short and eye-catching (owner, Dec 31; overrides the length rules below)
Shorts ≤ 40 characters, long videos ≤ 60: the search word first, then a hook. No "#Shorts" (YouTube detects Shorts
by format) and no keyword lists in parentheses; those go in the description and tags.
Examples: "ESP32 Explained in 10 Minutes", "Arduino Explained: Why 1023?", "Two Sum in ONE Pass 🐍🦀".

### Title, description, tags (search phrase first)
From Day 9 on (enforced by the spec check):
- **Title = what a learner would type into YouTube search, then the series tag:**
  `<search phrase / hook> 🦀 | Rust Day N #Shorts`, ≤ 90 chars, never starting with "Rust Day".
  Examples: `How Functions Work in Rust (fn, return, ->) 🦀 | Rust Day 9 #Shorts`,
  `Why Rust Won't Let You Change a Variable (let vs mut) 🦀 | Rust Day 4 #Shorts`,
  `Rust if/else Is an Expression?! 🦀 | Rust Day 13 #Shorts`. Prefer "How to…", "What is…", "Why…",
  "X vs Y" phrasing: Day 2 ("Install Rust & Hello World") got 4x the views because people search for it.
- **No `<` or `>` anywhere in the title or description** (YouTube rejects them): write `->` as `→` and say so next to the code.
- **Description line 1 repeats the search phrase** (it's what search and the Shorts feed show), then the details.
  "Rust Day N" can appear later in the first paragraph.

### Title, description, tags (trendy, searchable)
- Title: see "search phrase first" above (ends with `| Rust Day N #Shorts`).
- Description: use this template, 10-13 hashtags total (YouTube ignores all if > 15):
```
<search phrase>: <one-sentence hook / what you'll learn>. (Rust Day N of the Zero to Pro series)

📌 In this short:
✅ <point 1>
✅ <point 2>
✅ <point 3>

💻 Code from the video:
<the main code snippet, plain text>

📖 Learn more: <source url>
⏭️ Tomorrow: <next lesson title>

Follow for a new Rust lesson every day at 10 AM IST, from zero to pro 🦀
💬 Questions? Drop them in the comments 👇

#rust #rustlang #learnrust #rustprogramming #programming #coding #codingforbeginners #learntocode #100daysofcode #developer #<1-2 lesson tags> #shorts
```
- Tags (≤ 480 chars total): `rust`, `rust programming`, `learn rust`, `rust tutorial`,
  `rust for beginners`, `rust day N`, `rustlang`, `<lesson keywords x3-5>`, `programming`, `coding`.

## 4. Build
First run the preflight check. Every `FAIL` blocks the run; if it says today or this day is already posted, stop and report:
```bash
python3 .claude/skills/rust-short-preflight/preflight.py episodes/TODAY
```
```bash
pipeline/build.sh episodes/TODAY --preview   # spec + code checks, then build/preview.png
```
Read `preview.png`. Fix any overflow, overlap or tiny text, then:
```bash
pipeline/build.sh episodes/TODAY             # about 3-5 min → build/video.mp4 (captions burned in)
```

## 5. Upload and schedule (Uplika connector)
Run the preflight check again (`python3 .claude/skills/rust-short-preflight/preflight.py episodes/TODAY`) and only continue on exit 0.
1. `select_channels` scope `["youtube"]` → account id (handle `shreyashsarage`). Missing/unhealthy →
   stop and report: reconnect at https://uplika.com/dashboard/connections.
2. `media_presign` (fileName `rust-day-N.mp4`, `video/mp4`, bytes, width 1080, height 1920, durationMs, aiGenerated false).
3. `curl -sS --retry 3 -o /dev/null -w "%{http_code}\n" -X PUT -H "Content-Type: video/mp4" --upload-file episodes/TODAY/build/video.mp4 "<uploadUrl>"` → must print 200.
4. `media_complete`.
5. `publish` with `wait: true`, `content` = description, `options.youtube` =
   `{ title, tags, privacyStatus: "private", publishAt: "<TODAY>T10:00:00+05:30", categoryId: "27",
   defaultLanguage: "en", containsSyntheticMedia: false, madeForKids: false }` (27 = Education;
   madeForKids false is the owner's standing choice: never leave it out). If 10:00 IST is less than
   5 minutes away or has passed, publish right away instead: `privacyStatus: "public"` and no `publishAt`.
6. Confirm status `published` (uploaded + scheduled); note permalink and warnings.

## 6. Record and push
Append to `state/history.json → posted`:
`{"date": TODAY, "day": N, "topic": ..., "title": ..., "url": ..., "publishAt": ..., "sources": [...]}`.
Copy `build/thumbnail_16x9.jpg` and `build/thumbnail_vertical.jpg` into `episodes/TODAY/`.
Commit `episodes/TODAY/spec.json`, the two thumbnails and `state/history.json` (videos are git-ignored) and push to `main`:
`git -c push.negotiate=true push origin main` (retry up to 4 times on network errors).

## 7. Final report (last message)
Day number, lesson, title, YouTube link, scheduled time (IST), and anything the owner should check.
Attach both thumbnails with SendUserFile if that tool exists, and give their GitHub links
(`https://github.com/ShreyashSarage/Youtube_automation/blob/main/episodes/TODAY/thumbnail_16x9.jpg`, same for `thumbnail_vertical.jpg`)
with the reminder: YouTube Studio → Content → the video → Thumbnail → Upload file.
If something failed, say which step and why.
