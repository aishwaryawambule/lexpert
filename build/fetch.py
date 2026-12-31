"""Download the open glossaries into a raw folder. Usage: python3 build/fetch.py RAW_DIR [small|wikipedia|topics|mesh|wiktionary ...]"""
import json, os, re, subprocess, sys, time, urllib.parse as q, urllib.request as u
from concurrent.futures import ThreadPoolExecutor as Pool

RAW = sys.argv[1]
WANT = sys.argv[2:] or ["small", "wikipedia", "mesh", "wiktionary"]
UA = {"User-Agent": "glossary-builder/1.0 (personal, low volume)"}
GH = "https://raw.githubusercontent.com/"
SMALL = {
    "nist.zip": "https://csrc.nist.gov/csrc/media/glossary/glossary-export.zip",
    "ml.html": "https://developers.google.com/machine-learning/glossary",
    "courts.html": "https://www.uscourts.gov/glossary",
    "anim.md": GH + "emilkowalski/skills/HEAD/skills/animation-vocabulary/SKILL.md",
    "anchors.md": GH + "LLM-Coding/Semantic-Anchors/HEAD/skill/semantic-anchor-translator/references/catalog.md",
    "blender.html": "https://docs.blender.org/manual/en/latest/glossary/index.html",
    "freecad.html": "https://wiki.freecad.org/Glossary",
    "postgres.html": "https://www.postgresql.org/docs/current/glossary.html",
    "otel.md": GH + "open-telemetry/opentelemetry.io/main/content/en/docs/concepts/glossary.md",
    "cncf.tgz": "https://codeload.github.com/cncf/glossary/tar.gz/refs/heads/main",
    **{f"at_{n}.md": GH + f"daniel-scrivner/agent-terminology/HEAD/skills/agent-terminology/references/{n}.md"
       for n in ("backend-systems", "ui-ux-typography", "game-feel-interaction", "agentic-engineering")},
}
REPOS = {"mdn": ("https://github.com/mdn/content", "files/en-us/glossary"),
         "k8s": ("https://github.com/kubernetes/website", "content/en/docs/reference/glossary")}

EXTRA = ["Bartending terminology", "Volleyball jargon", "Wine tasting descriptors", "Role-playing game terms", "Trampolining terms",
         "List of cooking techniques", "List of culinary knife cuts", "List of Go terms", "List of Italian musical terms used in English"]


def get(url, tries=4):
    for i in range(tries):
        try:
            return u.urlopen(u.Request(url, headers=UA), timeout=60).read()
        except Exception as e:
            if i == tries - 1:
                raise
            wait = getattr(e, "headers", None) and e.headers.get("Retry-After")   # the site says how long to wait
            time.sleep(min(int(wait), 120) if wait and wait.isdigit() else 5 * (i + 1))


def small():
    def one(kv):
        open(f"{RAW}/{kv[0]}", "wb").write(get(kv[1]))
    def repo(kv):
        d, (url, path) = f"{RAW}/{kv[0]}", kv[1]
        if not os.path.exists(d):
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", url, d], check=True)
            subprocess.run(["git", "-C", d, "sparse-checkout", "set", path], check=True)
    with Pool(8) as p:
        list(p.map(one, SMALL.items())); list(p.map(repo, REPOS.items()))
    return f"small: {len(SMALL)} files, {len(REPOS)} repos"


def wikipedia():
    # One request at a time: Wikipedia answers 429 to parallel ones. Progress is saved, so a rerun continues.
    api, path = "https://en.wikipedia.org/w/api.php?format=json&formatversion=2&", f"{RAW}/wikipedia.json"
    def call(x):
        time.sleep(1)
        return json.loads(get(api + x, tries=6))
    pages = json.load(open(path)) if os.path.exists(path) else {}
    titles = {p["title"] for p in call("action=query&list=allpages&apprefix=Glossary%20of&aplimit=500&apfilterredir=nonredirects")["query"]["allpages"]}
    for m in call("action=query&list=categorymembers&cmlimit=500&cmnamespace=0&cmtitle=Category:Wikipedia%20glossaries")["query"]["categorymembers"]:
        titles.add(m["title"])
    titles.update(EXTRA)
    todo = sorted(titles - set(pages))
    for i in range(0, len(todo), 10):
        cont = ""
        while True:
            d = call("action=query&prop=revisions&rvprop=content&rvslots=main&titles=" + q.quote("|".join(todo[i:i + 10])) + cont)
            for p in d["query"]["pages"]:
                if p.get("revisions"):
                    pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in d:
                break
            cont = "&" + q.urlencode(d["continue"])
        json.dump(pages, open(path, "w"))
    return f"wikipedia: {len(pages)} of {len(titles)} pages"


