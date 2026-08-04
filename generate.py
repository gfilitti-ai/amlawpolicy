#!/usr/bin/env python3
"""
American Law & Policy — a Drudge-style aggregator of the law, courts, and politics
Gerard Filitti covers as a legal analyst. Sibling to Jew-hatred Today; same engine,
different editorial brain.

Beats (in scope):
  1. Courts & the Constitution  — SCOTUS and appellate rulings, dissents, doctrine,
     election and takings law, the "who decides" fights.
  2. Lawfare & the DOJ          — indictments, prosecutions, sentencings, major trials,
     rule-of-law stories.
  3. New York                   — Hochul, City Hall, the City Council, NYPD, Albany, other
     local officials and elections (Mamdani and the DSA have their own sections below).
  4. Zohran Mamdani             — his mayoralty, official actions, appointments, agenda,
     campaign, and the legal/political fights centered on him.
  5. Democratic Socialists of America — the DSA as org and movement: chapters, endorsements,
     candidates and elected members, platform, socialist-left electoral activity.
  6. Civil Rights & Free Speech — affirmative action / DEI / SFFA, First Amendment,
     campus speech, censorship-vs-civil-rights.
  7. National Security & Foreign Policy — domestic terrorism, China, Russia, cartels,
     the border, foreign influence and cyber, PLUS Iran and Middle-East geopolitics
     (nuclear diplomacy, strikes, sanctions, regional security, Gulf-state diplomacy,
     and Israel as a foreign-policy / military actor).

Hard exclusion (belongs to jewhatredtoday.com, its sibling site):
  Antisemitism and anti-Jewish hate INCIDENTS (attacks, vandalism, harassment, threats
  to Jews, Holocaust denial) - kept on the sibling site to avoid duplication. This is
  about anti-Jewish HATE, NOT about Israel: Israeli/Iranian/Middle-East geopolitics is
  in scope here as national security & foreign policy.

Pipeline:
  1. Gather candidate headlines from Bing News RSS (topical queries) + direct beat feeds.
  2. Deduplicate and drop the excluded topics in code (a cheap, guaranteed boundary).
  3. Curate with Claude (Opus 4.8): apply the editorial scope, assign each story a beat
     section, rank by significance, pick ONE story for SIREN treatment.
  4. Render a single-column, <font>-tagged, no-CSS/no-JS HTML page.

No API key present? Falls back to a keyword-only ranker so the page still builds.
"""

import calendar
import html
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo

import feedparser

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "public/index.html")
MODEL = "claude-opus-4-8"
# Discovery uses Bing News RSS. Unlike Google News — which re-dates resurfaced articles
# so months-old stories look recent — Bing reports each article's TRUE publish date, so
# the hard age gate below actually catches old items. BING_FRESHNESS limits Bing to a
# recent window; MAX_AGE_DAYS is the real recency cap.
BING_FRESHNESS = "7"         # Bing qft "interval" value (~last week)
MAX_CANDIDATES = 300         # cap sent to the model, to bound token cost

# Hard age ceiling enforced in code, on each article's true publish date. Anything
# older than this is dropped outright. Legal news (a filed opinion, an indictment) gets
# covered over several days, so the window is a touch wider than the incident tracker.
MAX_AGE_DAYS = 6
PRIORITY_MAX_AGE_DAYS = 12   # priority (Filitti) coverage may be a little older
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# Names to always surface and float to the very top, regardless of the rest of the
# beat. Matched as a case-insensitive substring on the headline.
PRIORITY_NAMES = ["gerard filitti", "filitti"]
PRIORITY_AS_SIREN = True     # promote the top priority story into the SIREN slot

# Dedicated searches for priority coverage. A search for an exact name also returns
# articles that merely QUOTE the person (name not in the headline), so every result of
# these queries is flagged as priority — this catches pieces where Filitti is a quoted
# legal source. Wider window than the main beat so his coverage is not missed.
PRIORITY_QUERIES = ["Gerard Filitti"]

# ---------------------------------------------------------------------------
# Beat sections. The curator tags each story with one; the sectioned layout groups
# by these, in this order. Keep the enum values in sync with SCHEMA below.
# ---------------------------------------------------------------------------
SECTIONS = [
    ("Courts",   "COURTS &amp; THE CONSTITUTION"),
    ("Lawfare",  "LAWFARE &amp; THE DOJ"),
    ("NewYork",  "NEW YORK"),
    ("Mamdani",  "ZOHRAN MAMDANI"),
    ("DSA",      "DEMOCRATIC SOCIALISTS OF AMERICA"),
    ("Rights",   "CIVIL RIGHTS &amp; FREE SPEECH"),
    ("Security", "NATIONAL SECURITY &amp; FOREIGN POLICY"),
]
SECTION_ORDER = [k for k, _ in SECTIONS]
SECTION_LABELS = dict(SECTIONS)
DEFAULT_SECTION = "Courts"

