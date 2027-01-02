#!/usr/bin/env python3
"""Fetch every source, keep the good news, write the site's data and RSS feeds.
Standard library only. Usage: python build.py [output folder]"""
import collections, concurrent.futures as cf, datetime as dt, email.utils, gzip, hashlib, html, json, os, re, shutil, sys
import urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from goodnews import GIVING, JUNK, glow, ONLY, PROMO, gentle_bond, grim, is_animal, judge, mild, topic_of, warm_animal
import ufo

ROOT = Path(__file__).parent
LAST = ROOT / ".cache" / "last.json"
MAX_AGE_DAYS, UFO_AGE_DAYS, PER_SOURCE = 10, 21, 30
TOPIC_NAMES = {"people": "People", "ai": "AI", "science": "Science", "health": "Health", "animals": "Animals", "planet": "Nature", "space": "Space",
               "culture": "Arts & Music", "sports": "Sports", "ufo": "UFOs and paranormal", "other": "Other"}
NOW = dt.datetime.now(dt.timezone.utc)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; feed-reader)",
                                               "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=15) as r:
        raw = r.read(25_000_000)
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw

MAIN = ["people", "animals", "science", "health"]
def main_topics(ranked, items, n=4):
    """The topic buttons shown on the front page: what readers tap and read most, if it has enough stories today."""
    have = lambda t: sum(1 for r in items if r.get("v") == ("open" if t == "ufo" else "good") and not r.get("m") and (r.get("topic") == t or t == "animals" and r.get("a")))
    good = [t for t in dict.fromkeys(ranked) if t in TOPIC_NAMES and t != "other" and have(t) >= 5]
    return (good + [t for t in MAIN if t not in good])[:n]

def ranked():
    """What readers like, from our own counter: the order of topics, and a small lift for some stories. Without it, the usual order stands."""
    try:
        x = json.loads(get("https://go.andnowgoodnews.com/popular"))
        return [t for t in x["topics"] if isinstance(t, str)], x.get("lift") or {}
    except Exception as e:
        print(f"No word on what readers like, using the usual order: {type(e).__name__}")
        return [], {}

def lifted(rows, lift):
    """Stories several readers liked or opened move up a little, never by more than about a day's worth of freshness."""
    for r in rows:
        n = lift.get(r["id"])
        if r["v"] == "good" and isinstance(n, (int, float)) and n > 0:
            r["r"] = round(r["r"] + min(n, .3), 2)

def clean(s):
    s = re.sub(r"<[^>]+>", " ", html.unescape((s or "").replace("and#039;", "'")))
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def when(s):
    s = (s or "").strip()
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (ValueError, TypeError):
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d.astimezone(dt.timezone.utc) if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)

