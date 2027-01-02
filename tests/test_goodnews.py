import json, re, sys, unittest, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from goodnews import judge, topic_of, GIVING, warm_animal as goodnews_warm
import build, radio

GOOD = """New drug kills cancer cells while sparing healthy tissue
Child poverty falls to lowest level in 50 years
Sea turtles saved from extinction by volunteers
OpenAI launches free tool to help teachers plan lessons
Scientists discover new species of frog in Ecuador
Stranger donates kidney to teacher he never met
AI system improves early detection of breast cancer
Homicides drop sharply in major US cities
Hugging Face releases open-source robotics model
Lost dog reunited with family after three years, volunteers help
Vaccine cuts malaria deaths by half in trial
Eating walnuts can lower cholesterol, Alzheimer’s risk, heart stress
Scientists discover a way to reverse the most common form of heart failure
CRISPR therapy cuts sickle cell crises by 93% and helps patients thrive
Scientists discover compound that may reverse age-related bone loss""".splitlines()
BAD = """Three dead after shooting at mall
Tech giant announces layoffs of 5,000 workers
AI chatbot linked to teen's suicide, lawsuit says
Experts warn AI could destroy humanity
Earthquake devastates coastal town
Hackers steal millions in ransomware attack
Man arrested in stabbing
Missiles hit capital as war enters third year
OpenAI sued by authors over training data
Critics slam new AI model after failures
Hero firefighter dies saving family
Beloved actor dies at 84 after inspiring career
Health officials report 74 new measles cases in Pennsylvania
Don’t let the next scientific breakthrough die because it is too early
WHO director warns huge Ebola outbreak won’t stop until a targeted vaccine is available
Scientists discover protein switch that helps mesothelioma cancer grow""".splitlines()

