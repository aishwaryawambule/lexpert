"""Turn the raw glossaries into one searchable word bank. Usage: python3 build/build.py RAW_DIR OUT.db"""
import gzip, html, json, os, re, shutil, sqlite3, sys, tarfile, zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from glob import glob
import xml.etree.ElementTree as ET

# source: (name, licence, weight in search; hand-picked lists rank above broad dictionaries)
SOURCES = {
    "lexpert": ("lexpert list", "MIT", 1.5),
    "blender": ("Blender Manual Glossary", "CC BY-SA 4.0", 1.3),
    "freecad": ("FreeCAD Glossary", "CC BY 3.0", 1.0),
    "postgresql": ("PostgreSQL Glossary", "PostgreSQL Licence", 1.2),
    "opentelemetry": ("OpenTelemetry Glossary", "CC BY 4.0", 1.2),
    "agent-terminology": ("agent-terminology by Daniel Scrivner", "MIT", 1.5),
    "animation-vocabulary": ("Animation Vocabulary by Emil Kowalski", "MIT", 1.5),
    "semantic-anchors": ("Semantic Anchors", "Apache-2.0", 1.4),
    "cncf": ("CNCF Glossary", "CC BY 4.0", 1.3),
    "google-ml": ("Google ML Glossary", "CC BY 4.0", 1.3),
    "mdn": ("MDN Glossary", "CC BY-SA 2.5", 1.3),
    "kubernetes": ("Kubernetes Glossary", "CC BY 4.0", 1.2),
    "us-courts": ("US Courts Glossary", "public domain", 1.3),
    "nist": ("NIST Security Glossary", "public domain", 1.1),
    "mesh": ("MeSH 2027, US National Library of Medicine", "public domain, credit NLM", 1.1),
    "wikipedia": ("Wikipedia glossaries", "CC BY-SA 4.0", 1.1),
    "wikipedia-topics": ("Wikipedia", "CC BY-SA 4.0", 1.15),
    "wiktionary": ("Wiktionary via kaikki.org", "CC BY-SA 4.0", 0.9),
}
CAP = 420


def tidy(s, cap=CAP):
    s = re.sub(r"<(sup|ref)\b[^>]*>.*?</\1>|<[^>]+>", "", s or "", flags=re.S)
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    return s if len(s) <= cap else s[:cap].rsplit(" ", 1)[0] + " [more at source]"


def md(s):
    s = re.sub(r"\{\{<\s*glossary_tooltip[^>]*?text=\"([^\"]*)\"[^>]*>\}\}", r"\1", s)
    s = re.sub(r"\{\{\s*\w+\(\s*\"([^\"]*)\"(?:\s*,\s*\"([^\"]*)\")?[^)]*\)\s*\}\}", lambda m: m[2] or m[1], s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)|\{\{.*?\}\}", "", s)
    return re.sub(r"[*_`]{1,3}", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s))


def front(text):
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    head = dict(re.findall(r"^(\w+):[ \t]*(.+)$", m[1], re.M)) if m else {}
    paras = [p for p in re.split(r"\n\s*\n", m[2] if m else text) if p.strip() and not re.match(r"\s*(#|<!--|\{\{|!\[|>)", p)]
    return head, paras


