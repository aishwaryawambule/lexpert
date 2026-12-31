#!/usr/bin/env python3
"""Look up expert terms in the local word bank. Lookups stay on this computer; only `setup` uses the internet.

  find.py search "rough words" ["other words" ...] [--field medicine] [-n 12]
  find.py check "term" ["term" ...]        is it a real term, and what does it mean
  find.py fields [part of a name]          which fields the bank knows
  find.py known                            words the person already has
  find.py save "topic" "term" "meaning"    remember a word
  find.py forget "term"                    take a word out again
  find.py setup                            download the word bank, or a newer one (about 110 MB, 305 MB unpacked)
"""
import argparse, gzip, hashlib, os, re, sqlite3, sys, urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
# The bank and the saved words live outside the skill's folder, so an update never deletes them. A copy beside this file wins.
HOME = os.environ.get("LEXPERT_HOME") or os.path.join(os.path.expanduser("~"), ".lexpert")


def beside(name):
    here = os.path.join(HERE, name)
    return here if os.path.exists(here) else os.path.join(HOME, name)


BANK = beside("terms.db")
MINE = os.environ.get("LEXPERT_FILE") or beside("my-words.md")
URL = os.environ.get("LEXPERT_URL", "https://github.com/aishwaryawambule/lexpert/releases/download/v0.0.1/terms.db.gz")
SHA256, SIZE = "ecde0edcd6644f3d5cb26d43fb9a3b1b619edb56e418c7ad912355976eb51167", 107537186
VERSION = 1   # of the word bank, kept in the file itself (PRAGMA user_version); raise it when a new bank is released
STOP = set("""a about after all also am an and any are as at be because been before being but by can cannot could did do does doing dont for from get gets
give go goes going got had has have having he her here him his how i if in into is it its just kind let like make makes many me more most my need needs
no not of off on one only or other our out over see so some something than that the their them then there these they thing this those to too up us very
want was way we well were what when where which while who why will with would you your""".split())


MISSING = f'The word bank is not on this computer yet. Download it once (about 110 MB, 305 MB on disk): python3 "{os.path.abspath(__file__)}" setup'


OLD = f'A newer word bank is out, with more terms. Update it (about 110 MB): python3 "{os.path.abspath(__file__)}" setup'


def old():
    db = sqlite3.connect(f"file:{BANK}?mode=ro", uri=True)
    try:
        return db.execute("PRAGMA user_version").fetchone()[0] < VERSION
    except sqlite3.DatabaseError:   # a broken file is replaced too
        return True
    finally:
        db.close()


def bank():
    if not os.path.exists(BANK):
        sys.exit(MISSING)
    return sqlite3.connect(f"file:{BANK}?mode=ro", uri=True)


def setup(a):
    if os.path.exists(BANK) and not old():
        print(f"The newest word bank is already here: {BANK}"); return
    os.makedirs(HOME, exist_ok=True)
    part, new, seen, got = BANK + ".gz.part", BANK + ".new", hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "lexpert"}), timeout=60) as r, open(part, "wb") as f:
            for block in iter(lambda: r.read(1 << 20), b""):
                before, got = got, got + len(block)
                f.write(block); seen.update(block)
                if got * 4 // SIZE > before * 4 // SIZE:
                    print(f"{got * 100 // SIZE}%", flush=True)
        if seen.hexdigest() != SHA256:
            sys.exit("The download is damaged or is not the expected file, so it was not used. Run setup again.")
        with gzip.open(part) as f, open(new, "wb") as out:
            for block in iter(lambda: f.read(1 << 20), b""):
                out.write(block)
        os.replace(new, BANK)
        print(f"Ready: {BANK}")
    except OSError as e:
        sys.exit(f"The download did not finish: {e}\nCheck the connection and run setup again.")
    finally:
        for p in (part, new):
            if os.path.exists(p):
                os.remove(p)


def words(s):
    return [w for w in re.findall(r"[^\W_]+", s.lower()) if w not in STOP and (len(w) > 1 or w.isdigit())]


def show(term, aliases, field, meaning, source, url, extra=""):
    aka = f" (also: {aliases[:90]})" if aliases else ""
    print(f"- {term}{aka} [{field[:60]}]{extra}\n    {meaning or 'Meaning is at the link.'}\n    {source}{' ' + url if url else ''}")


def search(a):
    db, seen, total = bank(), set(), 0
    for text in a.text:
        ws = list(dict.fromkeys(words(text)))
        if not ws:
            continue
        q = "(" + " OR ".join(f'"{w}"' for w in ws) + ') NOT field : "general dictionary"'
        if a.field:
            q = f"({q}) AND field : (" + " OR ".join(f'"{w}"' for w in re.findall(r"\w+", a.field)) + ")"
        rows = db.execute("""SELECT t.term, t.aliases, t.field, t.meaning, s.name, t.url, bm25(entry, 4.0, 3.0, 0.5, 1.0) * s.weight AS r
            FROM entry t JOIN source s ON s.id = t.source WHERE entry MATCH ? ORDER BY r LIMIT 400""", (q,)).fetchall()
        def score(r):   # an entry that covers more of the words beats one that repeats a rare word
            body = " ".join(r[:4]).lower()
            return r[6] * (sum(w[:5] in body for w in ws) / len(ws)) ** 1.5
        print(f'## "{text}"' + (f" in {a.field}" if a.field else ""))
        n = 0
        for r in sorted(rows, key=score):
            k = r[0].lower()
            if k in seen:
                continue
            seen.add(k); show(*r[:6]); n += 1
            if n == a.n:
                break
        if not n:
            print("  nothing found; try other words" + (" or drop --field" if a.field else ""))
        total += n
    return total


