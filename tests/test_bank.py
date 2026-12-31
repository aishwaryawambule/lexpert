"""Does the bank hold advanced terms in many fields, and does a rough description lead to them? python3 tests/test_bank.py [folder of find.py]"""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor as Pool
F = os.path.join(sys.argv[1] if sys.argv[1:] else os.path.join(os.path.dirname(__file__), "..", "skills", "lexpert"), "find.py")
ADVANCED = {
 "computing": ["cache stampede", "backpressure", "linearizability", "idempotence", "tail latency", "circuit breaker", "event sourcing", "configuration drift", "race condition", "load shedding", "mutual exclusion"],
 "design": ["vertical rhythm", "kerning", "leading", "affordance", "progressive disclosure", "bento grid", "hysteresis"],
 "animation": ["overshoot", "squash and stretch", "easing", "stagger", "rubber-banding", "spring"],
 "audio": ["prosody", "sibilance", "phoneme", "formant", "timbre", "compression", "aliasing"],
 "medicine": ["radiculopathy", "sciatica", "paresthesia", "cauda equina syndrome", "intermittent claudication", "dyspnea", "tachycardia"],
 "law": ["indemnity", "force majeure", "estoppel", "habeas corpus", "tort", "fiduciary", "lien"],
 "finance": ["cost basis", "amortization", "hedge", "liquidity", "arbitrage", "short selling", "accrual"],
 "ai": ["ablation", "few-shot prompting", "quantization", "hallucination", "embedding", "fine-tuning"],
 "3d": ["PBR texture", "instanced grass", "volumetric fog", "GPU particles", "per-object motion blur", "HDR bloom", "ACES tone mapping", "cascaded shadow maps", "HDRI", "image-based lighting",
        "parallax occlusion mapping", "signed distance field", "temporal anti-aliasing", "UV mapping", "normal map", "ambient occlusion", "subsurface scattering", "screen space reflections", "LOD", "inverse kinematics"],
 "charts": ["small multiples", "reference line", "slopegraph", "sparkline", "bullet chart", "direct labeling", "colour ramp", "box plot"],
 "product": ["churn", "activation rate", "north star metric", "conversion funnel", "price anchoring", "jobs to be done", "cohort analysis"],
 "film": ["rack focus", "match cut", "J-cut", "key light", "shallow depth of field", "colour grading", "blocking", "B-roll"],
 "work": ["purpose limitation", "data minimisation", "constructive dismissal", "without prejudice", "burn rate", "working capital", "dollar-cost averaging"],
 "home": ["delayed onset muscle soreness", "progressive overload", "sleep hygiene", "autolyse", "bloom", "blind baking", "load-bearing wall", "damp proof course", "companion planting", "dart"],
 "other": ["fenestration", "dollying", "mise en place", "julienne", "legato", "gerrymander", "photosynthesis", "scansion", "belay", "cantilever", "chiaroscuro"],
}
ROUGH = [("many requests rebuild the same expired cache at once", "", ["cache stampede", "thundering herd"]),
 ("pain numbness going down the leg from nerve root in the lower back", "medicine", ["radiculopathy", "sciatica"]),
 ("goes past the end point then comes back and settles", "animation", ["overshoot", "spring", "pop in", "follow through", "back easing"]),
 ("space between two letters", "typography", ["kerning", "letter spacing", "tracking"]),
 ("rhythm stress and intonation of speech", "", ["prosody"]),
 ("server setup slowly becomes different from the saved config", "", ["configuration drift", "drift", "infrastructure as code"]),
 ("scroll resists and snaps back at the edge", "", ["rubber-banding"]),
 ("original price paid for shares used to work out profit for tax", "", ["cost basis", "basis", "tax basis"]),
 ("contract clause for events nobody can control", "law", ["force majeure", "act of god"]),
 ("strong light and dark contrast in a painting", "", ["chiaroscuro", "tenebrism"]),
 ("running the same operation twice has the same effect", "", ["idempotent", "idempotence", "idempotency"]),
 ("removing one part of the model to see how much it matters", "", ["ablation"]),
 # written before looking at what the bank says
 ("the page jumps around while it loads", "web", ["layout shift"]),
 ("customers leave without finishing the purchase", "business", ["cart abandonment", "abandon", "funnel", "drop-off"]),
 ("muscles hurt two days after the gym", "fitness", ["muscle soreness"]),
 ("moving the camera on a track towards the actor", "film", ["dolly", "tracking shot", "push in", "push-in"]),
 ("bread is dense because it did not rise long enough", "baking", ["underproof", "under-proof"]),
 ("rent deposit the landlord keeps for damage", "law", ["security deposit", "tenancy deposit"]),
 ("the assistant keeps talking when I interrupt it", "voice", ["barge-in", "interrupt"]),
 ("light beams visible in foggy air", "3d", ["volumetric", "god ray", "crepuscular"])]
run = lambda *a: subprocess.run([sys.executable, F, *a], capture_output=True, text=True).stdout
bad = 0
for (field, terms), out in zip(ADVANCED.items(), Pool(6).map(lambda kv: run("check", *kv[1]), ADVANCED.items())):
    miss = [t for t in terms if f"## {t}: found" not in out]
    bad += len(miss); print(f"{field:<10} {len(terms) - len(miss)}/{len(terms)}", "missing: " + ", ".join(miss) if miss else "")
hits = 0
for (text, field, want), out in zip(ROUGH, Pool(6).map(lambda r: run("search", r[0], *(["--field", r[1]] if r[1] else [])), ROUGH)):
    got = [l[2:].split(" [")[0].split(" (also")[0].lower() for l in out.splitlines() if l.startswith("- ")]
    ok = any(any(w in g for w in want) for g in got); hits += ok
    print("ok  " if ok else "MISS", text, "->", ", ".join(got[:6]) if not ok else next(g for g in got if any(w in g for w in want)))
print(f"advanced terms found: {sum(map(len, ADVANCED.values())) - bad} of {sum(map(len, ADVANCED.values()))}; rough descriptions solved: {hits}/{len(ROUGH)}")
with tempfile.TemporaryDirectory() as d:
    env = {**os.environ, "LEXPERT_FILE": d + "/w.md"}
    s = lambda *a: subprocess.run([sys.executable, F, *a], capture_output=True, text=True, env=env).stdout.strip()
    s("save", "Design", "kerning", "space between two letters"); s("save", "Voice", "prosody", "rhythm of speech"); s("save", "Design", "leading", "space between lines")
    assert s("save", "Design", "Kerning", "x").startswith("Already"); k = s("known")
    assert k.count("## Design") == 1 and k.index("leading") < k.index("## Voice"), k
    print("memory: ok")
sys.exit(bad > 4 or hits < 15)