def small(raw):
    rd = lambda f: open(f"{raw}/{f}", encoding="utf8", errors="ignore").read()
    at = {"backend-systems": "backend, computing", "ui-ux-typography": "design, ui, typography",
          "game-feel-interaction": "games, interaction, animation", "agentic-engineering": "ai, software testing"}
    for f, field in at.items():
        for t, m, ask in re.findall(r"^\| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", rd(f"at_{f}.md"), re.M):
            if t.strip() in ("Term", "---"):
                continue
            guess = "†" in t
            t = re.sub(r"\s*†|\s*\([^\x00-\x7f]+\)", "", t).strip()
            yield t, "", field, tidy(("(informal term) " if guess else "") + f"{m} Ask for: {ask}"), "agent-terminology", f"https://github.com/daniel-scrivner/agent-terminology/blob/main/skills/agent-terminology/references/{f}.md"
    for t, m in re.findall(r"^- \*\*(.+?)\*\* — (.+)$", rd("anim.md").split("## Glossary")[-1], re.M):
        yield t, "", "animation, motion, ui", tidy(md(m)), "animation-vocabulary", "https://github.com/emilkowalski/skills/blob/main/skills/animation-vocabulary/SKILL.md"
    field = ""
    for block in re.split(r"\n(?=##)", rd("anchors.md")):
        if block.startswith("## "):
            field = block[3:].split("\n")[0].lower()
        elif block.startswith("### "):
            aka = re.search(r"\*\*Also known as:\*\* (.+)", block); core = re.search(r"\*\*Core:\*\* (.+)", block)
            yield block[4:].split("\n")[0], md(aka[1]) if aka else "", field, tidy(md(core[1])) if core else "", "semantic-anchors", "https://llm-coding.github.io/Semantic-Anchors/"
    for m in re.finditer(r"<dl><dt>(.*?)</dt><dd>(.*?)</dd></dl>", rd("courts.html"), re.S):
        yield tidy(m[1]), "", "law, courts", tidy(m[2]), "us-courts", "https://www.uscourts.gov/glossary"
    for m in re.finditer(r'<h2 class="hide-from-toc" id="([^"]+)"[^>]*>(.*?)</h2>(.*?)(?=<h2 |\Z)', rd("ml.html"), re.S):
        p = [tidy(x) for x in re.findall(r"<p>(.*?)</p>", m[3], re.S)]
        p = next((x for x in p if len(x) > 25), "")
        if p:
            yield tidy(m[2]), "", "machine learning, ai", p, "google-ml", "https://developers.google.com/machine-learning/glossary#" + m[1]
    for e in json.load(zipfile.ZipFile(f"{raw}/nist.zip").open("glossary-export.json"))["parentTerms"]:
        d = [x["text"] for x in e.get("definitions") or [] if x.get("text")]
        ab = "; ".join(x["text"] for x in e.get("abbrSyn") or [] if x.get("text"))
        if d or ab:
            yield tidy(e["term"]), tidy(ab, 200), "security, cryptography", tidy(d[0]) if d else "Also written: " + tidy(ab, 200), "nist", e.get("link", "")
    for f in glob(f"{raw}/mdn/files/en-us/glossary/*/index.md") + glob(f"{raw}/mdn/files/en-us/glossary/*/*/index.md"):
        h, p = front(open(f, encoding="utf8").read())
        if p and h.get("title"):
            yield h["title"].strip("\"'"), "", "web, frontend, computing", tidy(md(p[0])), "mdn", "https://developer.mozilla.org/docs/" + h.get("slug", "")
    for f in glob(f"{raw}/k8s/content/en/docs/reference/glossary/*.md"):
        h, p = front(open(f, encoding="utf8").read())
        if p and h.get("title"):
            yield h["title"].strip("\"'"), "", "kubernetes, servers, cloud", tidy(md(p[0])), "kubernetes", "https://kubernetes.io/docs/reference/glossary/?all=true#term-" + h.get("id", "")
    with tarfile.open(f"{raw}/cncf.tgz") as t:
        for m in t:
            if re.search(r"/content/en/[^/_]+\.md$", m.name):
                h, p = front(t.extractfile(m).read().decode("utf8"))
                if p and h.get("title"):
                    yield h["title"].strip("\"'"), "", "cloud, servers, devops", tidy(md(p[0])), "cncf", "https://glossary.cncf.io/" + m.name.split("/")[-1][:-3]


