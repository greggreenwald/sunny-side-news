#!/usr/bin/env python3
"""Good News Radio: choose the stories for each station and have the newsman record them.
Runs after build.py. Usage: python radio.py [output folder]
Always writes radio.json. Recordings need requirements-radio.txt; without them the page uses the listener's own device voice."""
import collections, datetime as dt, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
CACHE = ROOT / ".cache" / "radio"
BUDGET = int(os.environ.get("RADIO_SECONDS", 300))     # stop recording after this long; the next hour carries on
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
         "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
# The newsman: a mix of two voices from Kokoro (Apache 2.0). Change the mix or the sound and every clip is recorded again.
VOICE = {"am_eric": .55, "am_michael": .45}
SPEED = 1.08
SOUND = ("highpass=f=170,lowpass=f=4600,equalizer=f=1700:t=q:w=0.9:g=4,equalizer=f=320:t=q:w=1:g=2,"
         "acompressor=threshold=-22dB:ratio=3.5:attack=6:release=120:makeup=6dB,asoftclip=type=tanh:threshold=0.9,aecho=0.9:0.5:23|37:0.10|0.06,loudnorm=I=-17:TP=-2:LRA=7")
STATIONS = {"people": ["people"], "animals": ["animals"], "science": ["science", "space", "planet"], "health": ["health"], "arts": ["culture"], "sports": ["sports"]}
LINES = {   # said between the stories; the page asks for them by name
    "morning": "Good morning, everybody! This is Good News Radio.", "afternoon": "Good afternoon, everybody! This is Good News Radio.", "evening": "Good evening, everybody! This is Good News Radio.",
    "front": "Here is the front page of the good news.", "people": "And now, good people, doing good things.", "animals": "And now, the animal report.",
    "science": "And now, news from the world of science.", "health": "And now, good news about your health.", "arts": "And now, music, art, and the things people make.",
    "sports": "And now, the good side of sports.", "smiles": "And now, a word from nobody important. Here are today's smiles.",
    "joke1": "And now, folks, a smile.", "joke2": "Here's one for you, folks.", "joke3": "Stop me if you've heard this one.",
    # The Coffee Shop's own lines
    "cmorning": "Good morning, friend. Pull up a chair.", "cafternoon": "Good afternoon, friend. Pull up a chair.", "cevening": "Good evening, friend. Pull up a chair.",
    "cpuzzle": "And now, a small puzzle. Take your time. I'll wait.", "cdeed": "And here is one good turn for today.", "cbye": "And that is the last of the cup. Thank you for stopping in.",
    "bye": "And that is the good news, for now. Thank you for listening. Go and do somebody a good turn. Good night, and good cheer."}
TICKER = {"front", "people", "animals", "science", "health", "arts", "sports"}     # these open with the sound of a newsroom teletype

GLOOM = re.compile(r"\b(hurt|killed|dies|died|dead|deadly|death|fatal|shooting)\b", re.I)
FOREIGN = re.compile(r"\b(del|una|que|para|por|und|der|les|della|di)\b")
def on_air(rows, now):
    """Stories fit to read aloud, best first. A publisher that does not want AI is never read."""
    start = collections.Counter(r["s"][:60] for r in rows if r["s"])
    out = []
    for r in rows:
        if r["v"] != "good" or r.get("m") or r.get("h") or r.get("q") or r["topic"] in ("ai", "ufo") or GLOOM.search(r["t"]) or FOREIGN.search(r["t"]):
            continue
        s = r["s"]      # a summary is read only if it is whole and stands on its own
        if not (40 < len(s) < 230 and start[s[:60]] < 2 and re.search(r"[.!][”\"’')]*$", s) and not re.search(r"^(I|We|Welcome|Our|My|If you)\b|\bI\b|subscribe", s)):
            s = ""
        age = (now - dt.datetime.fromisoformat(r["d"].replace("Z", "+00:00"))).total_seconds() / 86400
        out.append(({"id": r["id"], "t": r["t"], "s": s, "u": r["u"], "pub": r["pub"], "topic": r["topic"], **({k: r[k] for k in "ab" if r.get(k)})}, r["r"] + .35 * r.get("b", 0) - .28 * age))
    return [r for r, _ in sorted(out, key=lambda x: -x[1])]

