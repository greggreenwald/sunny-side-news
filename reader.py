"""Second opinion on each headline from a small open AI model that runs on the
build machine: no key, no bill. If anything about it fails, build.py carries on
with the word rules alone.
Model: MoritzLaurer/deberta-v3-base-zeroshot-v2.0 (MIT licence), pinned to one version."""
import hashlib, json, re, time, urllib.request
from pathlib import Path
from goodnews import judge, topic_of

ROOT = Path(__file__).parent
CACHE = ROOT / ".cache"
REPO = "https://huggingface.co/MoritzLaurer/deberta-v3-base-zeroshot-v2.0/resolve/8e7e5af5983a0ddb1a5b45a38b129ab69e2258e8/"
W = json.loads((ROOT / "weights.json").read_text())
MAX_SECONDS = 600

def _file(name):
    p = CACHE / name.replace("/", "_")
    if not p.exists():
        CACHE.mkdir(exist_ok=True)
        tmp = p.with_suffix(".part")
        urllib.request.urlretrieve(REPO + name, tmp)
        tmp.rename(p)
    return str(p)

def _ask(titles):
    """Chance that each statement in weights.json is true of each headline."""
    import numpy as np, onnxruntime as ort
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(_file("tokenizer.json"))
    tok.enable_padding(pad_id=0); tok.enable_truncation(96)
    ses = ort.InferenceSession(_file("onnx/model.onnx"))
    names, out, start = [i.name for i in ses.get_inputs()], {}, time.time()
    titles = sorted(titles, key=len)
    for a in range(0, len(titles), 9):
        if time.time() - start > MAX_SECONDS:
            print(f"Time limit: {len(titles) - a} headlines left to the word rules this time")
            break
        part = titles[a:a + 9]
        enc = tok.encode_batch([(t, h) for t in part for h in W["statements"]])
        feed = {"input_ids": np.array([e.ids for e in enc], "int64"), "attention_mask": np.array([e.attention_mask for e in enc], "int64"),
                "token_type_ids": np.array([e.type_ids for e in enc], "int64")}
        l = ses.run(None, {k: feed[k] for k in names})[0]
        l = np.exp(l - l.max(1, keepdims=True))
        p = (l / l.sum(1, keepdims=True))[:, 0].reshape(len(part), -1)
        out.update({t: [round(float(x), 3) for x in r] for t, r in zip(part, p)})
    return out

def combine(rules, p):
    """Blend the word rules with the model's answers. rules is judge()'s result."""
    from math import exp, log
    verdict, score, why = rules
    if score <= -5:                      # a word like "killed" is never overruled
        return "bad", 0.0, why
    odds = [log(min(max(x, .002), .998) / (1 - min(max(x, .002), .998))) / 3 for x in p]
    x = odds + [min(max(score, -5), 6) / 3, verdict == "good", verdict == "bad", 1]
    good, gloom = (1 / (1 + exp(-sum(a * b for a, b in zip(x, W[k])))) for k in ("weights", "gloom"))
    if good >= W["cut"]:
        return "good", round(2.2 * good, 2), why if verdict == "good" else "reads as good news"
    if gloom >= W["gloom_cut"]:
        return "bad", 0.0, why if verdict == "bad" else "reads as bad news"
    return "neutral", round(2.2 * good, 2), "not clearly good"

def score_all(asks):
    rules = [judge(*a) for a in asks]
    store = CACHE / "scores.json"
    key = lambda t: hashlib.sha1((W["version"] + t).encode()).hexdigest()[:16]
    try:
        old = json.loads(store.read_text()) if store.exists() else {}
    except ValueError:
        old = {}
    new = {a[0] for a, r in zip(asks, rules) if r[1] > -5 and key(a[0]) not in old}
    if new:
        old.update({key(t): p for t, p in _ask(new).items()})
    now = {key(a[0]): old.pop(key(a[0])) for a in asks if key(a[0]) in old}
    CACHE.mkdir(exist_ok=True)
    store.write_text(json.dumps({**dict(list(old.items())[-4000:]), **now}))   # newest last
    print(f"AI reader: {len(new)} new headlines read, {max(0, len(now) - len(new))} remembered")
    out = [combine(r, now[key(a[0])]) if key(a[0]) in now else (r[0], plain(r), r[2]) for a, r in zip(asks, rules)]
    # New AI tools and models count as good news here, unless the headline is gloomy.
    return [("good", 1.5, "new in AI") if o[0] == "neutral" and r[0] == "good" and LAUNCH.search(a[0]) and topic_of(a[0]) == "ai" else o
            for o, a, r in zip(out, asks, rules)]

LAUNCH = re.compile(r"^(introducing|announcing)\b|\b(launch(es|ed)?|releases|released|unveils|debuts|open-sources)\b", re.I)

def plain(r):
    return round(2.2 * min(max(r[1], 0), 6) / 6, 2)