def unwiki(s):
    s = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>|\[\[(?:File|Image):[^\]]*(?:\[\[[^\]]*\]\][^\]]*)*\]\]", "", s, flags=re.S | re.I)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[\[|\]\]", "", s)
    s = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", s)
    for _ in range(4):   # innermost templates first; keep the visible text of the ones that carry it
        s = re.sub(r"\{\{\s*(?:gli|glossary link(?: internal)?|gloss|em|strong|nowrap|vanchor|visible anchor|anchor text|char|lang\|[\w-]+|transl?\|[\w-]+|crossref|crossreference|abbr|math|mvar|var|tooltip|small|dfn|linktext|wikt-lang\|[\w-]+)\s*\|([^{}]*)\}\}",
                   lambda m: next((x for x in reversed(m[1].split("|")) if x.strip() and "=" not in x), ""), s, flags=re.I)
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    return re.sub(r"'{2,}", "", s)


def templates(text, names):
    """(name, body) for each {{name|...}}, matching nested braces."""
    for m in re.finditer(r"\{\{\s*(" + names + r")\s*\|", text, re.I):
        depth, i = 1, m.end()
        while depth and i < len(text) - 1:
            two = text[i:i + 2]
            depth += (two == "{{") - (two == "}}")
            i += 2 if two in ("{{", "}}") else 1
        yield m[1].lower(), re.sub(r"^\s*(?:1|content|term|defn)\s*=\s*", "", text[m.end():i - 2])


def wikipedia(raw):
    path = f"{raw}/wikipedia.json"
    if not os.path.exists(path):
        return
    for title, text in json.load(open(path)).items():
        if title.endswith("BDSM") or "Trump" in title:
            continue
        field = re.sub(r"^(Glossary of|List of)\s+|\s*(terms|terminology|jargon)\b|\s*\(.*?\)|:.*", "", title, flags=re.I).strip().lower()
        url, got = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_"), []
        text = re.split(r"\n==\s*(?:See also|References|Notes|External links|Bibliography)\s*==", text)[0]
        term = None
        for name, body in templates(text, r"term|defn|glossary term|glossary definition"):
            if name in ("term", "glossary term"):
                parts = [p for p in re.split(r"\|(?![^\[]*\]\])(?![^{]*\}\})", body)]
                shown = next((p.split("=", 1)[1] for p in parts if re.match(r"\s*(content|2)\s*=", p)), None) or next((p for p in parts if not re.match(r"\s*\w+\s*=", p)), parts[0])
                term = tidy(unwiki(shown), 90) or tidy(unwiki(parts[0]), 90)
            elif term:
                got.append((term, tidy(unwiki(re.sub(r"\|\s*(?:no|id|style|class)\s*=[^|]*$", "", body)))))
                term = None
        if len(got) < 5:
            text = unwiki(text.replace("'''", "\x01")).replace("\x01", "'''")
            got = [(tidy(unwiki(a), 90), tidy(unwiki(b))) for a, b in
                   re.findall(r"^;\s*(.+?)\s*\n(?:\s*\n)?:+\s*(.+)$", text, re.M)
                   + re.findall(r"^;\s*([^:\n]{2,80}?)\s*:\s*(.+)$", text, re.M)
                   + re.findall(r"^\*+\s*'''(.+?)'''\s*[:–—-]*\s*(.+)$", text, re.M)
                   + re.findall(r"^'''(.+?)'''\s*[:–—-]+\s*(.+)$", text, re.M)
                   + re.findall(r"^={3,4}\s*(.+?)\s*={3,4}\s*\n+([^=\n{|*].+)$", text, re.M)
                   + re.findall(r"^\|\s*'*([^|\n]{2,80}?)'*\s*(?:\|\||\n\|)\s*([^|\n]{15,}).*$", text, re.M)]
        for t, m in got:
            t, m = t.strip(" .:;'\""), m.lstrip(" :;,–—-")
            if t and len(m) > 12 and not re.search(r"\[\[|\]\]|\{\{|\}\}|[a-z]+=", t):
                yield t, "", field, m, "wikipedia", url