class T(unittest.TestCase):
    def test_good(self):
        for h in GOOD:
            with self.subTest(h): self.assertEqual(judge(h)[0], "good", judge(h))
    def test_bad(self):
        for h in BAD:
            with self.subTest(h): self.assertEqual(judge(h)[0], "bad", judge(h))
    def test_good_publisher_cannot_override_hard_word(self):
        self.assertEqual(judge("Officer killed in crash", trust=2)[0], "bad")
    def test_topics(self):
        self.assertEqual(topic_of("OpenAI helps doctors"), "ai")
        self.assertEqual(topic_of("He said it would aid the town", "", "people"), "people")
        self.assertEqual(topic_of("NASA telescope spots galaxy"), "space")
    def test_feed_to_output(self):
        now = build.email.utils.format_datetime(build.NOW)
        raw = f"""<rss><channel>
        <item><title>Volunteers save whales &amp; celebrate - The Paper</title><link>https://news.google.com/a</link><pubDate>{now}</pubDate><source>The Paper</source><description>&lt;a&gt;x</description></item>
        <item><title>Volunteers save whales and celebrate</title><link>https://b.example/1</link><pubDate>{now}</pubDate></item>
        <item><title>Two killed in crash</title><link>https://b.example/2</link><pubDate>{now}</pubDate></item>
        <item><title>An old joyful story</title><link>https://b.example/3</link><pubDate>Mon, 01 Jan 2024 00:00:00 GMT</pubDate></item>
        <item><title>Bad link joy</title><link>javascript:alert(1)</link></item></channel></rss>""".encode()
        src = {"id": "x", "name": "X", "group": "G", "trust": 0}
        kept, held, status = build.collect([(src, build.parse(raw), "direct", "")])
        self.assertEqual([k["t"] for k in kept], ["Volunteers save whales & celebrate"])
        self.assertEqual(kept[0]["pub"], "The Paper")
        self.assertEqual(len(held), 1)
        self.assertEqual(kept[0]["also"], ["X"])
        build.ET.fromstring(build.rss("T & t", kept))
    def test_newsmakers(self):
        _, people = build.load_sources()
        src = {"id": "x", "name": "X", "group": "G", "trust": 0}
        it = {"title": "Anthropic and OpenAI launch free school tools", "link": "https://a.example/", "date": build.NOW, "pub": "", "summary": ""}
        self.assertEqual(build.collect([(src, [it], "direct", "")], people)[0][0]["who"], ["amodei", "altman"])
        self.assertEqual(len({p["id"] for p in people}), len(people))
    def test_reader_blend(self):
        from reader import combine
        sunny, grim = [.98, .02, .95, .02, .02, .9, .9], [.02, .97, .02, .9, .9, .02, .02]
        self.assertEqual(combine(judge("Three dead after shooting"), sunny)[0], "bad")
        self.assertEqual(combine(judge("Village gets its first library"), sunny)[0], "good")
        self.assertEqual(combine(judge("Rare bone condition baffles town"), grim)[0], "bad")
    def test_no_ai_publishers_are_never_read_by_the_model(self):
        seen = []
        def scorer(asks):
            seen.extend(a[0] for a in asks)
            return [("good", 1, "model")] * len(asks)
        item = lambda t: {"title": t, "link": "https://a.example/" + t[:4], "date": build.NOW, "pub": "", "summary": ""}
        a, b = ({"id": i, "name": i, "group": "Science", "topic": "science", "trust": 0, **x} for i, x in (("quiet", {"no_ai": True}), ("open", {})))
        kept = build.collect([(a, [item("Rare turtle returns to the bay after a century")], "direct", ""), (b, [item("Village library opens its doors to everyone")], "direct", "")], (), scorer)[0]
        self.assertEqual(seen, ["Village library opens its doors to everyone"])
        self.assertEqual({r["src"]: r["why"] == "model" for r in kept if "why" in r}.get("quiet", False), False)
    def test_failed_source_keeps_its_last_stories(self):
        import tempfile
        old, build.LAST = build.LAST, Path(tempfile.mkdtemp()) / "last.json"
        try:
            src = {"id": "x"}
            item = {"title": "Good day", "link": "https://a.example/", "date": build.NOW, "pub": "", "summary": ""}
            build.remember([(src, [item], "direct", "")])
            again = build.remember([(src, [], "failed", "429")])[0]
            self.assertEqual((again[1][0]["title"], again[1][0]["date"], again[2]), ("Good day", build.NOW, "remembered"))
        finally:
            build.LAST = old
    def test_atom(self):
        raw = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Hi</title><link rel="alternate" href="https://a.example/"/><updated>2026-12-01T00:00:00Z</updated></entry></feed>'
        self.assertEqual(build.parse(raw)[0]["link"], "https://a.example/")
    def test_podcast_without_a_web_link(self):
        raw = b'<rss><channel><item><title>A UFO case reopened</title><enclosure url="https://a.example/1.mp3"/></item></channel></rss>'
        self.assertEqual(build.parse(raw)[0]["link"], "https://a.example/1.mp3")
    def test_ufo_topic(self):
        def run(title, link, how="search", summary="", topic="ufo"):
            src = {"id": "u", "name": "U", "group": "G", "trust": 0, "topic": topic, **({"ufo": how} if how else {})}
            return build.collect([(src, [{"title": title, "link": link, "date": build.NOW, "pub": "", "summary": summary}], "direct", "")])[0]
        ok = run("Senators press Pentagon on missing UAP reports", "https://www.politico.com/x")
        self.assertEqual((ok[0]["topic"], ok[0]["v"]), ("ufo", "open"))
        self.assertTrue(run("Ross Coulthart: Pentagon is playing games with disclosure", "https://www.newsnationnow.com/x"))
        self.assertTrue(run("Fighter describes ALIEN contact", "https://pod.example/x", how="about"))
        self.assertEqual(run("Epstein's secret science network exposed", "https://pod.example/x", how="title", summary="We also talk about UFOs."), [])
        self.assertTrue(run("81 new UAP files go online", "https://www.war.gov/x"))
        self.assertTrue(run("Army helicopter nearly crashed into UAP, files show", "https://thehill.com/x"))
        for title, link in [("Senators press Pentagon on missing UAP reports", "https://curiosmos.com/x"),
                            ("LEGO UFO flyer is a set close to our hearts", "https://www.space.com/x"),
                            ("From smoke object to missile lock: 10 weirdest UFO reports", "https://www.foxnews.com/x"),
                            ("Senate passes farm bill after long debate", "https://www.politico.com/x"),
                            ("Senators press Pentagon on missing UAP reports", "https://notpolitico.com/x")]:
            self.assertEqual(run(title, link), [], title)
        self.assertEqual(run("Reiki studio called UFO wins award for kindness", "https://blog.example/x", how=None, topic="people"), [])
        srcs = [({"id": i, "name": i, "group": "G", "trust": 0, "topic": "ufo", "ufo": "search"}, [{"title": t, "link": u, "date": build.NOW, "pub": i, "summary": ""}], "direct", "")
                for i, t, u in [("A", "Pentagon releases declassified UFO files from federal agencies", "https://apnews.com/1"), ("B", "Trump administration unveils new batch of UAP footage", "https://www.cnn.com/2")]]
        kept = build.collect(srcs)[0]
        self.assertEqual((len(kept), kept[0]["also"]), (1, ["B"]))

