# rust-shorts-bot

Automated daily "Rust Zero to Pro" YouTube Short (beginner to advanced lessons, see state/curriculum.json).
- When a run asks you to make today's video, follow **RUNBOOK.md** step by step.
- Pipeline code is in `pipeline/` (render, voice, music, captions). Don't change it during a daily run
  unless a bug blocks the video; if you fix something, commit it separately with a clear message.
- Example specs: `samples/` (`samples/library` shows every visual). Posted history: `state/history.json`.
- **Titles (owner, Dec 31): short and eye-catching.** Shorts ≤ 40 chars, long videos ≤ 60. Lead with the search word,
  then a hook ("ESP32 Explained in 10 Minutes", "Two Sum in ONE Pass 🐍🦀"). No "#Shorts", no keyword lists in parentheses:
  model names and keywords go in the description and tags.
