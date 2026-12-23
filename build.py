#!/usr/bin/env python3
"""Fetch every source, keep the good news, write the site's data and RSS feeds.
Standard library only. Usage: python build.py [output folder]"""
import collections, concurrent.futures as cf, datetime as dt, email.utils, gzip, hashlib, html, json, re, sys, threading, time
import urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from goodnews import JUNK, judge, topic_of
import ufo

ROOT = Path(__file__).parent
LAST = ROOT / ".cache" / "last.json"
MAX_AGE_DAYS, UFO_AGE_DAYS, PER_SOURCE = 10, 21, 30
TOPIC_NAMES = {"ai": "AI", "science": "Science", "ufo": "UFOs and paranormal", "space": "Space", "health": "Health",
               "planet": "Nature", "people": "People", "culture": "Arts and sport", "other": "Everything else"}
NOW = dt.datetime.now(dt.timezone.utc)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; feed-reader)",
                                               "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=15) as r:
        raw = r.read(25_000_000)
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw

def clean(s):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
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
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)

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
                    "pub": clean(f.get("source")), "home": home, "summary": clean(f.get("description") or f.get("summary") or f.get("encoded"))})
    return out

def google_site(site):
    domain, _, words = site.partition(" ")
    q = f"site:{domain} {words} when:7d".replace("  ", " ")
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"})

def google_find(q):
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:7d", "hl": "en-US", "gl": "US", "ceid": "US:en"})

def load_sources():
    src = json.loads((ROOT / "sources.json").read_text())["sources"]
    people = json.loads((ROOT / "people.json").read_text())["people"]
    for p in people:
        p["rx"] = re.compile(r"\b(" + "|".join(map(re.escape, p["match"])) + r")\b", re.I)
    # Three names share one Google News search, to keep the number of requests low.
    for i in range(0, len(people), 3):
        three = people[i:i + 3]
        src.append({"id": f"p-{i // 3}", **({"topic": "ufo", "ufo": "search"} if three[0]["topic"] == "ufo" else {}), "name": ", ".join(p["name"].split(",")[0] for p in three), "group": "Newsmakers",
                    "url": google_find(" OR ".join(p["find"] for p in three)), "trust": 0, "people": three})
    return src, people

GOOGLE = threading.Lock()

def get_politely(url):
    """Google News refuses bursts, so ask it one thing at a time and try once more if refused."""
    if "news.google.com" not in url:
        return get(url)
    with GOOGLE:
        time.sleep(1)
        try:
            return get(url)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or GOOGLE_REFUSED:
                raise
            GOOGLE_REFUSED.append(1)
            time.sleep(20)
            return get(url)

GOOGLE_REFUSED = []

def fetch(src):
    tries = [("direct", src.get("url"))] + ([("via Google News", google_site(src["site"]))] if src.get("site") else [])
    err = "no feed address"
    for how, url in tries:
        if not url:
            continue
        try:
            items = parse(get_politely(url))
            if items:
                return src, items, how, ""
            err = "feed was empty"
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:120]
    return src, [], "failed", err

def remember(results):
    """Where a source failed this time, use what it gave last time. Old stories still expire by age."""
    try:
        last = json.loads(LAST.read_text())
    except (OSError, ValueError):
        last = {}
    out = []
    for src, items, how, err in results:
        if items:
            last[src["id"]] = [{**i, "date": i["date"].isoformat() if i["date"] else None} for i in items[:100] if i["date"]]
        elif last.get(src["id"]):
            items, how = [{**i, "date": when(i["date"])} for i in last[src["id"]]], "remembered"
        out.append((src, items, how, err))
    LAST.parent.mkdir(exist_ok=True)
    LAST.write_text(json.dumps(last))
    return out

STOP = set("a an the of to in on for and or with is are was at by from as it its this that how why what new after".split())
def words(title):
    return frozenset(w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in STOP)

def tidy(src, it):
    title, summary, pub = it["title"], it["summary"], it["pub"]
    if pub and title.endswith(" - " + pub):
        title = title[: -len(pub) - 3].strip()
    if "news.google.com" in it["link"] or src["id"] == "hn":
        summary = ""            # Google and Hacker News put links there, not a summary
    if summary.lower().startswith(title.lower()):
        summary = summary[len(title):].strip(" -:|")
    summary = re.sub(r"\s*(The post .* appeared first on .*|Read more\.*|Continue reading.*|\[(…|\.\.\.|&#8230;)\])\s*$", "", summary)
    if len(summary) > 220:
        summary = summary[:220].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    if pub == "YouTube" and "newsnationnow.com" in it.get("home", ""):
        pub = "NewsNation"
    pub = re.sub(r" - (Breaking|Latest) News.*", "", pub)
    return title, summary, pub or src.get("pub") or src["name"]

def same_story(w, o):
    small = min(len(w), len(o))
    return small > 2 and len(w & o) >= (0.7 if small < 8 else 0.55) * small

def rank(row):
    """How prominent a story should be, before its age is counted."""
    return round(row.pop("_score") + 0.35 * min(len(row["also"]), 4) + (0.1 if row["s"] else 0), 2)