class Tidy(unittest.TestCase):
    def test_dates_are_utc(self):
        self.assertEqual(build.when("Wed, 23 Dec 2026 19:00:37 +0530").strftime("%H:%MZ"), "13:30Z")
        self.assertEqual(build.when("2026-12-23T08:00:00-05:00").hour, 13)

    def test_publisher_is_never_an_address(self):
        it = {"title": "A star is found", "summary": "", "pub": "https://cdn.example/x.jpg", "home": ""}
        self.assertEqual(build.tidy({"id": "s", "name": "Space.com"}, it)[2], "Space.com")

    def test_whole_sentences(self):
        f = build.shorten
        self.assertEqual(f("Deer glow. ScienceAlert stories are written, fact-checked, and edited by humans, never generated by AI. Don't miss a story, subscribe here."), "Deer glow.")
        self.assertEqual(f("Dr. Lee of the U.S. team found it. The next step is to"), "Dr. Lee of the U.S. team found it.")
        self.assertTrue(f("word " * 100).endswith("…"))
        self.assertEqual(f("One short line without a stop"), "One short line without a stop")

    def test_mild(self):
        for t in ["Introducing OpenAI Voyager", "The new ChatGPT for Financial Services gets smarter with GPT-6.3 Astra", "Shanghai launches automatic monthly AI-token subsidies of up to 5,000 yuan"]:
            self.assertTrue(build.mild(t, "", "ai"), t)
        for t in ["How Gemini 4 is helping scientists accelerate their research", "OpenAI launches free tool to help teachers plan lessons", "GPT-Ada helps physicists make progress on decades-old problems"]:
            self.assertFalse(build.mild(t, "", "ai"), t)
        self.assertTrue(build.mild("Bracketology: Houston, Arizona have the Big 12 thriving", "", "sports"))
        self.assertFalse(build.mild("School launches farm program for 75 girls", "", "people"))

class Sections(unittest.TestCase):
    def test_sports_and_music_are_apart(self):
        t = build.topic_of
        self.assertEqual(t("Bengals lineman rents out theaters so families can see a free NFL Christmas movie", "", "people"), "sports")
        self.assertEqual(t("Learning a musical instrument in your 70s could help protect memory", "", "science"), "culture")
        self.assertEqual(t("Surreal paintings of overlapping faces", "", "culture"), "culture")
        self.assertEqual(t("AI could spot early signs of Alzheimer's", "", "health"), "ai")
        self.assertEqual(t("Whales sing new songs", "", "planet"), "planet")

    def test_giving_back_beats_scores(self):
        self.assertFalse(build.mild("Quarterback pays for everyone's groceries", "", "sports"))
        self.assertTrue(build.mild("Lakers win fifth straight", "", "sports"))
        src = {"id": "s", "name": "S", "group": "Sports", "trust": 0, "topic": "sports", "only": "giving", "days": 45}
        def it(t, days=1):
            return {"title": t, "link": "https://s.example/" + t[:9].replace(" ", ""), "date": build.NOW - build.dt.timedelta(days=days), "pub": "", "summary": ""}
        kept = build.collect([(src, [it("Lakers win fifth straight game"), it("Broncos to give away bobblehead to first 25,000 fans"), it("17 years later, trade is still paying off for Tigers"), it("Quarterback pays for everyone's groceries in Ohio"), it("Golfer gives back to his old school", 30)], "direct", "")])[0]
        self.assertEqual([(r["t"][:6], r["v"], r["topic"], r.get("m")) for r in kept], [("Quarte", "good", "sports", None), ("Golfer", "good", "sports", 1)])

class Animals(unittest.TestCase):
    def test_animals_have_their_own_button_and_stay_in_their_section(self):
        from goodnews import gentle_bond, is_animal
        for x in ["Therapy dogs visit kids at MetroHealth", "How a Galápagos flycatcher is winning the battle", "From Wild to Willing: young trainers and their horses"]:
            self.assertTrue(is_animal(x), x)
        for x in ["Detroit Tigers sign a new pitcher", "Tiger Woods opens a school", "Senate seals the deal on a farm bill", "Girl wins spelling bee", "Bears coach thanks nurses", "Five things to know about Tigers winter sports", "Strange microbe that eats like an animal"]:
            self.assertFalse(is_animal(x), x)
        self.assertTrue(gentle_bond("Guide dog and her best friend go to work")); self.assertFalse(gentle_bond("Dog and friend rescued from house fire"))
        it = {"title": "Therapy dogs bring cheer to kids in hospital", "link": "https://a.example/1", "date": build.NOW, "pub": "", "summary": ""}
        row = build.collect([({"id": "h", "name": "H", "group": "G", "trust": 0, "topic": "health"}, [it], "direct", "")], (), lambda asks: [("good", 1, "")] * len(asks))[0][0]
        self.assertTrue(build.in_topic(row, "animals") and build.in_topic(row, "health") and not build.in_topic(row, "planet"))
    def test_list_page(self):
        raw = b'<a href="/blog/2026-12-02/a"><img></a><h3><a href="/blog/2026-12-02/a" hreflang="en">From Wild to Willing</a></h3><h3><a href="/about">About us here</a></h3>'
        got = build.parse_page(raw, "https://x.gov/blog-topic/h")
        self.assertEqual([(i["title"], i["link"], i["date"].day) for i in got], [("From Wild to Willing", "https://x.gov/blog/2026-12-02/a", 2)])