# Topical Bing News searches, grouped by beat. Broad on purpose — Claude does the fine
# filtering. Deliberately no Iran / Israel / Gaza / antisemitism queries.
QUERIES = [
    # --- Courts & the Constitution ---
    "Supreme Court ruling",
    "Supreme Court decision",
    "SCOTUS opinion OR dissent",
    "Supreme Court oral argument",
    "federal appeals court ruling",
    "circuit court ruling",
    "constitutional challenge lawsuit",
    "nationwide injunction",
    "federal judge blocks OR strikes down",
    "First Amendment ruling",
    "Second Amendment ruling",
    "religious liberty court ruling",
    "eminent domain OR takings ruling",
    "voting rights court ruling",
    "election law lawsuit",
    "redistricting OR gerrymander ruling",
    "administrative law ruling",
    "executive power lawsuit",
    # --- Lawfare & the DOJ ---
    "Justice Department indictment",
    "federal indictment charged",
    "grand jury indicts",
    "public official indicted OR convicted OR sentenced",
    "corruption charges trial",
    "RICO indictment",
    "special counsel investigation",
    "high-profile trial verdict",
    "attorney general lawsuit",
    "prosecutors charge",
    "bribery OR fraud indictment",
    # --- New York (general; Mamdani & DSA have their own blocks below) ---
    "Kathy Hochul",
    "New York City mayor",
    "New York City Council",
    "NYPD policy OR lawsuit",
    "New York state legislature Albany",
    "New York City politics",
    # --- Zohran Mamdani ---
    "Zohran Mamdani",
    "Mayor Mamdani",
    "Mamdani mayor New York",
    "Mamdani administration OR policy OR appointment",
    "Mamdani campaign OR agenda",
    # --- Democratic Socialists of America ---
    "Democratic Socialists of America",
    "DSA endorsement OR candidate",
    "Democratic Socialists election",
    "DSA socialist elected official",
    "New York Democratic Socialists",
    # --- Civil Rights & Free Speech ---
    "affirmative action ruling OR lawsuit",
    "DEI lawsuit OR ban",
    "Students for Fair Admissions",
    "campus free speech",
    "First Amendment lawsuit",
    "civil rights lawsuit",
    "discrimination lawsuit ruling",
    "censorship lawsuit",
    "Title VI OR Title IX enforcement",
    # --- National Security & Foreign Policy (Iran / Middle East now INCLUDED) ---
    "national security prosecution",
    "domestic terrorism arrest OR plot",
    "China espionage OR spy charged",
    "Russia sanctions OR influence operation",
    "foreign influence operation indictment",
    "cartel designated terrorist organization",
    "border security policy",
    "cyberattack critical infrastructure",
    "export control violation charged",
    "Iran nuclear talks OR deal",
    "Iran sanctions OR strike",
    "Israel military strike OR operation",
    "Middle East ceasefire OR conflict",
    "Hezbollah OR Hamas OR Houthi",
    "US Middle East policy OR diplomacy",
    "Gulf states OR Saudi Arabia diplomacy",
]

# Direct beat feeds. High-signal legal/political outlets and primary sources. These
# carry off-topic content too, so items from them pass through RELEVANCE_KW before they
# become candidates. All verified live 2026-07.
DIRECT_FEEDS = [
    "https://www.justice.gov/news/rss?m=1",      # DOJ press releases (primary source)
    "https://www.scotusblog.com/feed/",          # SCOTUSblog (Court coverage)
    "https://www.courthousenews.com/feed/",      # Courthouse News (dockets, rulings)
    "https://reason.com/volokh/feed/",           # The Volokh Conspiracy (con-law)
    "https://electionlawblog.org/?feed=rss2",    # Election Law Blog (Hasen)
    "https://www.justsecurity.org/feed/",        # Just Security (nat-sec law)
    "https://www.thecity.nyc/feed/",             # THE CITY (NYC investigative)
    "https://gothamist.com/feed",                # Gothamist (NYC news)
    "https://nypost.com/metro/feed/",            # NY Post Metro (NYC)
    "https://thehill.com/homenews/feed/",        # The Hill (DC politics)
    "https://www.nationalreview.com/feed/",      # National Review (law & politics)
    "https://reason.com/feed/",                  # Reason (law & liberty)
]

