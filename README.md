# American Law & Policy — the Wire

A Drudge-style news wire tracking the law, the courts, and politics Gerard Filitti covers
as a legal analyst. Sibling to **Jew-hatred Today** — same engine, different editorial
brain. Runs on your Mac every 4 hours; you paste the result into amlawpolicy.com.

## What it does

1. **Gathers** recent candidate headlines from Bing News RSS (targeted legal/political
   queries) plus direct beat feeds (DOJ, SCOTUSblog, Courthouse News, Volokh Conspiracy,
   Election Law Blog, Just Security, THE CITY, Gothamist, NY Post Metro, The Hill,
   National Review, Reason). No API key needed for this step.
2. **Curates** with Claude (Opus 4.8) across seven beats, tagging each story with a
   section and ranking by significance, then picking one story for the 🚨 SIREN:
   - **Courts & the Constitution** — SCOTUS/appellate rulings, dissents, doctrine,
     election & takings law, separation-of-powers fights.
   - **Lawfare & the DOJ** — indictments, prosecutions, sentencings, major trials.
   - **New York** — Hochul, City Hall, the City Council, NYPD, Albany (Mamdani and the
     DSA have their own sections).
   - **Zohran Mamdani** — his mayoralty, actions, appointments, agenda, campaign.
   - **Democratic Socialists of America** — the DSA org and movement: chapters,
     endorsements, candidates and elected members, socialist-left electoral activity.
   - **Civil Rights & Free Speech** — affirmative action / DEI / SFFA, First Amendment,
     campus speech, censorship.
   - **National Security & Foreign Policy** — domestic terrorism, China, Russia,
     cartels, the border, foreign influence, cyber, **plus Iran and Middle-East
     geopolitics** (nuclear diplomacy, strikes, sanctions, regional security, Israel as
     a foreign-policy/military actor).
3. **Excludes, in code and in the prompt**, only what belongs to the sibling site:
   antisemitism and anti-Jewish **hate incidents** (attacks, vandalism, harassment,
   Holocaust denial). Israel / Iran / Middle-East *geopolitics* is IN scope here as
   national security & foreign policy — the boundary is anti-Jewish hate, not Israel.
   (To split Israel/Iran back out, re-add those terms to `EXCLUDE_KW` in `generate.py`.)
4. **Prioritizes Gerard Filitti** — a dedicated `"Gerard Filitti"` search flags every
   article he appears in (including ones that only *quote* him). The curator keeps the
   on-beat ones, floats them to the top, and promotes the top one to the SIREN.
5. **Writes four files** into `public/` — two layouts, each in two forms:
   - Beat-sectioned: `index_sections.html` (preview) + `embed_sections.html` (paste). ← default
   - Flat single column: `index.html` (preview) + `embed.html` (paste).

Claude returns *indices* into the fetched candidate list, never re-typed URLs, so every
link is a real fetched URL.

---

## One-time setup

```bash
cd /Users/filitti/Downloads/american-law-policy-wire
./setup_local.sh                       # creates venv, installs deps
echo 'ANTHROPIC_API_KEY=sk-ant-...' > .env    # your key from console.anthropic.com
./run.sh                               # test run -> writes public/*.html
open public/index_sections.html        # preview it
```

(No key yet? `./run.sh` still works via a cruder keyword-only fallback.)

### Schedule it every 4 hours (launchd)

```bash
cp com.amlawpolicy.update.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.amlawpolicy.update.plist
```

It runs immediately, then every 4 hours while you're logged in. Logs go to `run.log`.
To stop: `launchctl unload ~/Library/LaunchAgents/com.amlawpolicy.update.plist`.

---

## Posting an update to amlawpolicy.com (manual)

1. Copy the layout you want to the clipboard:
   - Beat-sectioned:  `./copy.sh`
   - Flat single column:  `./copy.sh flat`
2. On amlawpolicy.com: edit the page → open the **Code Block** → select all, delete,
   paste, Save.

For a hands-off version that self-updates on every visitor, use `amlawpolicy-embed.html`
instead: publish `public/` to GitHub Pages (the included Action does this), then paste
that small snippet once — it fetches the latest fragment client-side every 10 minutes.

---

## Tuning

- **Priority names:** `PRIORITY_NAMES` in `generate.py` (default `["gerard filitti",
  "filitti"]`). Set `PRIORITY_AS_SIREN = False` to keep priority stories at the top
  without forcing them into the red siren slot.
- **Sources / topics:** `QUERIES` and `DIRECT_FEEDS`.
- **Beats & scope:** the `SYSTEM` prompt (in-scope / out-of-scope, section definitions).
- **The exclusion boundary:** `EXCLUDE_KW` (anti-Jewish-hate incident markers only;
  Israel/Iran/Middle-East geopolitics is in scope).
- **Sections shown & order:** the `SECTIONS` list.
- **Recency window:** `MAX_AGE_DAYS` (default 6) and `PRIORITY_MAX_AGE_DAYS` (12).
- **Refresh cadence:** `StartInterval` in the `.plist` (seconds; 14400 = 4 hours).
- **Look:** the `_content()` / `_content_sections()` functions — only `<font>`/`<table>`/
  `<hr>`, no CSS, no JS.

## Files

- `generate.py` — the pipeline.
- `run.sh` / `setup_local.sh` / `copy.sh` — local runner, setup, clipboard helper.
- `com.amlawpolicy.update.plist` — the 4-hour launchd schedule.
- `.env` — your `ANTHROPIC_API_KEY` (git-ignored).
- `public/index_sections.html`, `public/embed_sections.html` — beat-sectioned (default).
- `public/index.html`, `public/embed.html` — flat layout.
- `amlawpolicy-embed.html` — client-side self-updating snippet for the hosted version.
- `.github/workflows/update.yml` — optional cloud alternative (GitHub Actions + Pages).

## Notes / limitations

- Direct feeds give clean publisher links; Bing items are redirect URLs that resolve to
  the publisher in a browser.
- If Claude declines a run or the API is down, the page still builds via the keyword-only
  fallback (cruder filtering, section guesses from keywords).
- The pasted fragment updates only when you paste a new version; the GitHub Pages +
  `amlawpolicy-embed.html` route updates itself.