class Reader(unittest.TestCase):
    """What a reviewer found on December 24, 2026."""
    def test_topics(self):
        self.assertEqual(build.topic_of("The baobab: Meet the miraculous upside-down tree", "", "space"), "planet")
        self.assertEqual(build.topic_of("Deputies save woman from pond in Wheatfield NY", "She was taken to a hospital.", "people"), "people")
        self.assertEqual(build.topic_of("A new telescope finds a galaxy", "", "space"), "space")
    def test_specialist_papers_stay_in_their_section(self):
        self.assertTrue(build.mild("SmolSwarm: learning to collaborate through self-distillation", "", "ai"))
        self.assertTrue(build.mild("Gallium oxide detector achieves improved energy resolution", "", "science"))
        self.assertFalse(build.mild("New detector spots cancer early", "", "science"))
        self.assertFalse(build.mild("Beavers return to valley after 500-year absence", "", "science"))
    def test_bylines_are_not_summaries(self):
        self.assertEqual(build.shorten("BY THE OPTIMIST DAILY EDITORIAL TEAM Thailand will now pay for solar panels."), "Thailand will now pay for solar panels.")
        self.assertEqual(build.shorten("Written by Lucy Thompson, Senior Research Scientist, University of New Brunswick, Canada Earth planning date: Monday, Dec. 21, 2026 I have the privilege of planning."), "I have the privilege of planning.")
        self.assertEqual(build.shorten("Learn more about your ad choices."), "")
    def test_one_card_for_one_event(self):
        def rows(topic, *t):
            return [({"id": f"s{k}", "name": f"P{k}", "group": "G", "trust": 0, "topic": topic}, [{"title": x, "link": f"https://p{k}.example/1", "date": build.NOW, "pub": "", "summary": ""}], "direct", "") for k, x in enumerate(t)]
        good = lambda asks: [("good", 1, "")] * len(asks)
        kept = build.collect(rows("science", "SpaceX completes first full recovery of Starship rocket", "SpaceX completes first-ever double catch of Starship and Booster", "Beavers return to valley after 500-year absence"), (), good)[0]
        self.assertEqual(sorted(len(r["also"]) for r in kept), [0, 1])
        self.assertEqual(len(build.collect(rows("sports", "Bryce Young named NFL Walter Payton Man of the Year club winner", "Zack Baun is the Eagles' Walter Payton NFL Man of the Year for work with children"), (), good)[0]), 2)

class Stations(unittest.TestCase):
    def test_paused_publishers_are_not_read(self):
        live = (build.ROOT / "sources.json").read_text()
        for site in ("cbsnews.com", "wcpo.com", "denver7.com", "ktnv.com", "news5cleveland.com", "wlwt.com", "wdtn.com", "nbc4i.com", "newsnationnow.com", "8newsnow.com",
                     "techcrunch.com", "technologyreview.com", "blogs.nvidia.com", "twz.com", "mlb.com", "singularityhub.com", "sciencealert.com"):
            self.assertNotIn(site, live)
    def test_a_station_stops_when_its_terms_change(self):
        src, real = {"terms": {"url": "https://t.example", "says": "We welcome links"}}, build.get
        page = "<p>Terms of use. %s " + "Other rules. " * 1000
        try:
            for text, ok in ((page % "We welcome links to our Service.", True), (page % "Links need permission.", False), ("Please wait", True),
                             ("<p>Republication. Ask us first. " + "More text. " * 200, False)):
                build.get = lambda url: text.encode()
                self.assertEqual(build.welcome(src), ok)
        finally:
            build.get = real
    def test_network_stories_are_left_out(self):
        for by in ("CBS News", "Jane Roe, CNN Newswire", "ABC News"):
            self.assertTrue(build.WIRE.search(by), by)
        for by in ("Noelle Horn, WHIO.com", "ABC 6 staff", "FOX 23 News Staff", "KIRO 7 News Staff"):
            self.assertFalse(build.WIRE.search(by), by)

class Wire(unittest.TestCase):
    def test_news_agency_stories_are_left_out(self):
        it = lambda t, by, n: {"title": t, "link": f"https://a.example/{n}", "date": build.NOW, "pub": "", "summary": "", "by": by}
        kept = build.collect([({"id": "m", "name": "M", "group": "G", "trust": 0, "topic": "people"}, [it("Village plants a new forest", "Associated Press", 1), it("Town opens a free library", "Jane Reuter", 2)], "direct", "")], (), lambda asks: [("good", 1, "")] * len(asks))[0]
        self.assertEqual([r["t"] for r in kept], ["Town opens a free library"])

class Ads(unittest.TestCase):
    def test_clean_pages_win_ties_only(self):
        self.assertEqual([build.ad_level(u) for u in ("https://www.nasa.gov/a", "https://www.wcpo.com/a", "https://notnasa.gov.example/a")], [0, 2, 1])
        def it(link): return [{"title": "Volunteers plant thousands of trees along river", "link": link, "date": build.NOW, "pub": "", "summary": ""}]
        src = lambda k: {"id": k, "name": k, "group": "G", "trust": 0, "topic": "people"}
        busy, tidy = (src("tv"), it("https://www.wcpo.com/a"), "direct", ""), (src("gov"), it("https://www.nps.gov.nasa.gov/a"), "direct", "")
        for order in ([busy, tidy], [tidy, busy]):
            kept = build.collect(order, (), lambda asks: [("good", 1, "")] * len(asks))[0]
            self.assertEqual([(r["src"], r["also"]) for r in kept], [("gov", ["tv"])])