def spread(rows, n):
    """The best n, with no publisher twice in a row if that can be helped."""
    left, out = list(rows), []
    while left and len(out) < n:
        nxt = next((r for r in left if not out or r["pub"] != out[-1]["pub"]), left[0])
        out.append(nxt); left.remove(nxt)
    return out

def stations(rows):
    yes = {"front": rows, **{k: [r for r in rows if r["topic"] in t or k == "animals" and r.get("a")] for k, t in STATIONS.items()}}
    return {k: spread(v, 12) for k, v in yes.items()}

def warmest(rows, now):
    """For the Coffee Shop: the stories that warm you up, freshest and kindest first, no publisher or topic taking over a cup."""
    age = lambda r: (now - dt.datetime.fromisoformat(r["d"].replace("Z", "+00:00"))).total_seconds() / 86400
    left, out = sorted((r for r in rows if r.get("b")), key=lambda r: .45 * age(r) - r["b"]), []
    while left and len(out) < 12:
        cup = out[len(out) // 3 * 3:]       # the stories already in this cup
        nxt = next((r for r in left if r["pub"] not in [o["pub"] for o in cup] and [o["topic"] for o in cup].count(r["topic"]) < 2), left[0])
        out.append(nxt); left.remove(nxt)
    return out

def spoken(t):
    """Writing turned into something a voice can read."""
    big = r"(?:[ -](million|billion|trillion))?"
    for sign, unit in (("\\$", "dollars"), ("€", "euros"), ("£", "pounds")):
        t = re.sub(sign + r"(\d[\d,.]*\d|\d)" + big + r"(K\b)?", lambda m: f"{m[1]}{' ' + m[2] if m[2] else ''}{' thousand' if m[3] else ''} {unit[:-1] if m[0][1:] == '1' else unit}", t)
    t = re.sub(r"\bU\.S\.|\bUS\b", "U S", t); t = re.sub(r"\bJan\.(?= \d)", "January", t); t = re.sub(r"\bA\.I\.(['’]s)?", lambda m: "A I" + (m[1] or ""), t)
    t = re.sub(r"\b([WK][A-Z]{2,3})(?=\b|-)", lambda m: " ".join(m[1]), t)       # call letters
    t = re.sub(r"\b(VA|MIT|UCLA|BBC|NIH|EPA|FDA|DNA|RNA|ISS|GCJ|EV|EVs|TV|HIV|MRI|UK|EU|USC|LSU|OSU|ESPN|NIST|K-9)\b", lambda m: {"NIST": "Nist", "K-9": "K nine", "EVs": "E V's"}.get(m[1], " ".join(m[1])), t)
    t = re.sub(r"\.(org|news|net|life)\b", r" dot \1", re.sub(r"\.com\b", "", t)).replace("Xpress", " Express").replace("&", " and ").replace("%", " percent")
    t = re.sub(r"[“”\"*_|()\[\]]", " ", t); t = re.sub(r"\s[–—-]+\s|—|–(?!\d)", ", ", t); t = re.sub(r"(\d)–(\d)", r"\1 to \2", t)
    return re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s+", " ", t)).strip()

CREDIT = ("That word comes from {}.", "{} has the story.", "That from {}.", "So reports {}.")
def script(r):
    end = lambda x: x if re.search(r"[.!?]['’]?$", x) else x + "."
    pub = spoken(re.sub(r": .*", "", r["pub"]))          # "ScienceDaily: health" is just ScienceDaily
    said = CREDIT[0 if ", by " in pub else int(r["id"], 16) % len(CREDIT)].format(pub)
    return f"{end(spoken(r['t']))} {said}" + (f" {spoken(r['s'])}" if r["s"] else "")

def name(text):
    """A clip is named after everything that shapes it, so nothing is ever recorded twice."""
    return hashlib.sha1(json.dumps([text, VOICE, SPEED, SOUND, 1], sort_keys=True).encode()).hexdigest()[:16] + ".mp3"

def model():
    CACHE.parent.mkdir(exist_ok=True)
    for f, sha in FILES.items():
        p = CACHE.parent / f
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            with urllib.request.urlopen(RELEASE + f, timeout=120) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError(f"{f} is not the file we expect")
            p.write_bytes(data)
    from kokoro_onnx import Kokoro
    k = Kokoro(*(str(CACHE.parent / f) for f in FILES))
    return k, sum(k.get_voice_style(v) * w for v, w in VOICE.items()).astype("float32")

def ticker(sr, np):
    """About a second of teletype keys, quiet, made from scratch."""
    rnd, x = np.random.default_rng(1947), np.zeros(int(sr * 1.5))
    for i in range(13):
        n = int(sr * .03); at = int(sr * (.05 + i * .095 + rnd.uniform(0, .02))); t = np.arange(n) / sr
        x[at:at + n] += (.6 * rnd.normal(size=n) + np.sin(6.2832 * 1900 * t) + np.sin(6.2832 * 420 * t)) * np.exp(-t * 160) * rnd.uniform(.05, .09)
    return x

def record(jobs, out):
    """jobs: (text, wants the teletype, seconds of quiet at the end), most wanted first. Returns the names that now exist."""
    CACHE.mkdir(parents=True, exist_ok=True)
    have, todo = {n for n, *_ in jobs if (CACHE / n).exists()}, [j for j in jobs if not (CACHE / j[0]).exists()]
    if todo:
        try:
            import numpy as np, imageio_ffmpeg, wave
            k, voice = model(); began = time.time()
            for n, text, keys, rest in todo:
                if time.time() - began > BUDGET:
                    break
                x, sr = k.create(text, voice=voice, speed=SPEED, lang="en-us")
                x = np.concatenate(([ticker(sr, np)] if keys else []) + [np.zeros(int(sr * .08)), x.astype(float), np.zeros(int(sr * rest))])
                with tempfile.TemporaryDirectory() as d:
                    with wave.open(d + "/a.wav", "wb") as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
                    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", d + "/a.wav", "-af", SOUND, "-ar", "24000", "-ac", "1", "-b:a", "48k", "-map_metadata", "-1", d + "/a.mp3"], check=True, timeout=60)
                    shutil.move(d + "/a.mp3", CACHE / n)
                have.add(n)
        except Exception as e:
            print(f"No new recordings: {type(e).__name__}: {e}")
    air = out / "air"; shutil.rmtree(air, ignore_errors=True); air.mkdir(parents=True)
    for n in have:
        shutil.copy(CACHE / n, air / n)
    for p in CACHE.glob("*.mp3"):       # old stories are thrown away
        if p.name not in {j[0] for j in jobs}:
            p.unlink()
    print(f"Radio: {len(have)} of {len(jobs)} clips ready, {len(have & {j[0] for j in todo})} new")
    return have

def main(out):
    out = Path(out); rows = json.loads((out / "news.json").read_text())["items"]; jokes = json.loads((ROOT / "site" / "jokes.json").read_text())
    now = dt.datetime.now(dt.timezone.utc); fit = on_air(rows, now)
    dates = {r["id"]: r["d"] for r in rows}; plan = {**stations(fit), "coffee": warmest([{**r, "d": dates[r["id"]]} for r in fit], now)}
    job = lambda text, keys=False, rest=.7: (name(text + (" #ticker" if keys else "") + f" #{rest}"), text, keys, rest)
    lines = {k: job(v, k in TICKER, .3) for k, v in LINES.items()}
    stories = {r["id"]: (r, job(script(r))) for i in range(12) for v in plan.values() for r in v[i:i + 1]}     # the top of every station first
    fun = [(job(spoken(a), rest=.6), job(spoken(b), rest=1.0)) for a, b in jokes]
    deeds = [(d, job(spoken(d), rest=.9)) for d in json.loads((ROOT / "site" / "deeds.json").read_text())]
    jobs = list(dict.fromkeys(list(lines.values()) + [j for _, j in list(stories.values())[:30]] + [x for f in fun[:12] for x in f] + [j for _, j in stories.values()] + [j for _, j in deeds] + [x for f in fun for x in f]))
    have = record(jobs, out); clip = lambda j: j[0] if j[0] in have else ""
    (out / "radio.json").write_text(json.dumps({
        "stories": {i: {**r, "f": clip(j)} for i, (r, j) in stories.items()}, "stations": {k: [r["id"] for r in v] for k, v in plan.items()},
        "lines": {k: {"t": LINES[k], "f": clip(j)} for k, j in lines.items()}, "jokes": [[a, b, clip(x), clip(y)] for (a, b), (x, y) in zip(jokes, fun)], "deeds": [[d, clip(j)] for d, j in deeds]}, ensure_ascii=False, separators=(",", ":")))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "site")