def parse(raw):
    if b"<!ENTITY" in raw[:4000]:
        raise ValueError("feed declares entities")
    out = []
    for node in ET.fromstring(raw.strip()).iter():
        if node.tag.split("}")[-1] not in ("item", "entry"):
            continue
        f, link, home, media = {}, "", "", ""
        for c in node:
            k = c.tag.split("}")[-1]
            if k == "link":
                if c.get("href"):
                    if c.get("rel", "alternate") == "alternate" or not link:
                        link = c.get("href")
                elif c.text:
                    link = c.text.strip()
            else:
                media = media or (c.get("url") or "" if k == "enclosure" else "")
                home = home or (c.get("url") or "" if k == "source" else "")
                f.setdefault(k, "".join(c.itertext()))
        date = when(f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date"))
        out.append({"title": clean(f.get("title")), "link": link if link.startswith("http") else media, "date": date,
                    "pub": clean(f.get("source")), "by": clean(f.get("creator")), "home": home, "summary": clean(f.get("description") or f.get("summary") or f.get("encoded"))})
    return out

BLOCKED = [b.lower() for b in json.loads((ROOT / "blocked.json").read_text())["blocked"] if b.strip()]      # stories a publisher asked us to remove

def parse_page(raw, url):
    """For publishers with no feed: a list page whose story links sit in <h3> and carry the date, as in /blog/2026-12-02/name."""
    found = re.findall(r'<h3[^>]*>\s*<a[^>]+href="([^"]*/(\d{4}-\d\d-\d\d)/[^"]+)"[^>]*>(.*?)</a>', raw.decode("utf-8", "replace"), re.S)
    return [{"title": clean(t), "link": urllib.parse.urljoin(url, u), "date": when(d + "T12:00:00Z"), "pub": "", "by": "", "home": "", "summary": ""} for u, d, t in found]

def in_topic(row, topic):
    """Animal stories are found under Animals and also under the section they came from."""
    return row["topic"] == topic or topic == "animals" and bool(row.get("a"))

def load_sources():
    src = json.loads((ROOT / "sources.json").read_text())["sources"]
    people = json.loads((ROOT / "people.json").read_text())["people"]
    for p in people:
        p["rx"] = re.compile(r"\b(" + "|".join(map(re.escape, p["match"])) + r")\b", re.I)
    return src, people

def welcome(src):
    """Is the sentence that lets us link to this publisher still in its terms? Only a page that was read, and lacks it, counts as no."""
    if not src.get("terms"):
        return True
    try:
        page = clean(re.sub(r"(?s)<(script|style).*?</\1>", " ", get(src["terms"]["url"]).decode("utf8", "replace")))
    except Exception:
        return True
    return src["terms"]["says"].lower() in page.lower() or len(page) < 1200 or not re.search(r"\bterms\b|guidelines|republi|copyright", page, re.I)

def fetch(src):
    try:
        if not welcome(src):
            print(f"::warning::{src['name']} is paused: its terms no longer say \"{src['terms']['says']}\". Read {src['terms']['url']}")
            return src, [], "paused", "its terms changed"
        if src.get("feeds"):        # several feeds of one kind, such as every team's own news
            items, bad = [], []
            for name, url in src["feeds"].items():
                try:
                    items += [{**i, "pub": src.get("pub") or name} for i in parse(get(url))]
                except Exception as e:
                    bad.append(f"{name} ({type(e).__name__} {e})"[:70])
            if bad:
                print(f"{src['name']}: {len(bad)} of {len(src['feeds'])} did not answer: " + "; ".join(bad))
        else:
            items = parse_page(get(src["page"]), src["page"]) if src.get("page") else parse(get(src["url"]))
        return (src, items, "direct", "") if items else (src, [], "failed", "feed was empty")
    except Exception as e:
        return src, [], "failed", f"{type(e).__name__}: {e}"[:120]

def picked():
    """Stories chosen by hand in picks.json, one small source per topic."""
    by = {}
    for p in json.loads((ROOT / "picks.json").read_text())["picks"]:
        if (NOW - when(p.get("shown") or p["date"])).days < MAX_AGE_DAYS:
            by.setdefault(p["topic"], []).append({"title": p["title"], "link": p["link"], "summary": p["summary"], "pub": p["pub"], "home": "", "date": when(p["date"]), "shown": p.get("shown"), "web": p.get("web_only")})
    return [({"id": "picked-" + t, "name": f"Picked by Greg: {TOPIC_NAMES[t]}", "group": "Good-news publishers", "trust": 2, "topic": t, "picked": True, "days": 60}, items, "direct", "") for t, items in by.items()]

def remember(results):
    """Where a source failed this time, use what it gave last time. Old stories still expire by age."""
    try:
        last = json.loads(LAST.read_text())
    except (OSError, ValueError):
        last = {}
    out = []
    for src, items, how, err in results:
        if items and src.get("keep"):       # busy feeds drop a story within hours, so hold on to the ones already found
            have = {i["link"] for i in items}
            items = items + [{**i, "date": when(i["date"])} for i in last.get(src["id"], []) if i["link"] not in have and (not src.get("feeds") or i.get("pub") in src["feeds"])]   # a station taken off the list goes at once
        if items:
            last[src["id"]] = [{**i, "date": i["date"].isoformat() if i["date"] else None} for i in (items if src.get("feeds") else items[:100]) if i["date"] and (not src.get("feeds") or ONLY[src["only"]].search(i["title"]))]
        elif how == "paused":
            last.pop(src["id"], None)
        elif last.get(src["id"]):
            items, how = [{**i, "date": when(i["date"])} for i in last[src["id"]]], "remembered"
        out.append((src, items, how, err))
    LAST.parent.mkdir(exist_ok=True)
    LAST.write_text(json.dumps(last))
    return out

STOP = set("a an the of to in on for and or with is are was at by from as it its this that how why what new after".split())
def words(title):
    return frozenset(w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in STOP)

# Lines about the publisher, not the story.
PLUG = re.compile(r"https?://|metatrends 10|summary (here|of this episode)|can['’]t finish the episode|contribute to|become an? [\w ]{0,30}member\b|\bmatter to you\?|as little as \$|subscribe|sign up (for|to)|our newsletter|fact-checked, and edited|never generated by AI|don['’]t miss a story|follow us on|support our (work|journalism)|click here|all rights reserved|\bad choices\b|^a video showing", re.I)
ABBR = re.compile(r"(\b(Dr|Mr|Mrs|Ms|St|Prof|Jr|Sr|vs|No|Inc|Co|Gov|Sen|Rep|Gen|Lt|Mt|Jan|Feb|Aug|Sept|Oct|Nov|Dec|approx|e\.g|i\.e)|\b[A-Z])\.$")
def sentences(s):
    out = []
    for part in re.split(r"(?:(?<=[.!?…])|(?<=[.!?…][\"”’)]))\s+(?=[A-Z0-9\"“‘(])", s):
        if out and ABBR.search(out[-1]):
            out[-1] += " " + part
        else:
            out.append(part)
    return out

# A sentence that leans on the one before it, so it cannot open an extract.
LEANS = re.compile(r"^[\"“‘]?(he|she|they|it|his|her|their|its|this|that|these|those|but|and|so|yet|however|instead|then|now|each|both|there)\b", re.I)
# Who wrote it and when, run together with the first sentence.
BYLINE = re.compile(r"^\s*(?:by the optimist daily editorial team|episode description:|written by .{5,200}?(?=earth planning date))\s*", re.I)
PLANNED = re.compile(r"^\s*earth planning date:?\s*(?:\w+day,?\s*)?\w+\.? \d{1,2},? \d{4}\s*", re.I)

def shorten(s, most=280, gentle=False):
    """Whole sentences, up to about three lines. Only a very long first sentence is cut.
    gentle leaves out sentences that are grim by themselves. If nothing is left, the headline stands alone."""
    s = PLANNED.sub("", BYLINE.sub("", s))
    parts = [p for p in sentences(s) if not PLUG.search(p)]
    if len(parts) > 1 and not re.search(r"[.!?][\"”’)]*$", parts[-1].replace("...", "…")):
        parts.pop()             # the feed stopped partway through this one
    if gentle and any(grim(p) for p in parts[:4]):
        whole, parts = parts, []
        for i, p in enumerate(whole[:6]):
            follows = i and parts and parts[-1] is whole[i - 1]
            if not grim(p) and (follows or not i or not LEANS.search(p)):
                parts.append(p)
    text = ""
    for p in parts:
        if text and len(text) + len(p) >= most:
            break
        text = (text + " " + p).strip()
    return text if len(text) <= most + 60 else text[:most].rsplit(" ", 1)[0].rstrip(",.;:") + "…"

SHOWN = 160     # the most of a publisher's own words that the page ever shows under a headline
def shown(src, s):
    """One short sentence, and nothing at all from publishers whose rules say their text may not be changed."""
    if src.get("picked") or not s:
        return s                # hand-picked stories carry our own words
    if src.get("headline_only"):
        return ""
    s = sentences(s)[0]
    return s if len(s) <= SHOWN else s[:SHOWN - 1].rsplit(" ", 1)[0].rstrip(",.;:—–- ") + "…"

def trim(summary):
    """Drop the publisher's sign-off at the end."""
    return re.sub(r"\s*(The post .* (appeared first|first appeared) on .*|Read more\.*|Continue reading.*|\[(…|\.\.\.|&#8230;)\])\s*$", "", summary)

def plain_link(u):
    """Drop tracking codes and unfilled newsletter placeholders from an address."""
    if "?" not in u:
        return u
    base, _, query = u.partition("?")
    query, hash_, frag = query.partition("#")
    keep = [q for q in query.split("&") if q and not re.match(r"(utm_\w+|at_\w+|adt_\w+|mc_\w+|fbclid|gclid|source)=", q, re.I) and "{" not in q and "%7B" not in q]
    return base + ("?" + "&".join(keep) if keep else "") + hash_ + frag

def tidy(src, it):
    title, summary, pub = re.sub(r"\s*\|\s*(EP ?)?#\d+$", "", it["title"]), it["summary"], it["pub"]
    if pub and title.endswith(" - " + pub):
        title = title[: -len(pub) - 3].strip()
    if src["id"] == "hn":
        summary = ""            # Hacker News puts links there, not a summary
    if summary.lower().startswith(title.lower()):
        summary = summary[len(title):].strip(" -:|")
    if re.match(r"https?:", pub):
        pub = ""                # some feeds put a picture's address where the publisher goes
    summary = trim(summary)
    summary = shorten(summary)
    if pub == "YouTube" and "newsnationnow.com" in it.get("home", ""):
        pub = "NewsNation"
    pub = re.sub(r" - (Breaking|Latest) News.*", "", pub)
    return title, summary, pub or src.get("pub") or src["name"]

def same_story(w, o):
    small = min(len(w), len(o))
    return small > 2 and len(w & o) >= (0.7 if small < 8 else 0.55) * small

ADS = json.loads((ROOT / "ads.json").read_text())
def ad_level(link):
    """0 for a clean page, 2 for one crowded with ads, 1 for everything between."""
    host = urllib.parse.urlparse(link).netloc.lower()
    on = lambda sites: any(host == s or host.endswith("." + s) for s in sites)
    return 0 if on(ADS["clean"]) else 2 if on(ADS["heavy"]) else 1

def names(title):
    """Words that look like names: a capital inside the word anywhere, or a capital at the start of any word but the first."""
    t = re.findall(r"[A-Za-z0-9]+", title)
    return {w.lower() for k, w in enumerate(t) if re.search(r"[A-Z]", w[1:]) or k and w[0].isupper()}
def same_event(a, b):
    """Two reports of one event in different words, such as three outlets on one rocket landing."""
    both = words(a["t"]) & words(b["t"])
    return len(both) > 3 and len(both) >= .5 * min(len(words(a["t"])), len(words(b["t"]))) and bool(both & names(a["t"]) & names(b["t"])) and abs((when(a["d"]) - when(b["d"])).days) < 4

WIRE = re.compile(r"\bspecial to\b|\bassociated press\b|\breuters\b|\bagence france|\bAFP\b|\b(CBS|ABC|NBC|CNN|FOX) ?(News|Newswire|Wire)?\b(?! ?\d)", re.I)

def rank(row):
    """How prominent a story should be, before its age is counted."""
    return round(row.pop("_score") + 0.35 * min(len(row["also"]), 4) + (0.1 if row["s"] else 0) + (.15, 0, -.2)[ad_level(row["u"])], 2)

def scored(asks, no_ai, scorer):
    """The AI model reads a headline only if its publisher allows that; the word rules judge the rest."""
    byrule = lambda a: (lambda v, s, w: (v, 2.2 * min(max(s, 0), 6) / 6, w))(*judge(*a))
    if not scorer: return [byrule(a) for a in asks]
    read = iter(scorer([a for a, no in zip(asks, no_ai) if not no]))
    return [byrule(a) if no else next(read) for a, no in zip(asks, no_ai)]

def collect(results, people=(), scorer=None):
    """Merge repeats, judge what is left. scorer(list of (title, summary, trust)) returns judge()-style tuples."""
    kept, held, status, seen, rows, counts = [], [], [], [], [], {}
    # UFO outlets go first, so their own report is the one kept when others repeat it.
    order = [r[0]["id"] for r in results]
    for src, items, how, err in sorted(results, key=lambda r: ("all", "about", "title", "search").index(r[0]["ufo"]) if r[0].get("ufo") else 9):
        counts[src["id"]] = n = {"good": 0, "neutral": 0, "bad": 0}
        per = collections.Counter()
        is_ufo = src.get("ufo")
        for it in items[:9999 if src.get("feeds") else 100 if src.get("people") or is_ufo or src.get("only") else PER_SOURCE]:
            if not it["title"] or not re.match(r"https?://", it["link"]) or any(b in it["link"].lower() for b in BLOCKED):
                continue
            date = min(it["date"], NOW) if it["date"] else NOW
            if (NOW - date).days >= (UFO_AGE_DAYS if is_ufo else src.get("days", MAX_AGE_DAYS)):
                continue
            title, summary, pub = tidy(src, it)
            if len(title.split()) < 3 or '/' in title.split()[0] or (src.get("ufo") != "all" and JUNK.search(title)):
                continue
            if src.get("skip") and re.search(src["skip"], title, re.I):
                continue
            if WIRE.search(it.get("by") or ""):
                continue            # a news agency's story, which this publisher cannot give us leave to use
            if src.get("byline"):       # these publishers ask that the writer be named, so no name means no story
                if not it.get("by") or it["by"].lower().startswith("guest"):
                    continue
                pub = f"{pub}, by {it['by']}"
            if src.get("only") and (not ONLY[src["only"]].search(title) or PROMO.search(title)):
                continue
            # A UFO story from any other source has to pass the same test, or it is dropped.
            is_ufo = src.get("ufo") or ("search" if ufo.ABOUT.search(title) else None)
            if is_ufo and not ufo.allowed(title, summary, ufo.host(it.get("home") or it["link"]), is_ufo):
                continue
            who = [p for p in src.get("people", []) if p["rx"].search(title)]
            if src.get("people"):
                if not who or per[who[0]["id"]] >= 20:
                    continue
                per[who[0]["id"]] += 1
            if src.get("feeds") and not src.get("pub"):
                per[pub] += 1
                if per[pub] > src.get("each", 2):
                    continue        # no team crowds out the rest
            w = words(title)
            twin = next((r for o, r in seen if same_story(w, o) or (is_ufo and r["topic"] == "ufo" and ufo.RELEASE.search(title) and ufo.RELEASE.search(r["t"])
                         and abs((when(r["d"]) - date).days) < 5)), None)
            cleaner = twin and not is_ufo and twin["topic"] != "ufo" and not twin["src"].startswith("picked-") and not (src.get("voice") or src.get("people")) and pub != twin["pub"] and ad_level(it["link"]) < ad_level(twin["u"])
            if twin and not cleaner:
                if pub != twin["pub"] and pub not in twin["also"]:
                    twin["also"].append(pub)
                continue
            row = {"id": hashlib.sha1(it["link"].encode()).hexdigest()[:10], "t": title, "s": summary, "u": plain_link(it["link"]), "_raw": it["summary"],
                   "d": date.strftime("%Y-%m-%dT%H:%M:%SZ"), "src": src["id"], "pub": pub,
                   "topic": "ufo" if is_ufo else topic_of(title, summary, who[0]["topic"] if who else src.get("topic")), "also": [], "_trust": src["trust"], "who": list(dict.fromkeys([p["id"] for p in people if p["rx"].search(title)] + src.get("who", [])))}
            if src.get("web_only") or it.get("web"):      # permission covers a website, not a newsletter or an outgoing feed
                row["w"] = 1
            if src.get("no_ai"):        # they asked for no AI, and a phone's reading voice may count as that
                row["q"] = 1
            if it.get("shown"):         # an older story picked by hand: ranked from the day it was picked, still dated truthfully
                row["n"] = it["shown"]
            if cleaner:         # the same story on a page with fewer ads: send readers there instead
                row["also"] = [p for p in dict.fromkeys(twin["also"] + [twin["pub"]]) if p != pub]
                row["who"] = list(dict.fromkeys(row["who"] + twin["who"]))
                twin.clear(); twin.update(row)
                continue
            seen.append((w, row))
            rows.append(row)
        if src.get("ufo") in ("all", "about", "title") and items and not any(r["src"] == src["id"] for r in rows):
            print(f"{src['name']}: nothing used. Newest items: " + "; ".join(f"{str(i['date'])[:10]} {i['title'][:70]} {i['link'][:40]}" for i in items[:3]))
        status.append({"id": src["id"], "name": src["name"], "group": src["group"], "how": how, "err": err})
    status.sort(key=lambda s: order.index(s["id"]))
    # UFO stories are not judged good or bad. Verdict "open" keeps them under their own button.
    for row in [r for r in rows if r["topic"] == "ufo"]:
        row.pop("_trust"); row.pop("_raw")
        row.update(v="open", why="", r=1.6)
        counts[row["src"]]["neutral"] += 1
        kept.append(row)
    rows = [r for r in rows if r["topic"] != "ufo"]
    kind = {r[0]["id"]: r[0] for r in results}
    asks = [(r["t"], r["s"], r.pop("_trust")) for r in rows]
    for row, (verdict, score, why) in zip(rows, scored(asks, [bool(kind[r["src"]].get("no_ai")) for r in rows], scorer)):
        counts[row["src"]][verdict] += 1
        if verdict == "neutral" and row["topic"] == "sports" and GIVING.search(row["t"]):
            verdict, score, why = "good", max(score, 1.9), "giving back"
        if verdict == "neutral" and row["topic"] not in ("sports", "ai") and warm_animal(row["t"]):
            verdict, score, why = "good", max(score, 1.6), "a warm animal story"
        if kind[row["src"]].get("picked"):
            verdict, score, why = "good", max(score, 2), "picked by Greg"
        if verdict == "neutral" and kind[row["src"]].get("voice"):
            verdict, score, why = "good", max(score, 1.2), "from someone you follow"
        if verdict == "neutral" and kind[row["src"]].get("mild_ok"):
            verdict, score, why = "good", max(score, 1.2), "interesting, not in All good news"
            row["m"] = 1
        if row["topic"] == "animals" or row["topic"] not in ("sports", "ai") and (kind[row["src"]].get("animals") or is_animal(row["t"])):
            row["a"] = 1        # also shown under Animals
            if verdict == "good" and gentle_bond(row["t"]):
                score += .3
        row.update(v=verdict, why=why, _score=score)
        row["r"] = rank(row)
        if ad_level(row["u"]) == 2:
            row["h"] = 1        # crowded with ads: the Sunday email looks elsewhere first
        raw = row.pop("_raw")
        if row["s"] and verdict != "bad":
            row["s"] = shorten(re.sub(r"^" + re.escape(row["t"]) + r"[\s\-:|]*", "", trim(raw)), gentle=True) if any(map(grim, sentences(row["s"]))) else row["s"]
        if verdict == "good" and ((mild(row["t"], row["s"], row["topic"]) and not (row["topic"] == "sports" and kind[row["src"]]["trust"] == 2)) or kind[row["src"]].get("voice") or (NOW - when(row.get("n") or row["d"])).days >= MAX_AGE_DAYS):
            row["m"] = 1        # shown under its own topic, not in All good news
        if verdict == "good" and not row.get("m") and row["topic"] != "ai" and glow(row["t"]) >= 1:
            row["b"] = glow(row["t"])       # warm enough to lead the page
        if verdict == "neutral" and kind[row["src"]].get("good_only"):
            continue
        (held if verdict == "bad" else kept).append(row)
    # One card for one event: the strongest report stays and names the others.
    first = []
    for row in sorted([r for r in kept if r["v"] in ("good", "neutral") and r["topic"] != "sports"], key=lambda r: (r["v"] != "good", ad_level(r["u"]) == 2, -r["r"])):
        lead = next((r for r in first if r["pub"] != row["pub"] and same_event(r, row)), None)
        if lead and not kind[row["src"]].get("picked"):
            print(f"One event: {row['t'][:80]} -> {lead['t'][:80]}")
            lead["also"] += [p for p in [row["pub"], *row["also"]] if p != lead["pub"] and p not in lead["also"]]
            kept.remove(row)
        else:
            first.append(row)
    for s in status:
        s.update(counts[s["id"]])
    # Stories are judged on all the text the feed gave. Only now is it cut down to what the page shows.
    for row in kept + held:
        row["s"] = shown(kind[row["src"]], row["s"])
    kept.sort(key=lambda r: r["d"], reverse=True)
    held.sort(key=lambda r: r["d"], reverse=True)
    return kept, held, status

def rss(title, rows, about="Only the good news"):
    """Our own feeds. Copies of these live on in other apps, so they carry headlines and credit, never a publisher's sentences."""
    body = "".join(
        f"<item><title>{escape(r['t'])}</title><link>{escape(r['u'])}</link><guid isPermaLink=\"false\">{r['id']}</guid>"
        f"<pubDate>{email.utils.format_datetime(dt.datetime.fromisoformat(r['d'].replace('Z', '+00:00')))}</pubDate>"
        f"<category>{escape(TOPIC_NAMES[r['topic']])}</category><description>{escape(r['pub'])}</description></item>"
        for r in rows)
    return (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{escape(title)}</title>'
            f"<link>https://andnowgoodnews.com/</link><description>{escape(about)}</description>"
            f"<lastBuildDate>{email.utils.format_datetime(NOW)}</lastBuildDate>{body}</channel></rss>")

def plain(rows):
    """Today's stories as ordinary HTML, for search engines, AI tools and readers without scripts. The page's own script replaces it."""
    link = lambda r: f'<a href="{html.escape(r["u"])}">{html.escape(r["t"])}</a>' if r["u"].startswith(("https://", "http://")) else html.escape(r["t"])
    return (f'<div class="plain"><p>And Now, Good News gathers real stories from dozens of publishers every hour and shows the good ones. Today’s good news, {NOW.strftime("%B %-d, %Y")}:</p>'
            + "".join(f'<article><h2>{link(r)}</h2>{"<p>" + html.escape(r["s"]) + "</p>" if r["s"] else ""}<p>{html.escape(r["pub"])}, <time datetime="{html.escape(r["d"])}">{r["d"][:10]}</time></p></article>' for r in rows) + "</div>")

def share_page(r):
    """A shared link: other apps read the headline from it, and people go on to the page with that story at the top."""
    t, u, to = html.escape(r["t"]), html.escape(r["u"]), f'/?story={r["id"]}&from=share'
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{t}</title><meta name="robots" content="noindex"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="And Now, Good News"><meta property="og:title" content="{t}"><meta property="og:description" content="From {html.escape(r["pub"])}. Shared from And Now, Good News: free, with no ads."><meta property="og:url" content="https://andnowgoodnews.com/s/{r["id"]}"><meta property="og:image" content="https://andnowgoodnews.com/header.jpg"><meta name="twitter:card" content="summary_large_image">'
            f'<script>location.replace("{to}")</script></head><body style="font:18px/1.6 system-ui;margin:24px"><p><a href="{u}">{t}</a><br>{html.escape(r["pub"])}</p><p><a href="/">See today’s good news</a></p></body></html>')