class Picks(unittest.TestCase):
    def test_every_pick_is_complete(self):
        for p in build.json.loads((build.ROOT / "picks.json").read_text())["picks"]:
            self.assertTrue(build.when(p["date"]) and p["link"].startswith("https://") and p["topic"] in build.TOPIC_NAMES and p["title"] and p["pub"], p)

    def test_sports_words_are_not_gloomy(self):
        self.assertFalse(build.grim("Offensive tackle Orlando Brown rents a theater to bond with his teammates."))

    def test_a_pick_is_always_shown(self):
        row = build.collect([({"id": "picked-sports", "name": "P", "group": "G", "trust": 2, "topic": "sports", "picked": True}, [{"title": "Tackle rents a theater for his team", "link": "https://e.example/1", "summary": "", "pub": "E", "home": "", "date": build.NOW}], "direct", "")])[0][0]
        self.assertEqual((row["v"], row["topic"], row.get("m")), ("good", "sports", None))

class Gentle(unittest.TestCase):
    def test_grim_opening_is_not_shown(self):
        oil = "Nivatha Balendra was only 17 in 2013, when a train carrying crude oil derailed in Quebec. Less than 160 miles from her home, the crash killed 47 people and spilled millions of liters of oil."
        self.assertEqual(build.shorten(oil, gentle=True), "")
        self.assertEqual(build.shorten(oil + " Balendra now turns used cooking oil into soap.", gentle=True), "Balendra now turns used cooking oil into soap.")
        self.assertEqual(build.shorten("A dying woman didn't want a stranger in her house. She changed her mind.", gentle=True), "")
        kind = "The students sold hot chocolate. They raised $4,500 for their teacher."
        self.assertEqual(build.shorten(kind, gentle=True), kind)

    def test_end_to_end(self):
        src = {"id": "g", "name": "G", "group": "G", "trust": 2, "topic": "people"}
        it = {"title": "Today's cooking oil could become tomorrow's soap", "link": "https://g.example/a?utm_source=rss&id=7&adt_ei={{ subscriber.email_address }}#top", "date": build.NOW, "pub": "", "summary": "The crash killed 47 people. Volunteers now make soap from old oil. The post Soap appeared first on G ."}
        row = build.collect([(src, [it], "direct", "")])[0][0]
        self.assertEqual((row["s"], row["u"]), ("Volunteers now make soap from old oil.", "https://g.example/a?id=7#top"))
        self.assertFalse([k for k in row if k.startswith("_")])

class Shown(unittest.TestCase):
    def test_never_more_than_one_short_sentence(self):
        self.assertEqual(build.shown({}, "Dr. Lee found it. Then more happened."), "Dr. Lee found it.")
        long = build.shown({}, "word " * 80)
        self.assertLessEqual(len(long), build.SHOWN); self.assertTrue(long.endswith("word…"))
        self.assertEqual(build.shown({"headline_only": True}, "Anything."), "")
    def test_collect_applies_it_everywhere(self):
        text = "Volunteers planted a new forest and children cheered. " * 6
        it = lambda t, u: {"title": t, "link": u, "date": build.NOW, "pub": "", "summary": text}
        src = {"name": "S", "group": "G", "trust": 2, "topic": "planet"}
        k, h, _ = build.collect([({**src, "id": "a"}, [it("Volunteers save beloved forest", "https://a.example/1")], "direct", ""),
                                 ({**src, "id": "b", "headline_only": True}, [it("Rescued otters thrive again happily", "https://b.example/1")], "direct", "")])
        self.assertEqual({r["src"]: r["s"] for r in k + h}, {"a": "Volunteers planted a new forest and children cheered.", "b": ""})

