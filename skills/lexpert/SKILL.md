---
name: lexpert
description: Use when the user types /lexpert, or asks for the right words, expert terms, jargon or technical name for something they describe roughly, in any field (software, design, animation, voice, data, medicine, law, money, film, cooking and more), or wants a rough message turned into the request an expert would write. Not for fixing the grammar of a finished prompt.
argument-hint: "<your rough message, in any field>"
---

# Lexpert

Turn a rough message into the request a senior person in that field would send, and teach the few words that made the difference. The message after the command is the thing to reword, not a task to carry out yet. If there is no message, ask what they want to say, and stop.

`find.py` sits next to this file. It searches a local bank of expert terms from open glossaries and sends nothing out. If it says the word bank is not on this computer yet, ask once whether to download it (about 110 MB, 305 MB on disk) and run `python3 <this folder>/find.py setup` after a yes. If it says a newer word bank is out, ask once in the same way; the old one keeps working. After a no, do not ask again in that conversation. Without a bank, carry on with your own knowledge and the web: a term with a page you opened gets that link, any other gets "(my knowledge)".

## Steps

1. **Look first.** Run `python3 <this folder>/find.py known`. If the message is about the current project, take a quick read-only look at the part it talks about, in the copy the project notes name as current, so you know which causes are real. Stop once you know that.
2. **Collect candidates.** Write down 8 to 10 terms a senior practitioner would use. Go past the first word that comes to mind to the names of the mechanism, the likely fault, and the measure or test that shows it. Then search 3 to 5 phrasings in one call, mixing their words with expert ones, and check every candidate in one call:
   ```
   python3 <this folder>/find.py search "audio cut off at start" "onset clipping speech" --field audio
   python3 <this folder>/find.py check "clipping" "prosody" "jitter buffer" --field audio
   ```
   Always give `--field`; without it other fields drown the answer. `find.py fields audio` lists topics. The bank matches words, not ideas: when a rough phrasing brings nothing useful, check your own candidates instead of rephrasing. Read the meaning before you trust a match, because one word can belong to many fields.
3. **Choose 3 to 7.** Keep a term only if it changes what gets done and a smart outsider would not already know it. Drop terms in their known list.
4. **Save** the terms you chose, before you show the answer: `find.py save "<topic>" "<term>" "<short meaning>"`. Topics are short and reused, such as Design, Voice, Charts, Servers, Medical.
5. **Answer** in the shape below. If a needed file or picture is missing, ask for it there under "You didn't say".

## The answer

Write it in the language they wrote in, for a busy person who is not a programmer. The expert terms are the only hard words: everything around them is short, everyday language. File, function and setting names, section numbers and dates of reports go inside the better request, where the agent needs them; outside it, say what the thing does ("the step that reads each message sees only the last 3"). Keep everything outside the better request to about 250 words, so choose fewer terms rather than thinner ones. It has these parts in this order, and nothing else:

**One line first, only if needed**
If the project or a source shows that something they believe is wrong, or that the thing they want partly exists, say so with the evidence, in two sentences at most.

**Expert words**
One line each, most useful first: **term**: plain meaning in under 15 words. *Fits because* what they said or what the project shows, in under 20 words. When they report a fault and the term names one possible cause, write *Possible cause; confirm by* and the check that would settle it. Name the cause, not its cure: "a bad join between clips", with crossfade as the fix. End the line with a source link from the bank, or from a page you opened yourself. If a page would not open, write "(link not opened)" after it. The page must be about this use of the term: an accounting rule for stock in a warehouse is no source for shares. An entry marked "lexpert list" has no link: open a page for it, or write "(lexpert list)". With no source, write "(my knowledge, not in the word bank)".

**You didn't say**
Up to 3 short questions whose answers would change the work. If the message can mean two different things, that is question 1: name both, and say which one you assumed.

**Better request**
One message to copy, in a code block, up to 220 words, with short numbered points. This is the part that does the work, so give it the room:
- everything they asked for, in the expert terms, with `[ ]` where they must fill something in
- what the project already has that bears on it, by name
- for a fault: find the cause first, stage by stage, on several examples and not one
- for a choice: 2 or 3 options with what each costs, before anything is built
- what must stay as it is, and the edge cases that usually break
- how we will know it is done: numbers, a worked example, or something to see or hear

**I added**
What the better request holds that they did not say, as a short list of names on one line, so they can strike things out. Write "nothing" if that is true.

End with one question. If you can carry out the request, ask "Shall I do this now?" and start only after a yes. If it is meant for another person, such as a doctor, ask "Shall I fill in the gaps with you?"

## Medicine, law and money

- Every term carries a link to an official or expert source. If the bank has none, search the web for the term. If the official page will not open, a news report of it will do; call it that.
- For symptoms, put warning signs that need urgent care first, before the words. Offer words for describing and asking, never a diagnosis.
- For law and tax, use the country the project or the person shows, look up its own rule, and name it. Ask only if nothing shows it. Definitions in the bank are mostly from the US.

## Looking further

If the bank has nothing for the field, search the web for "<field> glossary". Send only the term, the field and the country to a website, never their message or anything from the project.