TOPICS = {   # Wikipedia category -> field words used in the bank
 "software, computing": "Software architecture|Software design patterns|Architectural pattern (computer science)|Software testing|Software engineering terminology|Software development process|Agile software development|Refactoring|Anti-patterns|Programming paradigms|Concurrency control|Concurrency (computer science)|Distributed computing problems|Distributed algorithms|Computer performance|Cache (computing)|Database theory|Data modeling|Data management|Database management systems|Application programming interfaces|Web development|Computer programming|Consistency models|Transaction processing|Version control|Software maintenance|Software quality|Programming idioms|Software metrics|Extreme programming|Software performance management|Software optimization",
 "servers, devops, cloud": "Site reliability engineering|Fault-tolerant computer systems|Reliability engineering|Configuration management|Cloud computing|Virtualization|Network performance|Load balancing (computing)|System administration|Software deployment|Disaster recovery|Backup|Computer networking|Network protocols|Network architecture|Queueing theory|High-availability cluster computing|Data warehousing|Data engineering|Continuous integration",
 "security": "Computer security|Cryptography|Computer security exploits|Authentication methods|Access control|Web security exploits|Computer access control|Identity management|Cryptographic protocols|Computer network security|Social engineering (security)|Malware|Privacy-enhancing technologies",
 "ai, machine learning": "Machine learning|Deep learning|Artificial neural networks|Natural language processing|Large language models|Prompt engineering|Information retrieval techniques|Computational linguistics|Natural language generation|Reinforcement learning|Computer vision|Image processing|Dimension reduction|Ensemble learning|Generative artificial intelligence|Artificial intelligence engineering|Semantics|Information extraction|Recommender systems|Knowledge representation",
 "statistics, data": "Statistical charts and diagrams|Data and information visualization|Statistical terminology|Design of experiments|Statistical tests|Regression analysis|Time series|Summary statistics|Cognitive biases|Data analysis|Regression with time series structure|Statistical deviation and dispersion|Causal inference|Survey methodology|Sampling (statistics)|Exploratory data analysis|Cartography|Infographics|Experimental bias",
 "design, ui, ux": "Graphical user interface elements|User interface techniques|User interfaces|Human–computer interaction|Usability|Graphic design|Design|Composition in visual arts|Color|Information architecture|Interaction design|User experience|Web design|Web accessibility|Accessibility|Color theory|Printing|Printing terminology|Packaging|Branding terminology|Communication design|Gestalt psychology|Perception|Visual perception|Ergonomics",
 "typography": "Typography|Digital typography|Typesetting",
 "audio, voice, speech": "Audio engineering|Sound recording|Audio effects|Speech synthesis|Speech processing|Speech recognition|Phonetics|Phonology|Prosody (linguistics)|Digital signal processing|Acoustics|Psychoacoustics|Microphone practices|Audio mixing|Music production|Sound|Telephony|Teleconferencing|Voice technology|Dialogue|Conversation analysis|Pragmatics",
 "animation, film, video": "Animation techniques|Cinematic techniques|Cinematography|Film editing|Film and video terminology|Television terminology|Visual effects|Special effects|Computer animation|Video processing|Compositing|Video editing|Film sound production|Stage lighting|Lighting|Filmmaking",
 "photography": "Photographic techniques|Photography|Science of photography",
 "3d, graphics, games": "3D computer graphics|3D rendering|Rendering (computer graphics)|Shading|Computer graphics|Video game terminology|Video game design|Video game gameplay|Global illumination algorithms|Texture mapping|Anti-aliasing algorithms|Computer graphics algorithms|Real-time computer graphics|Texture filtering|Virtual reality|Augmented reality|Motion capture|Visibility algorithms (computer graphics)|Video game graphics|Game design|Game artificial intelligence|3D modeling|Geometric algorithms|3D imaging|Color space|Digital geometry",
 "finance, investing": "Financial markets|Stock market|Technical analysis|Financial ratios|Investment|Fundamental analysis|Mathematical finance|Options (finance)|Share trading|Financial terminology|Financial risk|Corporate finance|Valuation (finance)|Bonds (finance)|Banking terms|Dividends|Derivatives (finance)|Mutual funds|Venture capital|Private equity|Portfolio theories|Credit|Loans|Payment systems|Insurance|Behavioral finance|Real estate terminology|Mortgage",
 "accounting, tax": "Accounting terminology|Accounting|Management accounting|Financial accounting|Taxation|Tax terms|Capital gains taxes|Inventory",
 "economics": "Economics terminology|Market (economics)|Pricing|Macroeconomics|Microeconomics",
 "law": "Legal terminology|Contract law|Contract clauses|Tort law|Intellectual property law|Property law|Evidence law|Legal doctrines and principles|Civil procedure|Corporate law|Labour law|Employment law|Consumer protection law|Copyright law|Patent law|Trademark law|Software licenses|Family law|Wills and trusts|Leasing|Real property law|Judicial remedies|Alternative dispute resolution",
 "privacy, data protection, law": "Information privacy|Data protection|Privacy law|Data laws",
 "medicine": "Medical signs|Symptoms and signs|Medical terminology|Medical diagnosis|Symptoms and signs: Nervous system|Physical examination|Medical tests|Pain|Physical therapy|Exercise physiology|Physical exercise|Nutrition|Sleep|Sleep medicine|Psychotherapy|Psychiatric assessment|Dentistry|Ophthalmology|Dermatologic terminology|Orthopedic clinical prediction rules|Human anatomy|Strength training|Medical imaging|Blood tests|Pregnancy",
 "marketing, business": "Marketing|Marketing techniques|Digital marketing|Search engine optimization|Business models|Business terms|Business process management|Project management|Project management techniques|Product management|Strategic management|E-commerce|Customer relationship management|Web analytics|Brand management|Marketing terminology|Advertising|Advertising techniques|Sales|Pricing strategies|Product development|Supply chain management|Logistics|Inventory management|Human resource management|Organizational behavior|Negotiation|Entrepreneurship|Social media|Retail processes and techniques|Personal selling|Consumer behaviour",
 "writing, storytelling": "Narrative techniques|Rhetorical techniques|Figures of speech|Literary terminology|Fiction-writing process|Poetic devices|Plot (narrative)|Style (fiction)|Screenwriting|Copywriting|Copy editing|Editing|Journalism terminology|Rhetoric|Public speaking|Translation|Theatrical techniques|Stage terminology",
 "music": "Musical terminology|Musical techniques|Harmony|Rhythm and meter",
 "cooking, food": "Cooking techniques|Culinary terminology|Food preparation techniques|Baking|Bread|Food science|Food preservation|Coffee preparation|Fermentation in food processing|Doughs|Sauces|Kitchenware|Food safety",
 "architecture, construction": "Architectural elements|Structural system|Construction|Building engineering|Interior design|Building materials|Plumbing|Electrical wiring|Building defects|Masonry|Roofs|Foundations (buildings and structures)|Heating, ventilation, and air conditioning|Thermal protection|Landscape architecture|Urban planning",
 "manufacturing, engineering": "Manufacturing|Quality control|Lean manufacturing|Mechanical engineering|Metalworking terminology|Woodworking|3D printing processes|3D printing|Casting (manufacturing)|Machining|Welding|Fasteners|Joinery|Woodworking joints|Surface finishing|Engineering tolerances|Failure analysis|Materials science|Metallurgical processes|Process engineering|Maintenance",
 "education, psychology": "Learning methods|Educational psychology|Psychological concepts|Motivation|Memory processes|Pedagogy|Educational assessment and evaluation|Cognitive psychology|Social psychology|Behavioral concepts|Emotion|Attention|Group processes",
 "art, fashion, craft": "Artistic techniques|Painting techniques|Visual arts terminology|Sewing|Textile arts|Fashion design|Drawing|Textile techniques|Woven fabrics|Knitting|Embroidery stitches|Sewing stitches|Pottery|Printmaking|Dance technique|Photographic processes|Artistic composition",
 "electronics, robotics": "Electronics terms|Electronic design|Printed circuit board manufacturing|Robotics|Robot control|Control theory|Sensors|Electric battery|Photovoltaics|Embedded systems|Automotive technologies|Vehicle dynamics|Bicycle parts",
 "gardening, farming": "Horticultural techniques|Horticulture|Gardening|Plant reproduction|Agronomy|Soil science|Irrigation|Permaculture",
 "sports": "Sports terminology|Association football terminology|Cricket terminology|Climbing terminology|Sports strategy|Cycling",
}