class LocalNews(unittest.TestCase):
    def test_only_people_being_good_to_each_other(self):
        from goodnews import KIND
        for t in ["Deputies save woman from pond in Wheatfield NY", "Colorado volunteer group helps snowed in neighbors", "A 10-year-old Middletown boy dreamed of new drums. A stranger made it happen before Christmas",
                  "LAFD apparatus operator rescues family dog from East Hollywood apartment fire", "Santa, therapy dogs and a parade bring Christmas cheer to hospitalized kids"]:
            self.assertTrue(KIND.search(t), t)
        for t in ['How investigators discovered remains believed to be 3-year-old girl: "Literally a miracle"', "3 semis catch fire in Darke County", "Trump signs sweeping farm bill", "Teen pleads guilty in 2025 case",
                  "Coastal-inspired women's boutique opens in Gahanna", "The surprisingly simple money habits that could help you build wealth", "Benson scores winner in third period, lifts Sabres to 4-3 win"]:
            self.assertFalse(KIND.search(t), t)
    def test_neutral_local_stories_are_dropped_and_each_station_is_capped(self):
        it = lambda t, n, pub="A": {"title": t, "link": f"https://{pub}.example/{n}", "date": build.NOW, "pub": pub, "summary": ""}
        src = {"id": "loc", "name": "L", "group": "G", "trust": 0, "topic": "people", "feeds": {"A": "x"}, "only": "kind", "each": 2, "good_only": True}
        items = [it("Volunteers rescue puppies trapped upstream", 1), it("Neighbors surprise beloved crossing guard", 2), it("Stranger donates kidney, saves teacher", 3)]
        call = lambda v: build.collect([(src, items, "direct", "")], (), lambda asks: [(v, 1, "")] * len(asks))[0]
        self.assertEqual(len(call("good")), 2); self.assertEqual([r["t"] for r in call("neutral")], ["Volunteers rescue puppies trapped upstream"])   # a warm animal story stays, the rest go
    def test_busy_feeds_keep_what_they_found(self):
        import tempfile, pathlib
        src = {"id": "loc", "feeds": {"A": "x"}, "only": "kind", "keep": True}
        it = lambda t, u: {"title": t, "link": u, "date": build.NOW, "pub": "A", "summary": "", "home": ""}
        old, build.LAST = build.LAST, pathlib.Path(tempfile.mkdtemp()) / "last.json"
        try:
            build.remember([(src, [it("Neighbors rescue dog", "https://a.example/1")], "direct", "")])
            for _ in range(2):
                got = build.remember([(src, [it("Strangers surprise veteran", "https://a.example/2")], "direct", "")])[0][1]
        finally:
            build.LAST = old
        self.assertEqual([i["link"][-1] for i in got], ["2", "1"])