NOT_TERMS = re.compile(r"\b(company|corporation|firm|organi[sz]ation|association|institute|agency|bank in|magazine|journal|newspaper|book|novel|album|song|film by|series|person|engineer|scientist|economist|lawyer|author|politician|born|\d{4}[–-]|conference|award|university|school|website|brand|case|act of|legislation|treaty)\b", re.I)

PEOPLE = re.compile(r"""\(born \d{4}|\((c\. )?\d{4}\s?[–-]\s?\d{2,4}\)|^(\w+-)?(American|British|English|Scottish|Welsh|Irish|Canadian|Australian|New Zealand|French|German|Italian|Spanish|Portuguese|Dutch|Belgian|Swiss|Austrian|Swedish|Norwegian|Danish|Finnish|Polish|Russian|Ukrainian|Hungarian|Czech|Greek|Turkish|Israeli|Iranian|Indian|Pakistani|Chinese|Japanese|Korean|Brazilian|Mexican|Argentine|South African|Nigerian|Egyptian|Soviet)\b[\w\s,/&-]*\b(academic|scholar|professor|economist|psychologist|philosopher|linguist|engineer|scientist|researcher|physician|surgeon|dentist|lawyer|judge|jurist|politician|author|writer|journalist|poet|novelist|playwright|actor|actress|director|filmmaker|photographer|painter|artist|sculptor|designer|architect|composer|musician|singer|dancer|choreographer|chef|baker|businessman|businesswoman|businessperson|entrepreneur|executive|inventor|programmer|developer|mathematician|statistician|physicist|chemist|biologist|botanist|geologist|historian|theologian|activist|athlete|footballer|cricketer|cyclist|climber|industrialist|merchant|banker|trader|investor|educator|teacher|pilot|astronaut|sociologist|anthropologist|critic|translator|editor|publisher|weaver|potter|geographer|therapist|psychiatrist|nutritionist|horticulturist|gardener)s?\b|\b(American|British|English|Scottish|Welsh|Irish|Canadian|Australian|New Zealand|French|German|Italian|Spanish|Portuguese|Dutch|Belgian|Swiss|Austrian|Swedish|Norwegian|Danish|Finnish|Polish|Russian|Ukrainian|Hungarian|Czech|Greek|Turkish|Israeli|Iranian|Indian|Pakistani|Chinese|Japanese|Korean|Brazilian|Mexican|Argentine|South African|Nigerian|Egyptian|Soviet) [\w\s-]*(company|corporation|manufacturer|retailer|publisher|bank|startup|firm|brand|magazine|newspaper|organi[sz]ation|association|university)\b|^(\w+ )?(company|corporation) (based|in|from)\b""", re.I)   # "American psychologist", "German bank"


def topics(raw):
    if not os.path.exists(f"{raw}/topics.json"):
        return
    other = json.load(open(f"{raw}/names.json")) if os.path.exists(f"{raw}/names.json") else {}
    for c in json.load(open(f"{raw}/topics.json")).values():
        for t, m in c["rows"].items():
            if len(m) > 14 and not NOT_TERMS.search(m) and not PEOPLE.search(m) and not re.match(r"(List|Outline|History|Index|Comparison|Timeline|Glossary) of|\d", t) and not m.startswith(("Topics referred", "Overview of", "Wikimedia")):
                aka = [a for a in other.get(t, []) if len(a) < 45 and a.lower() != t.lower()][:40]
                yield re.sub(r"\s*\([^)]*\)$", "", t), "; ".join(aka), c["field"], tidy(m), "wikipedia-topics", "https://en.wikipedia.org/wiki/" + t.replace(" ", "_")