# An item from a broad DIRECT_FEED is kept only if its headline matches one of these
# (Bing QUERIES are already topical, so they skip this filter). Tune freely.
RELEVANCE_KW = [
    # courts / law
    "supreme court", "scotus", "justices", "appeals court", "circuit court",
    "federal court", "district court", "ruling", "rules", "ruled", "opinion",
    "dissent", "injunction", "lawsuit", "sued", "sues", "court", "judge",
    "constitution", "constitutional", "amendment", "docket", "appeal", "petition",
    # lawfare / doj
    "indict", "grand jury", "prosecut", "doj", "justice department", "charged",
    "convicted", "sentenced", "guilty", "plea", "trial", "verdict", "rico",
    "special counsel", "subpoena", "attorney general", "bribery", "fraud",
    "corruption", "racketeering",
    # new york politics
    "mamdani", "hochul", "nypd", "city council", "city hall", "albany", "cuomo",
    "mayor adams", "state senate", "assembly", "socialist", "dsa",
    # civil rights / speech
    "affirmative action", "dei", "diversity equity", "discrimination", "civil rights",
    "first amendment", "free speech", "censor", "title vi", "title ix",
    "students for fair admissions", "equal protection",
    # national security & foreign policy (Iran / Middle East included)
    "national security", "terror", "espionage", "spy", "sanctions", "fbi",
    "cartel", "border", "cyberattack", "foreign influence", "disinformation",
    "export control", "treason", "smuggling", "extradit",
    "iran", "iranian", "tehran", "israel", "israeli", "gaza", "hamas", "hezbollah",
    "houthi", "middle east", "nuclear", "pentagon", "state department", "foreign policy",
    "saudi", "gulf", "airstrike", "ceasefire",
]

# Anti-Jewish-HATE incident markers only. These belong to the sibling site
# (jewhatredtoday.com); dropping them here avoids duplicating that beat. Israel, Iran,
# and Middle-East GEOPOLITICS are intentionally NOT on this list - they are in scope as
# national-security / foreign-policy stories. (To split them back out, re-add
# "israel", "iran", "gaza", etc.)
EXCLUDE_KW = [
    "antisemit", "anti-semit", "jew-hat", "jew hat", "jew hatred", "swastika",
    "synagogue", "holocaust denial", "jewish cemetery", "kosher",
]

# Hard kill list for specific stories that defeat the age gate: aggregators (Yahoo
# especially) sometimes re-publish a months-old article under a fresh date, so its
# "true" publish date looks current. Case-insensitive substrings, matched against both
# the headline and the link (Bing redirect URLs keep the target slug readable). Prune
# entries once the re-served copies stop circulating.
BLOCKED_STORIES = [
    # June 2025 US strike on Iran's nuclear sites, re-served by Yahoo dated Aug 2026:
    "us-obliterates-iranian-main-nuclear",   # Yahoo URL slug
    "132652213",                             # Yahoo article id
    "obliterates iranian main nuclear",      # headline of the re-served copy
]