def check(a):
    db = bank()
    for t in a.text:
        k = t.lower().strip()
        forms = {k, k.replace("-", " "), k.replace(" ", "-"), k.rstrip("s"), k + "s"}
        rows = db.execute(f"""SELECT DISTINCT t.term, t.aliases, t.field, t.meaning, s.name, t.url FROM name n JOIN entry t ON t.rowid = n.id JOIN source s ON s.id = t.source
            WHERE n.k IN ({','.join('?' * len(forms))}) ORDER BY t.meaning = '', lower(t.term) != ?, s.weight DESC""", list(forms) + [k]).fetchall()
        if not rows:
            phrase = '"' + " ".join(re.findall(r"\w+", k)) + '"'
            rows = db.execute("""SELECT t.term, t.aliases, t.field, t.meaning, s.name, t.url FROM entry t JOIN source s ON s.id = t.source
                WHERE entry MATCH ? ORDER BY bm25(entry, 4.0, 3.0, 0.5, 1.0) LIMIT 3""", (f"{{term aliases}} : {phrase}",)).fetchall() if phrase != '""' else []
            print(f"## {t}: " + ("no entry of its own; closest" if rows else "NOT IN THE BANK"))
        else:
            print(f"## {t}: found")
        if a.field:
            f = [w[:5] for w in a.field.lower().split()]; near = [r for r in rows if any(w in r[2].lower() for w in f)]
            if not near:   # maybe it sits inside a longer entry of that field
                near = db.execute("""SELECT t.term, t.aliases, t.field, t.meaning, s.name, t.url FROM entry t JOIN source s ON s.id = t.source WHERE entry MATCH ?
                    ORDER BY bm25(entry, 4.0, 3.0, 0.5, 1.0) LIMIT 3""", ('{term aliases} : "' + " ".join(re.findall(r"\w+", k)) + '" AND field : (' + " OR ".join(f'"{w}"' for w in re.findall(r"\w+", a.field)) + ")",)).fetchall()
            if not near:
                print(f"  (no entry in {a.field}; these are from other fields)")
            rows = near or rows
        for r in rows[:a.n if a.n != 12 else 3]:
            show(*r)


def fields(a):
    from collections import Counter
    c = Counter()
    for f, n in bank().execute("SELECT field, count(*) FROM entry GROUP BY 1"):
        for x in f.split(", "):
            c[x] += n
    part = " ".join(a.text).lower()
    print(", ".join(f"{k} ({v})" for k, v in c.most_common() if part in k and v >= (1 if part else 150)))


def known(a):
    print(open(MINE, encoding="utf8").read() if os.path.exists(MINE) else "No saved words yet.")
    if not os.path.exists(BANK):
        print(MISSING)
    elif old():
        print(OLD)


def save(a):
    if len(a.text) != 3:
        sys.exit('Use: save "topic" "term" "meaning"')
    topic, term, meaning = (re.sub(r"\s+", " ", x).strip() for x in a.text)
    lines = open(MINE, encoding="utf8").read().splitlines() if os.path.exists(MINE) else ["# My words"]
    if any(l.lower().startswith(f"- **{term.lower()}**") for l in lines):
        print(f"Already saved: {term}"); return
    head = f"## {topic.capitalize()}"
    if head not in lines:
        lines += ["", head]
    i = lines.index(head) + 1
    while i < len(lines) and lines[i].startswith("- "):
        i += 1
    lines.insert(i, f"- **{term}**: {meaning}")
    os.makedirs(os.path.dirname(os.path.abspath(MINE)), exist_ok=True)
    with open(MINE, "w", encoding="utf8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Saved: {term}")


def forget(a):
    lines = open(MINE, encoding="utf8").read().splitlines() if os.path.exists(MINE) else []
    gone = tuple(f"- **{t.lower()}**" for t in a.text)
    keep = [l for l in lines if not (gone and l.lower().startswith(gone))]
    if len(keep) < len(lines):
        with open(MINE, "w", encoding="utf8") as f:
            f.write("\n".join(keep) + "\n")
    print(f"Removed: {len(lines) - len(keep)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["search", "check", "fields", "known", "save", "forget", "setup"])
    p.add_argument("text", nargs="*"); p.add_argument("--field", default=""); p.add_argument("-n", type=int, default=12)
    a = p.parse_args()
    if a.do in ("search", "check") and not a.text:
        p.error("give at least one word or phrase in quotes")
    globals()[a.do](a)