def mesh(raw):
    area = {"A": "anatomy", "B": "organisms", "C": "diseases, symptoms", "D": "drugs, chemicals", "E": "tests, treatment, procedures",
            "F": "psychology, psychiatry", "G": "physiology", "H": "sciences", "I": "society, education", "J": "technology, food", "L": "information", "N": "health care"}
    for _, r in ET.iterparse(f"{raw}/mesh.xml"):
        if r.tag != "DescriptorRecord":
            continue
        name = r.findtext("DescriptorName/String"); note = ""
        for c in r.iter("Concept"):
            if c.get("PreferredConceptYN") == "Y":
                note = c.findtext("ScopeNote") or ""
        aka = {t.findtext("String") for t in r.iter("Term")} - {name}
        heads = {(t.text or " ")[0] for t in r.iter("TreeNumber")}
        if not (heads and heads <= {"Z", "V", "M", "K"}):
            field = ", ".join(["medicine"] + [area[h] for h in sorted(heads) if h in area])
            yield name, tidy("; ".join(sorted(aka)), 500), field, tidy(note), "mesh", "https://meshb.nlm.nih.gov/record/ui?ui=" + r.findtext("DescriptorUI")
        r.clear()


NOISE = re.compile(r"English|Terms|terms|Pages|Entries|Requests|translations|People|people|language|Wiktionary|etym|Quotation|Undetermined|Rhymes|Regional|names|script|template|parameter|maintenance|\d")
BROAD = {"sciences", "natural-sciences", "physical-sciences", "human-sciences", "lifestyle", "hobbies", "heading", "location", "region", "country", "human", "states"}
SKIP = {"obsolete", "archaic", "vulgar", "offensive", "ethnic", "slur", "form-of", "alt-of", "misspelling", "dated", "historical", "rare", "nonstandard", "plural", "abbreviation-of"}


def wiktionary(raw):
    with gzip.open(f"{raw}/en.jsonl.gz", "rt", encoding="utf8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("pos") not in ("noun", "verb", "adj", "adv", "phrase", "prep_phrase", "abbrev", "name", "proverb"):
                continue
            word_syn = [x["word"] for x in d.get("synonyms", []) if x.get("word")]
            for s in d.get("senses", []):
                if not s.get("glosses") or SKIP & set(s.get("tags", [])):
                    continue
                top = [t for t in s.get("topics", []) if t not in BROAD]
                cats = [c if isinstance(c, str) else c.get("name", "") for c in s.get("categories", []) + d.get("categories", [])]
                top += [c.lower() for c in cats if c and not NOISE.search(c) and c.lower() not in top][:4]
                if not top:   # no field given: keep long or many-word nouns so "check" can confirm them; search leaves them out
                    if d["pos"] != "noun" or len(d["word"]) < 8 or d["word"][0].isupper():
                        continue
                    top = ["general dictionary"]
                syn = [x["word"] for x in s.get("synonyms", []) if x.get("word")] or (word_syn if len(d["senses"]) == 1 else [])
                yield (d["word"], tidy("; ".join(syn[:10]), 200), ", ".join(top).replace("-", " "), tidy(s["glosses"][-1]), "wiktionary",
                       "https://en.wiktionary.org/wiki/" + d["word"].replace(" ", "_") + "#English")


def own(raw):
    """The project's own list, data/terms/*.tsv: term, other names, field, meaning, link."""
    for f in sorted(glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "terms", "*.tsv"))):
        for line in open(f, encoding="utf8"):
            if line.strip():
                term, aka, field, meaning, link = (line.rstrip("\n").split("\t") + [""])[:5]
                yield term, aka, field, meaning, "lexpert", link


def more(raw):
    for name, field, url in (("blender", "3d, graphics, animation", "https://docs.blender.org/manual/en/latest/glossary/index.html"),
                             ("freecad", "3d modelling, cad, engineering", "https://wiki.freecad.org/Glossary"),
                             ("postgres", "databases, software, computing", "https://www.postgresql.org/docs/current/glossary.html")):
        text = open(f"{raw}/{name}.html", encoding="utf8", errors="ignore").read()
        for a, b in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", text, re.S):
            term, meaning = tidy(a).rstrip("¶# "), tidy(b)
            short = re.fullmatch(r"(.+?) \(([A-Z][\w/]{1,9})\)", term)
            if 2 < len(term) < 60 and len(meaning) > 20:
                yield short[1] if short else term, short[2] if short else "", field, meaning, "postgresql" if name == "postgres" else name, url
    for b in re.split(r"\n(?=### )", open(f"{raw}/otel.md", encoding="utf8").read())[1:]:
        head, _, body = b.partition("\n")
        yield head[4:].strip(), "", "observability, servers, devops", tidy(md(re.split(r"\n\s*\n", body.strip())[0])), "opentelemetry", "https://opentelemetry.io/docs/concepts/glossary/"