SHELVES = (("Good-news publishers", "Good news and communities"), ("Small towns", "Small-town news"), ("Science", "Science and space"), ("Health", "Health"), ("Nature", "Animals and nature"),
           ("Arts and music", "Arts and music"), ("Sports", "Sports"), ("World news", "Around the country and the world"), ("AI", "Artificial intelligence"), ("UFOs and paranormal", "UFOs"))
def shelf(sources):
    """The list on the sources page: every publisher once under each heading, with a link to its front page."""
    front = lambda u: "https://" + u.split("/")[2] + "/"
    out = ""
    for group, title in SHELVES:
        rows = {}
        for s in (s for s in sources if s["group"] == group):
            feeds = list(s.get("feeds", {}).items())
            if len({front(u) for _, u in feeds}) > 1:      # one entry that is really several stations
                rows.update({n: front(u) for n, u in feeds})
            else:
                name = s["name"] if "podcast" in s["name"] else re.sub(r": .*", "", s["name"])
                rows.setdefault(name, s["home"] if "home" in s else front(s.get("url") or s.get("page") or feeds[0][1]))
        note = "<p>These are not sorted into good and bad. Being here does not mean a claim is proven.</p>" if group == "UFOs and paranormal" else ""
        out += f"<h2>{title}</h2>{note}<ul>" + "".join(f'<li><a href="{escape(u)}">{escape(n)}</a></li>' if u else f"<li>{escape(n)}</li>" for n, u in sorted(rows.items(), key=lambda x: re.sub(r"^The ", "", x[0]).lower())) + "</ul>\n"
    return out