def topics():
    api, path = "https://en.wikipedia.org/w/api.php?format=json&formatversion=2&", f"{RAW}/topics.json"
    done = json.load(open(path)) if os.path.exists(path) else {}
    for field, cats in TOPICS.items():
        for c in cats.split("|"):
            if c in done:
                continue
            rows, cont = {}, ""
            for _ in range(6):   # up to about 1,500 pages of one topic
                time.sleep(0.6)
                d = json.loads(get(api + "action=query&generator=categorymembers&gcmnamespace=0&gcmlimit=250&prop=description&gcmtitle=" + q.quote("Category:" + c) + cont, tries=6))
                for p in d.get("query", {}).get("pages", []):
                    if p.get("description"):
                        rows[p["title"]] = p["description"]
                if "continue" not in d:
                    break
                cont = "&" + q.urlencode(d["continue"])
            done[c] = {"field": field, "rows": rows}
            json.dump(done, open(path, "w"))
    empty = [c for c, v in done.items() if not v["rows"]]
    return f"topics: {len(done)} topics, {sum(len(v['rows']) for v in done.values())} terms; empty: {empty}"


def names():
    """Other names people use for a topic page (Wikipedia redirects): 'cost basis' leads to its page."""
    api, path = "https://en.wikipedia.org/w/api.php?format=json&formatversion=2&", f"{RAW}/names.json"
    done = json.load(open(path)) if os.path.exists(path) else {}
    todo = sorted({t for v in json.load(open(f"{RAW}/topics.json")).values() for t in v["rows"]} - set(done))
    for i in range(0, len(todo), 50):
        part, cont = todo[i:i + 50], ""
        got = {t: [] for t in part}
        while True:
            time.sleep(0.6)
            d = json.loads(get(api + "action=query&prop=redirects&rdnamespace=0&rdlimit=500&titles=" + q.quote("|".join(part)) + cont, tries=6))
            for p in d["query"]["pages"]:
                got.setdefault(p["title"], []).extend(r["title"] for r in p.get("redirects", []))
            if "continue" not in d:
                break
            cont = "&" + q.urlencode(d["continue"])
        done.update(got)
        json.dump(done, open(path, "w"))
    return f"names: {sum(map(len, done.values()))} other names for {len(done)} pages"


def curl(url, name):
    subprocess.run(["curl", "-sSfL", "--compressed", "--retry", "3", "-o", f"{RAW}/{name}", url], check=True)
    return f"{name}: {os.path.getsize(f'{RAW}/{name}') >> 20} MB"


JOBS = {"small": small, "wikipedia": lambda: wikipedia() + "\n" + topics() + "\n" + names(), "topics": lambda: topics() + "\n" + names(), "names": names,
        "mesh": lambda: curl("https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc2027.xml", "mesh.xml"),
        "wiktionary": lambda: curl("https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz", "en.jsonl.gz")}

os.makedirs(RAW, exist_ok=True)
with Pool(4) as p:
    for name, f in [(n, p.submit(JOBS[n])) for n in WANT]:
        try:
            print(f.result(), flush=True)
        except Exception as e:
            print(f"FAILED {name}: {e}", flush=True)