class Rules(unittest.TestCase):
    def test_a_removed_story_stays_out(self):
        src = {"id": "a", "name": "A", "group": "G", "trust": 2, "topic": "people"}
        it = {"title": "Volunteers save beloved old forest", "link": "https://a.example/Forest-1?x=2", "date": build.NOW, "pub": "", "summary": ""}
        run = lambda: sum(len(x) for x in build.collect([(src, [it], "direct", "")])[:2])
        self.assertEqual(run(), 1)
        old, build.BLOCKED = build.BLOCKED, ["a.example/forest-1"]
        try: self.assertEqual(run(), 0)
        finally: build.BLOCKED = old
    def test_warm_animal_stories(self):
        for t in ("Mother Dingo Leads Stranger To Her Trapped Puppy In The Australian Desert", "Giraffe baby welcomed at the zoo", "Orphaned elephant returned to her herd"):
            self.assertTrue(goodnews_warm(t), t)
        for t in ("Bears welcome new coach", "Dolphins released their playoff roster", "Why cats have slit-shaped pupils"):
            self.assertFalse(goodnews_warm(t), t)
    def test_gifts_of_music_count_as_giving(self):
        for t in ("NLE Choppa gives guitars to Memphis students", "Musicians fundraise to establish music library for Rapid City"):
            self.assertTrue(GIVING.search(t), t)
        self.assertFalse(GIVING.search("Guitarist gives a master class on the blues"))
    def test_mild_stories_stay_under_their_topic(self):
        src = {"id": "a", "name": "A", "group": "G", "trust": 0, "topic": "space", "mild_ok": True}
        items = [{"title": t, "link": f"https://a.example/{n}", "date": build.NOW, "pub": "", "summary": ""} for n, t in enumerate(["Quiet orbit continues above Mars", "Brave crew rescue saves telescope"])]
        judged = lambda asks: [("neutral", .5, "") if "Quiet" in a[0] else ("good", 2, "") for a in asks]
        rows = {r["t"][:5]: r for r in build.collect([(src, items, "direct", "")], (), judged)[0]}
        self.assertEqual((rows["Quiet"]["v"], rows["Quiet"].get("m")), ("good", 1)); self.assertEqual((rows["Brave"]["v"], rows["Brave"].get("m")), ("good", None))
    def test_byline_and_skip(self):
        src = {"id": "a", "name": "Lib", "pub": "Lib", "group": "G", "trust": 2, "topic": "people", "byline": True, "skip": "jobs"}
        it = lambda t, by: {"title": t, "link": "https://a.example/" + t[:4], "date": build.NOW, "pub": "", "by": by, "summary": ""}
        rows = build.collect([(src, [it("Volunteers save beloved old forest", "Ann Lee"), it("Neighbors rebuild family's home together", ""), it("Best jobs help happy veterans", "Bo"), it("Town plants thousand trees together", "Guest Contributor")], "direct", "")])[0]
        self.assertEqual([r["pub"] for r in rows], ["Lib, by Ann Lee"])
    def test_website_only_publishers_are_marked(self):
        it = {"title": "Neighbors rescued a puppy", "link": "https://a.org/1", "date": build.NOW, "pub": "", "by": "", "home": "", "summary": ""}
        for flag in (True, False):
            src = {"id": "a", "name": "A", "group": "G", "trust": 0, "topic": "people", "web_only": flag}
            row = build.collect([(src, [dict(it)], "direct", "")])[0][0]
            self.assertEqual(row.get("w"), 1 if flag else None)
            src = {"id": "a", "name": "A", "group": "G", "trust": 0, "topic": "people", "no_ai": flag}
            self.assertEqual(build.collect([(src, [dict(it)], "direct", "")])[0][0].get("q"), 1 if flag else None)      # the radio leaves these out

    def test_holiday_giving_counts_as_kind(self):
        for t in ("Quarterback's bike giveaway to local children another big success", "Raiders star shares holiday cheer with valley kids, animals",
                  "Local kids get early Christmas in $10K shopping spree backed by NBA star", "Police bring hundreds of Christmas gifts to foster children"):
            self.assertEqual(judge(t, "")[0], "good", t)
            self.assertTrue(build.ONLY["kind"].search(t), t)
        for t in ("Thief goes on shopping spree with stolen credit card", "Man charged after toy giveaway shooting"):
            self.assertFalse(judge(t, "")[0] == "good" and build.ONLY["kind"].search(t), t)

    def test_player_kindness_is_sports_and_promotions_stay_out(self):
        self.assertEqual(topic_of("Raiders star shares holiday cheer with Las Vegas valley kids, animals", "", "people"), "sports")
        self.assertFalse(build.PROMO.search("Commanders' QB's bike giveaway to local children another big success"))
        self.assertTrue(build.PROMO.search("Bobblehead giveaway for first 10,000 fans"))
        self.assertTrue(build.PROMO.search("Enter our ticket giveaway"))

    def test_people_still_missing_are_not_good_news(self):
        for t in ("Family seeks help finding woman with mental health issues missing 8 days and needing medication",
                  "Jacksonville Beach police seek help finding missing man last seen leaving boat at Beach Marine", "Volunteers join search for missing teen"):
            self.assertEqual(judge(t, "")[0], "bad", t)
        for t in ("Missing boy found safe by volunteer searchers", "Volunteers find missing hiker alive", "Missing dog found safe after 9 days, reunited with family",
                  "Scientists found the missing nutrients bees need, boosting colonies up to 15-fold"):
            self.assertEqual(judge(t, "")[0], "good", t)

    def test_granted_wishes_are_good_news(self):
        for t in ("Boy with leukemia gets Make-A-Wish trip to Disney World", "Girl battling cancer becomes firefighter for a day thanks to Make-A-Wish",
                  "Make-A-Wish kid throws first pitch at ballpark", "Teen with cystic fibrosis has wish granted", "Community parade sends Make-A-Wish teen off to Hawaii"):
            self.assertEqual(judge(t, "")[0], "good", t)
            self.assertTrue(build.ONLY["kind"].search(t), t)
        for t in ("Make-A-Wish teen dies weeks after wish trip", "Lawsuit filed over Make-A-Wish trip", "Make-A-Wish boy killed in crash, family says",
                  "Former Make-A-Wish treasurer charged with stealing donations", "Make-A-Wish needs airline miles"):
            self.assertNotEqual(judge(t, "")[0], "good", t)

    def test_passing_away_is_not_good_news(self):
        self.assertNotEqual(judge("Dog rescued from pond passes away", "")[0], "good")

    def test_our_feeds_carry_no_publisher_sentences(self):
        r = {"id": "1", "t": "Good thing happens", "s": "A sentence they wrote.", "u": "https://a.example/", "pub": "Paper", "d": "2026-12-24T00:00:00Z", "topic": "people"}
        x = build.rss("T", [r])
        self.assertNotIn("they wrote", x); self.assertIn("<description>Paper</description>", x)

    def test_lifted(self):
        rows = [{"id": i, "v": v, "r": 1.5} for i, v in (("a", "good"), ("b", "good"), ("c", "good"), ("d", "neutral"), ("e", "good"))]
        build.lifted(rows, {"a": .12, "b": 9, "d": .2, "e": "x"})
        self.assertEqual([r["r"] for r in rows], [1.62, 1.8, 1.5, 1.5, 1.5])

    def test_main_topics(self):
        L = [{"v": "good", "topic": t} for t in ("people", "space", "science", "health", "animals") for _ in range(6)] + [{"v": "good", "topic": "sports"}]
        self.assertEqual(build.main_topics([], L), ["people", "animals", "science", "health"])
        self.assertEqual(build.main_topics(["space", "sports", "madeup", "other", "health"], L), ["space", "health", "people", "animals"])
        self.assertEqual(build.main_topics(["space", "space"], L)[:1], ["space"])