SYSTEM = """\
You are the editor of "American Law & Policy", a no-frills news wire that tracks the \
law, the courts, and politics as covered by legal analyst Gerard Filitti. You are given \
a numbered list of recent candidate headlines. Select the ones that fit the beat, tag \
each with a section, rank them, and pick ONE for siren treatment.

TOP PRIORITY - GERARD FILITTI:
- Some candidates are tagged [FILITTI] because a search for "Gerard Filitti" returned \
them; he may be a quoted legal source even when his name is not in the headline. If a \
[FILITTI] story is on this publication's beat (courts, a prosecution, a constitutional \
or civil-rights matter, New York politics, or national security), you MUST include it \
(the SINGLE best version of that event, not every outlet's copy), rank it at the very \
top, and prefer the most significant such story for the siren. IGNORE [FILITTI] items \
that are clearly off-beat, and IGNORE any that fall under the hard exclusion below.

THE BEAT - seven sections. Tag every selected story with exactly one:
- "Courts"   = Supreme Court and appellate decisions, dissents, oral arguments, \
constitutional doctrine, election/redistricting law, takings/eminent domain, religious \
liberty, gun rights, executive-power and separation-of-powers fights, major injunctions.
- "Lawfare"  = federal and state indictments, prosecutions, grand juries, sentencings, \
pleas, verdicts, corruption/bribery/fraud/RICO cases, special-counsel matters, \
attorney-general actions, high-profile criminal trials, rule-of-law stories.
- "NewYork"  = New York City and State politics and governance NOT primarily about \
Mamdani or the DSA: Hochul, the City Council, City Hall, the NYPD, Albany, other local \
officials, agencies, and elections.
- "Mamdani"  = Zohran Mamdani specifically - his mayoralty and tenure, official actions, \
appointments, policy agenda, campaign, budget and legislative fights, and any coverage \
centered on him personally.
- "DSA"      = the Democratic Socialists of America as an organization and movement - \
its national and local chapters, endorsements, candidates and elected members (other \
than Mamdani himself), platform and resolutions, internal politics, and socialist-left \
electoral activity anywhere in the country.
- "Rights"   = civil rights and free speech: affirmative action, DEI, Students for Fair \
Admissions, First Amendment and campus-speech disputes, censorship, discrimination \
suits, Title VI / Title IX enforcement, equal protection.
- "Security"  = national security and foreign policy: domestic terrorism, China, \
Russia, cartels, the border, foreign-influence and disinformation operations, \
espionage, export-control and cyber cases, AND Middle-East and Iran geopolitics - \
Iranian nuclear diplomacy, strikes and sanctions, regional security, hostage and \
ceasefire diplomacy, Gulf-state relations, and Israel as a foreign-policy and military \
actor.

When a story could fit two sections, pick the one that best captures WHY it matters. \
Specific routing: a story primarily about Mamdani goes in "Mamdani", not "NewYork", even \
when it also touches city government. A story about the DSA organization or its other \
candidates/members goes in "DSA". When a story involves BOTH Mamdani and the DSA, tag it \
"Mamdani" if he is the primary subject, otherwise "DSA". A New York mayor's indictment is \
"Lawfare" if the story is the prosecution; use judgment.

HARD EXCLUSION (never include - these belong to the sibling site or are out of lane):
- Antisemitism and anti-Jewish hate INCIDENTS: attacks, assaults, vandalism, \
harassment, threats, or plots targeting Jews or Jewish institutions, and Holocaust \
denial. A separate site covers this beat; keep it there to avoid duplication. NOTE \
CAREFULLY: this is about anti-Jewish HATE, not about Israel. A story on Israeli foreign \
policy, an Israeli or Iranian military strike, Iran nuclear diplomacy, sanctions, or \
Middle-East security IS in scope under "Security". Only genuine hate-of-Jews incidents \
are excluded.
- Pure business, markets, sports, weather, celebrity, and lifestyle news with no legal, \
constitutional, political-governance, or national-security angle.
- Opinion, analysis, and think-pieces with no specific development. Prefer hard news: a \
ruling handed down, a suit filed, an indictment returned, a bill passed, an official \
charged, a strike carried out, sanctions imposed.

DEDUPLICATE BY EVENT (important):
- Many outlets cover the SAME development with different headlines. Collapse all \
articles about one underlying event into a SINGLE best entry (clearest headline, most \
authoritative source) and drop the rest. A given Supreme Court decision, indictment, or \
election result must appear at most ONCE on the whole page. This applies to \
[FILITTI]-tagged items too: pick the single best version of an event, never several.

Rank the selected stories most-significant-first (national import, breaking-ness, scale, \
the prominence of who is involved, precedent-setting weight). Choose the single most \
significant/consequential/urgent story as the siren, and write a punchy, factual \
headline for it (it will be shown in ALL CAPS). Return indices that refer to the \
provided candidate list.

RECENCY: Each candidate shows its age (e.g., "2d ago"). Strongly prefer recent \
developments and rank fresher stories higher.

CURRENCY: This wire is for NEW developments, not fresh coverage of already-known events. \
The key test is the date of the DEVELOPMENT, not the date of the article. EXCLUDE an \
item - even when its listed age looks recent - if it merely recaps, revisits, or \
analyzes something that already happened more than about a week ago: anniversary or "on \
this day" pieces, "year in review" summaries, re-reports of old rulings, polls, or \
trials. IN SCOPE, by contrast, is a genuinely NEW step in an older matter reported now: \
an appeal filed, a ruling handed down, a new indictment, a plea, a verdict, a \
sentencing. When unsure whether the underlying development is recent, leave it out.

RE-DATED STORIES: Aggregators sometimes re-publish an old article under a fresh date, \
so a listed age can lie. If a headline reports as breaking a major event you know from \
your own knowledge happened well in the past (for example, the June 2025 US strikes on \
Iran's nuclear sites), it is a re-dated copy: EXCLUDE it no matter how recent its \
listed age looks, and never make it the siren.
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "siren_index": {
            "type": "integer",
            "description": "Index of the single most significant story (siren).",
        },
        "siren_headline": {
            "type": "string",
            "description": "Punchy, factual headline for the siren story (shown ALL CAPS).",
        },
        "siren_section": {
            "type": "string",
            "enum": SECTION_ORDER,
            "description": "Beat section of the siren story.",
        },
        "stories": {
            "type": "array",
            "description": "Remaining in-scope stories, ranked most significant first. Excludes the siren.",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer", "description": "Index into the candidate list."},
                    "section": {"type": "string", "enum": SECTION_ORDER},
                },
                "required": ["index", "section"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["siren_index", "siren_headline", "siren_section", "stories"],
    "additionalProperties": False,
}

# Keywords for the no-API fallback ranker (crude include gate).
INCLUDE_KW = [
    "supreme court", "scotus", "court", "ruling", "ruled", "opinion", "dissent",
    "judge", "lawsuit", "sued", "injunction", "constitution", "amendment",
    "indict", "prosecut", "charged", "convicted", "sentenced", "trial", "verdict",
    "doj", "justice department", "grand jury", "special counsel", "attorney general",
    "mamdani", "zohran", "democratic socialist", "dsa", "hochul", "nypd",
    "city council", "affirmative action", "dei",
    "first amendment", "free speech", "civil rights", "discrimination", "censor",
    "national security", "espionage", "cartel", "sanctions", "terror",
    "iran", "israel", "middle east", "nuclear", "hamas", "hezbollah", "airstrike",
]


# ---------------------------------------------------------------------------
# Gather
# ---------------------------------------------------------------------------

def _fetch(url):
    return feedparser.parse(url, agent=UA)


def _clean_title(raw):
    """News-RSS titles often look like 'Headline - Publisher'. Split off the source."""
    raw = html.unescape(raw or "").strip()
    source = ""
    if " - " in raw:
        head, tail = raw.rsplit(" - ", 1)
        # Treat the tail as the source only if it looks like a publisher name.
        if 0 < len(tail) <= 40 and "http" not in tail:
            raw, source = head.strip(), tail.strip()
    return raw, source


def _norm(title):
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _excluded(text):
    """True if the headline is off-limits (sibling-site or Middle-East topics)."""
    t = text.lower()
    return any(k in t for k in EXCLUDE_KW)


def _blocked(title, link):
    """True if the story is on the hard kill list (re-dated old news)."""
    raw = (title + " " + link).lower()
    # Also match punctuation-stripped text, so quote marks in a headline
    # ("US 'Obliterates' ...") can't dodge a phrase entry.
    return any(k in raw or k in _norm(raw) for k in BLOCKED_STORIES)


def _relevant(title):
    """Keep broad-outlet feed items only if the headline is on the law/politics beat."""
    t = title.lower()
    return any(k in t for k in RELEVANCE_KW)


# Coarse section guess for the fallback path and for priority items the model didn't
# tag. The LLM path assigns sections directly; this is only a backstop. Precedence is
# deliberate: New York politics first, then the more specific lanes, courts as default.
_SECTION_HINTS = [
    # Mamdani and DSA are checked FIRST so their stories are not swept into NewYork.
    ("Mamdani", ["mamdani", "zohran"]),
    ("DSA", ["democratic socialists", "democratic socialist", " dsa ", " dsa-",
             "dsa endorse", "socialist caucus", "socialists of america"]),
    ("NewYork", ["hochul", "nypd", "city council", "city hall", "albany",
                 "cuomo", "mayor adams", "state assembly", "state senate",
                 "new york city", "new york state"]),
    ("Security", ["national security", "espionage", "spy ", "spying", "sanctions",
                  "cartel", "border", "cyberattack", "foreign influence",
                  "disinformation", "export control", "treason", "smuggling",
                  "china", "russia", "counterintelligence", "terror", "iran",
                  "iranian", "tehran", "israel", "israeli", "gaza", "hamas",
                  "hezbollah", "houthi", "middle east", "nuclear", "pentagon",
                  "state department", "airstrike", "saudi", "gulf"]),
    ("Rights", ["affirmative action", "dei", "diversity equity", "students for fair",
                "first amendment", "free speech", "censor", "title vi", "title ix",
                "civil rights", "discrimination", "equal protection"]),
    ("Lawfare", ["indict", "grand jury", "prosecut", "doj", "justice department",
                 "charged", "convicted", "sentenced", "guilty", "plea deal", "trial",
                 "verdict", "rico", "special counsel", "subpoena", "bribery", "fraud",
                 "corruption", "racketeering"]),
    ("Courts", ["supreme court", "scotus", "justices", "appeals court", "circuit court",
                "federal court", "district court", "ruling", "opinion", "dissent",
                "injunction", "constitution", "amendment", "eminent domain", "takings",
                "redistricting", "gerrymander", "religious liberty"]),
]


def guess_section(candidate):
    text = (candidate["title"] + " " + candidate.get("source", "")).lower()
    for section, hints in _SECTION_HINTS:
        if any(h in text for h in hints):
            return section
    return DEFAULT_SECTION


def gather():
    seen_titles, seen_links = set(), set()
    candidates = []

    def bing_url(q):
        return ("https://www.bing.com/news/search?q="
                + urllib.parse.quote(q)
                + "&qft=interval%3d%22" + BING_FRESHNESS + "%22&format=rss&setmkt=en-US")

    # (url, is_priority, broad). Priority feeds first so their flag wins on de-dupe.
    # broad=True marks general outlet feeds whose items need the relevance filter.
    sources = [(bing_url('"' + q + '"'), True, False) for q in PRIORITY_QUERIES]
    sources += [(bing_url(q), False, False) for q in QUERIES]
    sources += [(f, False, True) for f in DIRECT_FEEDS]

    now = time.time()
    for url, is_priority, broad in sources:
        feed = _fetch(url)
        feed_title = (feed.feed.get("title") or "").strip() if broad else ""
        for e in feed.entries:
            link = getattr(e, "link", "").strip()
            title, source = _clean_title(getattr(e, "title", ""))
            if not link or not title:
                continue
            if not source:
                source = (getattr(e, "news_source", "") or "").strip()   # Bing publisher
            if not source:
                src = getattr(e, "source", None)
                source = getattr(src, "title", "") if src else ""
            if not source and broad:
                source = feed_title           # RSS titles lack the "- Publisher" suffix
            # Kill list: known re-dated old stories the age gate can't catch.
            if _blocked(title, link):
                continue
            # Guaranteed boundary: never carry sibling-site / Middle-East topics.
            if _excluded(title):
                continue
            # Broad outlet feeds carry off-topic content — keep only on-beat headlines.
            if broad and not _relevant(title):
                continue
            # Hard recency gate on the article's TRUE publish date (Bing reports it
            # accurately). Items with no parseable date are dropped, priority included,
            # since we can't verify how old they actually are.
            pub = getattr(e, "published_parsed", None)
            if pub is None:
                continue
            max_age = PRIORITY_MAX_AGE_DAYS if is_priority else MAX_AGE_DAYS
            if (now - calendar.timegm(pub)) > max_age * 86400:
                continue
            key = _norm(title)
            if not key or key in seen_titles or link in seen_links:
                continue
            seen_titles.add(key)
            seen_links.add(link)
            candidates.append({
                "title": title,
                "source": source or "News",
                "link": link,
                "published": pub,
                "priority": is_priority,
            })

    # Most recent first; items without a date sink to the bottom.
    candidates.sort(key=lambda c: c["published"] or (), reverse=True)
    capped = candidates[:MAX_CANDIDATES]
    # Never let the candidate cap drop a priority item.
    extra = [c for c in candidates[MAX_CANDIDATES:] if c.get("priority")]
    return capped + extra


# ---------------------------------------------------------------------------
# Curate
# ---------------------------------------------------------------------------

def curate_llm(candidates):
    import anthropic

    client = anthropic.Anthropic()
    now = time.time()
    def age_str(c):
        p = c.get("published")
        if not p:
            return "undated"
        days = (now - calendar.timegm(p)) / 86400
        return "today" if days < 1 else f"{days:.0f}d ago"

    listing = "\n".join(
        f"[{i}] {'[FILITTI] ' if c.get('priority') else ''}{c['title']} "
        f"({c['source']}, {age_str(c)})"
        for i, c in enumerate(candidates)
    )
    user = (
        "Here are the candidate headlines. Select and rank the in-scope stories, tag "
        "each with a section, and pick the siren.\n\n" + listing
    )

    with client.messages.stream(
        model=MODEL,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        msg = stream.get_final_message()

    if msg.stop_reason == "refusal":
        raise RuntimeError("Model declined the request (refusal).")

    text = next(b.text for b in msg.content if b.type == "text")
    data = json.loads(text)

    n = len(candidates)
    def ok(i):
        return isinstance(i, int) and 0 <= i < n

    siren_i = data["siren_index"]
    if not ok(siren_i):
        raise RuntimeError("Model returned an out-of-range siren index.")

    siren = dict(candidates[siren_i])
    siren["headline"] = (data.get("siren_headline") or siren["title"]).strip()
    siren["section"] = data.get("siren_section") or guess_section(siren)

    seen, stories = {siren_i}, []
    for item in data.get("stories", []):
        i = item.get("index")
        if ok(i) and i not in seen:
            seen.add(i)
            c = dict(candidates[i])
            sec = item.get("section")
            c["section"] = sec if sec in SECTION_LABELS else guess_section(c)
            stories.append(c)
    return siren, stories


def curate_fallback(candidates):
    """Keyword-only selection when no API key is available."""
    scored = []
    for c in candidates:
        t = c["title"].lower()
        if _excluded(t):
            continue
        if not any(k in t for k in INCLUDE_KW):
            continue
        scored.append(c)
    scored = scored[:70]
    if not scored:
        return None, []
    siren = dict(scored[0])
    siren["headline"] = siren["title"]
    siren["section"] = guess_section(siren)
    stories = []
    for c in scored[1:]:
        d = dict(c)
        d["section"] = guess_section(d)
        stories.append(d)
    return siren, stories


# ---------------------------------------------------------------------------
# Priority names (enforced deterministically, regardless of curation path)
# ---------------------------------------------------------------------------

def _is_priority(c, prio_links):
    return c["link"] in prio_links or any(n in c["title"].lower() for n in PRIORITY_NAMES)


def apply_priority(siren, stories, candidates):
    """Float the priority stories the curator KEPT to the top; optionally siren one.

    We deliberately do NOT force in priority items the curator dropped: a search for a
    person's name also returns off-beat pieces that merely quote them, and the curator
    (or, in the fallback, the keyword filter) is what decides relevance. This only
    re-ranks the on-beat priority stories that already made the cut.
    """
    prio_links = {c["link"] for c in candidates if c.get("priority")}

    pool = ([siren] if siren else []) + list(stories)
    kept_prio = [c for c in pool if _is_priority(c, prio_links)]
    if not kept_prio:
        return siren, stories

    others = [c for c in pool if not _is_priority(c, prio_links)]

    if PRIORITY_AS_SIREN:
        new_siren = kept_prio[0]
        if not new_siren.get("headline"):          # was a story, not the siren
            new_siren = dict(new_siren)
            new_siren["headline"] = new_siren["title"]
        rest = kept_prio[1:] + others
    else:
        new_siren = siren
        rest = kept_prio + [c for c in others if not (siren and c["link"] == siren["link"])]

    if new_siren and not new_siren.get("section"):
        new_siren["section"] = guess_section(new_siren)

    seen = {new_siren["link"]} if new_siren else set()
    deduped = []
    for c in rest:
        if c["link"] not in seen:
            seen.add(c["link"])
            if not c.get("section"):
                c["section"] = guess_section(c)
            deduped.append(c)
    return new_siren, deduped


# ---------------------------------------------------------------------------
# Render (Drudge aesthetic: single column, <font> tags, no CSS, no JS)
# ---------------------------------------------------------------------------

LINK_COLOR = "#0018a8"    # dark, high-contrast blue for headline links
SIREN_COLOR = "#cc0000"   # red siren
TEXT_COLOR = "#111111"    # near-black body text
META_COLOR = "#555555"    # source names (secondary)


def link(text, url, color=LINK_COLOR):
    # Inline color with !important so an embedding site's theme can't gray it out.
    return (f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener" '
            f'style="color:{color} !important;text-decoration:underline;">'
            f'{html.escape(text)}</a>')


def _masthead(stamp):
    return [
        '<font face="Georgia, Times New Roman, serif" size="7"><b>AMERICAN LAW &amp; POLICY</b></font>',
        "<br>",
        '<font face="Arial, Helvetica, sans-serif" size="1">'
        "THE COURTS, THE CONSTITUTION, LAWFARE, NEW YORK &amp; NATIONAL SECURITY</font>",
        "<br>",
        f'<font face="Arial, Helvetica, sans-serif" size="1">UPDATED {html.escape(stamp)}</font>',
        '<hr width="60%">',
    ]


def _siren_block(siren):
    if not siren:
        return []
    return [
        '<font face="Arial, Helvetica, sans-serif" size="5" color="#cc0000"><b>',
        "&#128680;&#128680;&#128680; "
        + link(siren["headline"].upper(), siren["link"], SIREN_COLOR)
        + " &#128680;&#128680;&#128680;",
        "</b></font>",
        "<br>",
        f'<font face="Arial, Helvetica, sans-serif" size="1">'
        f'<span style="color:{META_COLOR};">{html.escape(siren["source"])}</span></font>',
        '<hr width="60%">',
    ]


def _heading(text):
    return [
        f'<font face="Arial, Helvetica, sans-serif" size="3"><b>{text}</b></font>',
        '<hr width="40%">',
    ]


def _story_table(stories):
    out = ['<table width="100%" style="max-width:640px" border="0" cellpadding="0" '
           'cellspacing="0"><tr><td align="left">',
           '<font face="Georgia, Times New Roman, serif" size="4">']
    for s in stories:
        out.append(link(s["title"], s["link"])
                   + f' <font size="1"><span style="color:{META_COLOR};">'
                   f'({html.escape(s["source"])})</span></font>')
        out.append("<br><br>")
    out += ["</font>", "</td></tr></table>"]
    return out


def _footer():
    return [
        '<hr width="60%">',
        '<font face="Arial, Helvetica, sans-serif" size="1" color="#777777">'
        "Automated headline aggregation. Links open at their original publishers.</font>",
        "<br><br>",
    ]


# Wrap everything so text without its own color stays dark inside a host page's theme.
WRAP_OPEN = f'<div style="color:{TEXT_COLOR};">'
WRAP_CLOSE = "</div>"


def _content(siren, stories, stamp):
    """Flat single-column layout (ranked, no sections)."""
    lines = [WRAP_OPEN, "<center>"] + _masthead(stamp) + _siren_block(siren) + _story_table(stories)
    lines += _footer() + ["</center>", WRAP_CLOSE]
    return "\n".join(lines)


def _content_sections(siren, stories, stamp):
    """Beat-sectioned layout (Courts / Lawfare / New York / Rights / Security)."""
    lines = [WRAP_OPEN, "<center>"] + _masthead(stamp) + _siren_block(siren)
    for key in SECTION_ORDER:
        group = [s for s in stories if s.get("section", DEFAULT_SECTION) == key]
        if group:
            lines += _heading(SECTION_LABELS[key]) + _story_table(group)
    lines += _footer() + ["</center>", WRAP_CLOSE]
    return "\n".join(lines)


def _wrap_full(content):
    return "\n".join([
        "<html>", "<head>", '<meta charset="utf-8">',
        "<title>AMERICAN LAW &amp; POLICY</title>",
        # Machine-readable build time (Unix epoch). The deploy workflow's freshness
        # guard reads this to decide whether an hourly probe should trigger a rebuild.
        f"<!-- build_epoch={int(time.time())} -->",
        # Classic Drudge auto-refresh (plain HTML, no JS): reload every 10 minutes.
        '<meta http-equiv="refresh" content="600">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "</head>",
        '<body bgcolor="#ffffff" text="#000000" link="#0000cc" vlink="#551a8b">',
        content,
        # Lets an embedding page auto-size its iframe to this content. Harmless when
        # the page is viewed directly (it just posts to a parent that isn't listening).
        '<script>(function(){function h(){try{parent.postMessage('
        '{alp:1,h:document.documentElement.scrollHeight},"*");}catch(e){}}'
        'window.addEventListener("load",h);window.addEventListener("resize",h);'
        'setInterval(h,1500);})();</script>',
        "</body>", "</html>",
    ])


def _wrap_embed(content, stamp):
    return (f"<!-- American Law & Policy - generated {stamp} -->\n"
            f"<!-- build_epoch={int(time.time())} -->\n" + content)


def render_full(siren, stories, stamp):
    return _wrap_full(_content(siren, stories, stamp))


def render_embed(siren, stories, stamp):
    return _wrap_embed(_content(siren, stories, stamp), stamp)


def render_full_sections(siren, stories, stamp):
    return _wrap_full(_content_sections(siren, stories, stamp))


def render_embed_sections(siren, stories, stamp):
    return _wrap_embed(_content_sections(siren, stories, stamp), stamp)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    candidates = gather()
    print(f"Gathered {len(candidates)} unique candidates.", file=sys.stderr)
    if not candidates:
        print("No candidates fetched; aborting.", file=sys.stderr)
        sys.exit(1)

    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            siren, stories = curate_llm(candidates)
            print(f"LLM selected siren + {len(stories)} stories.", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001 — keep the page building
            print(f"LLM curation failed ({exc}); using keyword fallback.", file=sys.stderr)
            siren, stories = curate_fallback(candidates)
    else:
        print("No ANTHROPIC_API_KEY; using keyword fallback.", file=sys.stderr)
        siren, stories = curate_fallback(candidates)

    # Enforce priority names (e.g., Gerard Filitti) regardless of the curation path.
    siren, stories = apply_priority(siren, stories, candidates)

    if not siren:
        print("Nothing in scope after curation; aborting.", file=sys.stderr)
        sys.exit(1)

    stamp = datetime.now(ZoneInfo("America/New_York")).strftime("%a %b %-d, %Y %-I:%M %p ET")
    out_dir = os.path.dirname(OUTPUT_PATH) or "."
    os.makedirs(out_dir, exist_ok=True)

    outputs = {
        OUTPUT_PATH: render_full(siren, stories, stamp),                                   # flat, full page
        os.path.join(out_dir, "embed.html"): render_embed(siren, stories, stamp),          # flat fragment
        os.path.join(out_dir, "index_sections.html"): render_full_sections(siren, stories, stamp),   # sectioned, full
        os.path.join(out_dir, "embed_sections.html"): render_embed_sections(siren, stories, stamp),  # sectioned fragment
    }
    for path, content in outputs.items():
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)

    by_sec = {k: sum(1 for s in stories if s.get("section", DEFAULT_SECTION) == k) for k in SECTION_ORDER}
    tally = " / ".join(f"{k}:{by_sec[k]}" for k in SECTION_ORDER)
    print(f"Wrote {len(outputs)} files: {len(stories) + 1} stories (siren + {len(stories)}). "
          f"Sections — {tally}.", file=sys.stderr)


if __name__ == "__main__":
    main()
