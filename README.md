# lexpert

**Say it like an expert.**

You know what you want, but not what experts call it. Type your rough message, and this skill for AI coding assistants gives you the expert terms, asks what you left out, and writes the request a senior person in that field would send.

It works in any field: software, design, animation, audio, medicine, law, money, film, cooking and more.

![Lexpert's answer to "my website jumps around while it is loading and people click the wrong button": five expert terms with sources, such as Cumulative Layout Shift, three questions, a better request to copy, and a list of what was added](docs/web.png)

You get:

- **Expert words**: 3 to 7 terms, what each one means, why it fits, and a source link
- **You didn't say**: up to 3 questions whose answers would change the work
- **Better request**: one message to copy, with what to check first, what must not change, and how to know it is done
- **I added**: what it put in that you did not ask for, so you can take it out

Nothing is built until you say yes. It remembers the words it has taught you and does not teach them twice.

### More examples

Click one to open it.

<details><summary><b>Food</b>: my homemade bread is dense and the top always cracks</summary>

![Lexpert's answer about dense bread: underproofing, blowout, low hydration and underdeveloped gluten, each with a home check](docs/food.png)
</details>

<details><summary><b>Health</b>: my knee hurts when I go down stairs, what do I tell the doctor</summary>

![Lexpert's answer about knee pain: warning signs first, then words such as anterior knee pain and effusion, and a message to fill in for the doctor](docs/health.png)
</details>

<details><summary><b>Money</b>: my small shop makes sales every day but there is never money left at the end of the month</summary>

![Lexpert's answer about a shop with no cash left: owner's drawings, thin gross margin, break-even point, long cash conversion cycle and shrinkage](docs/money.png)
</details>

<details><summary><b>Animation</b>: make the logo animation smooth and premium</summary>

![Lexpert's answer about a logo animation: linear motion, jank, orchestration and follow-through](docs/animation.png)
</details>

The words in these pictures are what lexpert wrote, unedited. The frame around them was added.

## Install

Easiest: paste this one line into your terminal (not into the assistant's chat prompt):

```
claude plugin marketplace add aishwaryawambule/lexpert && claude plugin install lexpert@lexpert
```

Or, inside your assistant, type these two commands one at a time, pressing Enter after each. Pasted together, they run as one command and nothing is installed.

First:

```
/plugin marketplace add aishwaryawambule/lexpert
```

Second:

```
/plugin install lexpert@lexpert
```

Then start a new session. If `/lexpert` does not appear, type `/lexpert:lexpert`.

Or copy the skill by hand:

```
git clone https://github.com/aishwaryawambule/lexpert
mkdir -p ~/.claude/skills && cp -R lexpert/skills/lexpert ~/.claude/skills/
```

The first time, it asks to download the word bank: about 110 MB, 305 MB on disk. The file is checked against a fixed fingerprint before it is used. You can say no, and the skill then works from the assistant's own knowledge and the web. It needs Python 3 and nothing else.

## Where are the words?

![Bar chart of the number of different expert terms in the word bank for each group of fields](docs/bank.png)

- **The whole word bank** is one SQLite file, too big for the file list here. It is attached to the [latest release](https://github.com/aishwaryawambule/lexpert/releases/latest) as `terms.db.gz`, and the skill downloads it for you. It holds 715,714 records: about 392,000 different expert terms, plus everyday words.
- **The terms written for lexpert** are in [data/terms](data/terms): 4,410 terms that the open glossaries lacked or barely covered, in plain text you can read here.

Most of the bank comes from open sources, such as Wiktionary, Wikipedia and the US National Library of Medicine. See [CREDITS.md](CREDITS.md). The 4,410 terms in `data/terms` were written by an AI model and checked by a second AI model, not by human experts, and most were not looked up one by one. If one is wrong or missing, please open an issue.

## Where things are kept

- Word bank: `~/.lexpert/terms.db`
- Words it has taught you: `~/.lexpert/my-words.md`, a plain text file you can edit

Updating the skill does not touch them. To remove everything, delete the skill and that folder. Set `LEXPERT_HOME` to use another folder.

Word bank lookups happen on your computer. The assistant sees your message, as it does in any chat. If the bank lacks a term, the skill tells the assistant to search the web with only the term, the field and the country, not your message.

## What it does and does not do

- **The bank is large but uneven.** It holds about 392,000 different terms that belong to a field, and about 521,000 words in all. Medicine and science are the strongest. Food, language and law are the smallest. In a check of 438 common expert terms from many fields, 32 were missing and were then added, so expect gaps in less common ones.
- **It matches words, not meaning.** A rough description finds the term only if it shares words with the entry. In our test it found the right term for 19 of 20 rough descriptions, some of them only after plainer meanings were added. The assistant suggests terms first, and the bank is used to check them.
- **It writes a clearer request. Better finished work is not proven.** In a small blind test on 5 messages, two AI judges preferred its answers in 9 of 10 comparisons, but found them harder to read than plain answers. When animations were built from a rough message and from the better request, one person choosing blind picked one of each.
- **It costs tokens.** Two real runs used about 25,000 and 30,000 tokens each, mostly for looking at the project, and more in a long chat. Use it for big or unclear tasks, not for "make this button blue".
- **It is not a doctor, lawyer or tax adviser.** For those fields it helps you describe and ask, and links to a source.

## Use the bank by itself

```
cd skills/lexpert
python3 find.py setup
python3 find.py search "space between two letters" --field typography
python3 find.py check "kerning" "cache stampede"
python3 find.py known
```

## Build the bank yourself

```
python3 build/fetch.py .raw                                   # about 900 MB; Wikipedia is fetched slowly on purpose
python3 build/build.py .raw skills/lexpert/terms.db       # a few minutes
python3 tests/test_bank.py
```

`fetch.py .raw topics` fetches one part only. Parts: `small`, `wikipedia`, `topics`, `names`, `mesh`, `wiktionary`. A stopped Wikipedia download continues where it ended.

## The name

Lexpert joins "lex", from the Greek word "lexis" (word), with "expert". This project has no connection to the Lexpert directory of lawyers in Canada.

## Licence

The code and the skill text are MIT. The word bank is CC BY-SA 4.0, because most of it comes from Wiktionary and Wikipedia. All sources and credits are in [CREDITS.md](CREDITS.md).