class Coffee(unittest.TestCase):
    def test_porch(self):
        page = (build.ROOT / "site/porch.html").read_text()
        asks = json.loads(re.search(r"const QUESTIONS=(\[.*?\]\]);", page, re.S)[1]); treats = json.loads(re.search(r"const TREATS=(\[.*?\]\]);", page)[1])
        self.assertGreaterEqual(len(asks), 60); self.assertEqual(len({q[0] for q in asks}), len(asks)); self.assertEqual(len(treats), 12)
        for q in asks: self.assertTrue(3 <= len(q) <= 7 and q[0].endswith("?") and len(set(q)) == len(q), q)

    def test_words_and_deeds(self):
        words = json.loads(re.search(r"const WORDS=(\[.*?\]);\n", (build.ROOT / "site/coffee.html").read_text())[1])
        self.assertEqual(len(words) % 3, 0); self.assertTrue(all(re.fullmatch("[A-Z]{5,8}", w) and w.lower() not in c.lower() for w, c in words))
        self.assertGreater(len(json.loads((build.ROOT / "site/deeds.json").read_text())), 27)

class Cup(unittest.TestCase):
    def test_each_cup_is_mixed_and_warm(self):
        now = dt.datetime(2026, 12, 31, tzinfo=dt.timezone.utc)
        row = lambda i, pub, topic, b=0: {"id": str(i), "pub": pub, "topic": topic, "d": "2026-12-30T00:00:00Z", **({"b": b} if b else {})}
        got = radio.warmest([row(1, "A", "people", 4), row(2, "A", "people", 3), row(3, "B", "people", 2), row(4, "C", "people", 1.5), row(5, "D", "animals", 1), row(6, "E", "health")], now)
        self.assertEqual([r["id"] for r in got], ["1", "3", "5", "2", "4"])

class Glow(unittest.TestCase):
    def test_warm_beats_dry(self):
        warm = ["Lost in the Woods, A Trail of Hotdogs Brought a Woman's Beloved Dog Home", "Foster puppies take field trips to an assisted living home for snuggles", "Stranger donates kidney to teacher he never met"]
        dry = ["Here's to a Year of Innovating Interestingly", "K9s for Warriors celebrates the signing of SAVES Act to expand service dog access", "10 Things That Went Right in 2026", "New study could help patients with cancer"]
        self.assertGreater(min(map(build.glow, warm)), 1.9); self.assertLess(max(map(build.glow, dry)), 1)
    def test_share_page_is_safe(self):
        p = build.share_page({"id": "ab12", "t": 'A "good" <b>day</b>', "u": "https://a.org/?x=1&y=2", "pub": "A & B"})
        self.assertNotIn("<b>day", p); self.assertIn("/?story=ab12", p); self.assertIn("noindex", p)

class Quotes(unittest.TestCase):
    def test_closing_quote_is_kept(self):
        for q in ('It is known as "foxfire." The glow is faint.', 'She called it “unforgettable.” Then she left.'):
            self.assertEqual(" ".join(build.sentences(q)), q)

class Shelf(unittest.TestCase):
    def test_every_source_is_listed(self):
        S = __import__("json").loads((build.ROOT / "sources.json").read_text())["sources"]; page = build.shelf(S)
        self.assertEqual({s["group"] for s in S} - {g for g, _ in build.SHELVES}, set())
        for n in ("Good News Network", "WHIO Dayton", "KAXE radio, northern Minnesota", "Library of Congress"):
            self.assertIn(n + "</a>", page)
        for odd in ("feedburner", "megaphone", "hnrss", "anchor.fm", "/feed", "rss."):
            self.assertNotIn(odd, page)

class Radio(unittest.TestCase):
    row = {"id": "0a", "t": "Neighbors rescued a puppy", "s": "", "u": "https://a.org/1", "d": build.NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "pub": "A", "topic": "people", "v": "good", "r": 2}
    def test_who_is_read(self):
        aired = lambda **k: len(radio.on_air([{**self.row, **k}], build.NOW))
        self.assertEqual(aired(), 1); self.assertEqual(aired(w=1), 1)
        for k in ({"q": 1}, {"v": "neutral"}, {"topic": "ufo"}, {"topic": "ai"}, {"m": 1}, {"t": "Two hurt, puppy rescued"}, {"t": "Un camino que abre puertas"}):
            self.assertEqual(aired(**k), 0, k)      # q: a publisher that does not want AI is never read
    def test_how_it_is_said(self):
        for a, b in (("$100 million gift", "100 million dollars gift"), ("It cost $1.", "It cost 1 dollar."), ("WBIR Knoxville", "W B I R Knoxville"), ("Phys.org", "Phys dot org"), ("MedicalXpress.com", "Medical Express"), ("Up 13%", "Up 13 percent"), ("AT&T", "AT and T")):
            self.assertEqual(radio.spoken(a), b)
        self.assertNotIn("health", radio.script({**self.row, "pub": "ScienceDaily: health"}))
    def test_no_publisher_twice_running(self):
        rows = [{**self.row, "id": str(i), "pub": p} for i, p in enumerate("AAABB")]
        self.assertEqual([r["pub"] for r in radio.spread(rows, 5)], list("ABABA"))

unittest.main()