def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    sources, people = load_sources()
    with cf.ThreadPoolExecutor(16) as ex:
        results = list(ex.map(fetch, sources))
    results = picked() + remember(results)
    try:
        from reader import score_all
        kept, held, status = collect(results, people, score_all)
        ai = True
    except Exception as e:
        print(f"AI reader unavailable, using word rules only: {type(e).__name__}: {e}")
        kept, held, status = collect(results, people)
        ai = False
    for s in status:
        print(f"{s['name']:<28}{s['how']:<17}good {s['good']:>3}  neutral {s['neutral']:>3}  held {s['bad']:>3}  {s['err']}")
    if not kept:
        sys.exit("No stories at all: keeping the last published version.")
    topics, lift = ranked(); lifted(kept, lift)
    dump = lambda name, x: (out / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
    page = hashlib.sha1(b"".join((ROOT / "site" / f).read_bytes() for f in ("index.html", "learn.js"))).hexdigest()[:10]
    dump("news.json", {"page": page, "built": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "topics": TOPIC_NAMES, "main": main_topics(topics, kept), "sources": [s for s in status if s["group"] != "Newsmakers"],
                       "people": [{k: p[k] for k in ("id", "name", "topic")} for p in people],
                       "held": len(held), "ai": ai, "items": kept})
    dump("held.json", held)
    shared = out / "s"; shutil.rmtree(shared, ignore_errors=True); shared.mkdir()
    for r in kept:
        (shared / f'{r["id"]}.html').write_text(share_page(r))
    good = [r for r in kept if r["v"] == "good" and not r.get("m")]
    send = lambda rows: [r for r in rows if not r.get("w")]
    top = sorted(good, key=lambda r: r["r"] - .28 * (NOW - dt.datetime.fromisoformat(r["d"].replace("Z", "+00:00"))).total_seconds() / 86400, reverse=True)
    (out / "feed.xml").write_text(rss("And Now, Good News", send(good)[:100]))
    for k, name in TOPIC_NAMES.items():
        (out / f"feed-{k}.xml").write_text(rss(f"And Now, Good News: {name}", send(r for r in kept if in_topic(r, k) and r["v"] in ("good", "open"))[:60], "Listed because it is interesting. Being here does not mean a claim is proven." if k == "ufo" else "Only the good news"))
    day = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<url><loc>https://andnowgoodnews.com/</loc><lastmod>{day}</lastmod></url><url><loc>https://andnowgoodnews.com/village</loc></url><url><loc>https://andnowgoodnews.com/coffee</loc></url><url><loc>https://andnowgoodnews.com/porch</loc></url><url><loc>https://andnowgoodnews.com/seniors</loc></url><url><loc>https://andnowgoodnews.com/sundays</loc></url><url><loc>https://andnowgoodnews.com/about</loc></url><url><loc>https://andnowgoodnews.com/sources</loc></url><url><loc>https://andnowgoodnews.com/privacy</loc></url><url><loc>https://andnowgoodnews.com/send</loc></url><url><loc>https://andnowgoodnews.com/paper</loc></url><url><loc>https://andnowgoodnews.com/radio</loc></url><url><loc>https://andnowgoodnews.com/recognition</loc></url><url><loc>https://andnowgoodnews.com/bbs</loc></url><url><loc>https://andnowgoodnews.com/ship</loc></url><url><loc>https://andnowgoodnews.com/blackjack</loc></url><url><loc>https://andnowgoodnews.com/tomb</loc></url><url><loc>https://andnowgoodnews.com/saturn</loc></url><url><loc>https://andnowgoodnews.com/chess</loc></url><url><loc>https://andnowgoodnews.com/map</loc></url></urlset>\n")
    (out / "feeds.opml").write_text('<?xml version="1.0" encoding="UTF-8"?><opml version="2.0"><head><title>My news sources</title></head><body>' + "".join(
        f'<outline type="rss" text={quoteattr(s["name"])} xmlUrl={quoteattr(s["url"])}/>' for s in sources if s.get("url")) + "".join(f'<outline type="rss" text={quoteattr(n)} xmlUrl={quoteattr(u)}/>' for s in sources for n, u in s.get("feeds", {}).items()) + "</body></opml>")
    book = (ROOT / "site" / "sources.html").read_text(); a, z = "<!--sources-->", "<!--/sources-->"
    if os.environ.get("CI"):
        (out / "sources.html").write_text(book.split(a)[0] + a + shelf(sources) + z + book.split(z)[1])
    if os.environ.get("CI"):      # only when publishing, so a run at home does not change the file kept in the project
        index = out / "index.html"
        a, b = "<!--stories-->", "<!--/stories-->"
        before, rest = index.read_text().split(a, 1)
        index.write_text(before + a + plain(top[:40]) + b + rest.split(b, 1)[1])
    seen_topics, digest = collections.Counter(), []
    for r in top:
        seen_topics[r["topic"]] += 1
        if seen_topics[r["topic"]] <= 3:
            digest.append(r)
    (out / "digest.txt").write_text("Good news, " + NOW.strftime("%B %-d, %Y") + "\n\n" +
                                    "\n\n".join(f"{r['t']} ({r['pub']})\n{r['u']}" for r in digest[:15]) + "\n")
    print(f"\n{len(good)} good, {sum(r['v'] == 'neutral' for r in kept)} neutral, {len(held)} held back, {sum(r['v'] == 'open' for r in kept)} UFO")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "site")