PARTS = {"small": ("agent-terminology", "animation-vocabulary", "semantic-anchors", "cncf", "google-ml", "mdn", "kubernetes", "us-courts", "nist"),
         "more": ("blender", "freecad", "postgresql", "opentelemetry"), "own": ("lexpert",), "wikipedia": ("wikipedia",),
         "topics": ("wikipedia-topics",), "mesh": ("mesh",), "wiktionary": ("wiktionary",)}


def collect(name, raw):
    seen, out = set(), []
    for r in globals()[name](raw):
        k = (r[0].lower(), r[3][:60].lower(), r[4])
        if r[0] and k not in seen:
            seen.add(k); out.append(r)
    return name, out


if __name__ == "__main__":
    # build.py RAW_DIR OUT.db            the whole bank
    # build.py RAW_DIR OUT.db own more   only these parts, renewed inside the bank that is already there
    raw, out, parts = sys.argv[1], sys.argv[2], sys.argv[3:] or list(PARTS)
    tmp = out + ".new"
    if os.path.exists(tmp):
        os.remove(tmp)
    if sys.argv[3:]:
        shutil.copyfile(out, tmp)
    db = sqlite3.connect(tmp)
    if sys.argv[3:]:
        for p in parts:
            db.executemany("DELETE FROM entry WHERE rowid IN (SELECT rowid FROM entry WHERE source = ?)", [(x,) for x in PARTS[p]])
        db.executescript("DROP TABLE name; DELETE FROM source;")
    else:
        db.executescript("""CREATE TABLE source(id TEXT PRIMARY KEY, name TEXT, licence TEXT, weight REAL);
            CREATE VIRTUAL TABLE entry USING fts5(term, aliases, field, meaning, source UNINDEXED, url UNINDEXED, tokenize='porter unicode61');""")
    db.executemany("INSERT INTO source VALUES(?,?,?,?)", [(k, *v) for k, v in SOURCES.items()])
    with ProcessPoolExecutor(4) as p:
        for f in as_completed([p.submit(collect, n, raw) for n in parts]):
            name, rows = f.result()
            db.executemany("INSERT INTO entry VALUES(?,?,?,?,?,?)", rows)
            print(f"{name}: {len(rows)}", flush=True)
    db.executescript("""CREATE TABLE name AS SELECT lower(term) AS k, rowid AS id FROM entry; """)
    db.executemany("INSERT INTO name VALUES(?,?)", [(a.strip().lower(), i) for i, al in db.execute("SELECT rowid, aliases FROM entry WHERE aliases != ''").fetchall() for a in al.split(";") if a.strip()])
    db.execute("INSERT INTO name SELECT replace(k, '-', ' '), id FROM name WHERE k LIKE '%-%'")   # 'dead letter queue' finds 'dead-letter queue'
    db.execute("CREATE INDEX name_k ON name(k)")
    db.execute("PRAGMA user_version = 1")   # raise it, here and in find.py, when a new bank is released
    db.commit()
    for s, n in db.execute("SELECT source, count(*) FROM entry GROUP BY 1 ORDER BY 2 DESC"):
        print(f"  {n:>7}  {s}")
    db.execute("VACUUM"); db.close()
    os.replace(tmp, out)   # the old bank stays usable until the new one is complete
    print(f"{out}: {os.path.getsize(out) >> 20} MB")