def collect(results, people=(), scorer=None):
    """Merge repeats, judge what is left. scorer(list of (title, summary, trust)) returns judge()-style tuples."""
    kept, held, status, seen, rows, counts = [], [], [], [], [], {}
    # UFO outlets go first, so their own report is the one kept when others repeat it.
    order = [r[0]["id"] for r in results]
    for src, items, how, err in sorted(results, key=lambda r: ("all", "about", "title", "search").index(r[0]["ufo"]) if r[0].get("ufo") else 9):
        counts[src["id"]] = n = {"good": 0, "neutral": 0, "bad": 0}
        per = collections.Counter()
        is_ufo = src.get("ufo")
        for it in items[:100 if src.get("people") or is_ufo else PER_SOURCE]:
            if not it["title"] or not re.match(r"https?://", it["link"]):
                continue
            date = min(it["date"], NOW) if it["date"] else NOW
            if (NOW - date).days >= (UFO_AGE_DAYS if is_ufo else MAX_AGE_DAYS):
                continue
            title, summary, pub = tidy(src, it)
            if len(title.split()) < 3 or '/' in title.split()[0] or (src.get("ufo") != "all" and JUNK.search(title)):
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
            w = words(title)
            twin = next((r for o, r in seen if same_story(w, o) or (is_ufo and r["topic"] == "ufo" and ufo.RELEASE.search(title) and ufo.RELEASE.search(r["t"])
                         and abs((when(r["d"]) - date).days) < 5)), None)
            if twin:
                if pub != twin["pub"] and pub not in twin["also"]:
                    twin["also"].append(pub)
                continue
            row = {"id": hashlib.sha1(it["link"].encode()).hexdigest()[:10], "t": title, "s": summary, "u": it["link"],
                   "d": date.strftime("%Y-%m-%dT%H:%M:%SZ"), "src": src["id"], "pub": pub,
                   "topic": "ufo" if is_ufo else topic_of(title, summary, who[0]["topic"] if who else src.get("topic")), "also": [], "_trust": src["trust"], "who": list(dict.fromkeys([p["id"] for p in people if p["rx"].search(title)] + src.get("who", [])))}
            seen.append((w, row))
            rows.append(row)
        if src.get("ufo") in ("all", "about", "title") and items and not any(r["src"] == src["id"] for r in rows):
            print(f"{src['name']}: nothing used. Newest items: " + "; ".join(f"{str(i['date'])[:10]} {i['title'][:70]} {i['link'][:40]}" for i in items[:3]))
        status.append({"id": src["id"], "name": src["name"], "group": src["group"], "how": how, "err": err})
    status.sort(key=lambda s: order.index(s["id"]))
    # UFO stories are not judged good or bad. Verdict "open" keeps them under their own button.
    for row in [r for r in rows if r["topic"] == "ufo"]:
        row.pop("_trust")
        row.update(v="open", why="", r=1.6)
        counts[row["src"]]["neutral"] += 1
        kept.append(row)
    rows = [r for r in rows if r["topic"] != "ufo"]
    asks = [(r["t"], r["s"], r.pop("_trust")) for r in rows]
    for row, (verdict, score, why) in zip(rows, scorer(asks) if scorer else [(v, 2.2 * min(max(s, 0), 6) / 6, w) for v, s, w in (judge(*a) for a in asks)]):
        counts[row["src"]][verdict] += 1
        row.update(v=verdict, why=why, _score=score)
        row["r"] = rank(row)
        (held if verdict == "bad" else kept).append(row)
    for s in status:
        s.update(counts[s["id"]])
    kept.sort(key=lambda r: r["d"], reverse=True)
    held.sort(key=lambda r: r["d"], reverse=True)
    return kept, held, status

def rss(title, rows):
    body = "".join(
        f"<item><title>{escape(r['t'])}</title><link>{escape(r['u'])}</link><guid isPermaLink=\"false\">{r['id']}</guid>"
        f"<pubDate>{email.utils.format_datetime(dt.datetime.fromisoformat(r['d'].replace('Z', '+00:00')))}</pubDate>"
        f"<category>{escape(TOPIC_NAMES[r['topic']])}</category><description>{escape((r['s'] + ' ' if r['s'] else '') + '(' + r['pub'] + ')')}</description></item>"
        for r in rows)
    return (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{escape(title)}</title>'
            f"<link>https://github.com</link><description>Only the good news</description>"
            f"<lastBuildDate>{email.utils.format_datetime(NOW)}</lastBuildDate>{body}</channel></rss>")

def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    sources, people = load_sources()
    with cf.ThreadPoolExecutor(16) as ex:
        results = list(ex.map(fetch, sources))
    results = remember(results)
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
    dump = lambda name, x: (out / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
    page = hashlib.sha1(b"".join((ROOT / "site" / f).read_bytes() for f in ("index.html", "learn.js"))).hexdigest()[:10]
    dump("news.json", {"page": page, "built": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "topics": TOPIC_NAMES, "sources": [s for s in status if s["group"] != "Newsmakers"],
                       "people": [{k: p[k] for k in ("id", "name", "topic")} for p in people],
                       "held": len(held), "ai": ai, "items": kept})
    dump("held.json", held)
    good = [r for r in kept if r["v"] == "good"]
    top = sorted(good, key=lambda r: r["r"] - .28 * (NOW - dt.datetime.fromisoformat(r["d"].replace("Z", "+00:00"))).total_seconds() / 86400, reverse=True)
    (out / "feed.xml").write_text(rss("Sunny Side", good[:100]))
    for k, name in TOPIC_NAMES.items():
        (out / f"feed-{k}.xml").write_text(rss(f"Sunny Side: {name}", [r for r in kept if r["topic"] == k and r["v"] in ("good", "open")][:60]))
    (out / "feeds.opml").write_text('<?xml version="1.0" encoding="UTF-8"?><opml version="2.0"><head><title>My news sources</title></head><body>' + "".join(
        f'<outline type="rss" text={quoteattr(s["name"])} xmlUrl={quoteattr(s["url"])}/>' for s in sources if s.get("url")) + "</body></opml>")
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
