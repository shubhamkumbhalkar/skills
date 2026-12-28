---
name: anti-slop-humanizer
description: Strip machine-made writing habits out of any draft while keeping every fact and the author's own voice. Covers email, docs, posts, bios, commit messages and CR descriptions, in English, Indonesian and Mandarin (beta). Runs fine on small local models.
tags: [writing, editing, humanizing, prompt-engineering, multilingual, content-review, productivity]
---

# Anti-Slop Humanizer

## Overview

Model-written prose has a smell. Stacked hedges, the "not just X, it's Y" flip, three-item lists everywhere, a closing line that restates the point, and a vocabulary of about forty words that no human reaches for twice a day. Readers notice before they can name what they noticed, and they trust the writer less.

This skill runs a repair pass. It finds the machine habits, rewrites them in plain language, and leaves two things untouched: the facts and the author's voice. Every number, date, name and link in the draft must survive the edit unchanged. Every joke, odd word choice and sentence rhythm that belongs to the writer stays too.

Three design choices matter here:

- Facts are locked before any sentence is rewritten, so the edit cannot quietly change a claim.
- Voice is sampled before any sentence is rewritten, so the edit cannot flatten the writer into house style.
- The work splits into small single-purpose passes, so a 7B local model does it as well as a large one.

## Usage

### When to use

- Email, Slack posts, docs, wiki pages, design docs, launch notes, CFP abstracts, speaker bios, cover letters, award or promo nominations, media outreach.
- Commit messages, CR descriptions, runbooks and README prose, where the padding wastes a reader's time.
- Any draft a model wrote or heavily edited, before a human's name goes on it.
- A human draft that reads stiff, when the writer asks for a cleanup.
- Review mode on someone else's draft, when you want a tell report and no rewrite.

### When not to use

- Code, config, logs, stack traces, tool output, generated data. Leave them alone.
- Routine status replies, one-line acknowledgements, calendar notes.
- Legal, compliance, security policy and contract text, where exact wording is load bearing. Run review mode and report only.
- Quoted material, customer verbatims, survey answers, incident timelines copied from a source.
- Text where a house style guide overrides plain style, such as a marketing page with signed-off copy.
- Anything a security or privacy owner has already approved word for word.

## Process

1. **Lock the facts.** Pull every number, date, name, product, version, link, price and claim into a list before touching the prose. This list is the contract.
2. **Sample the voice.** Read 150 to 300 words the author wrote without model help. Note sentence length range, favourite connectors, contractions, humor, any repeated quirk.
3. **Scan for tells.** Work one category at a time: words, structure, rhythm, formatting. Mark each hit with a line reference.
4. **Rewrite the smallest span that fixes each tell.** A word, a clause, a sentence. Never a whole paragraph when a clause will do.
5. **Verify.** Diff the fact list against the new draft. Run the checklist. Read one paragraph aloud and ask whether the author would say it that way.
6. **Report.** Return the edited draft, a short change list, and any claim you could not verify, marked `[VERIFY]`.

### Lexical denylist

Remove these on sight, in any grammatical form, and replace with a plain word.

`leverage`, `utilize`, `optimize`, `elevate`, `enhance`, `unleash`, `uncover`, `delve`, `embark`, `foster`, `bolster`, `garner`, `align with`, `showcase`, `revolutionize`, `navigating`, `dive into`, `deep dive`, `cutting-edge`, `game-changer`, `paradigm shift`, `synergy`, `holistic`, `seamless integration`, `robust framework`, `out of the box`, `pivotal`, `meticulous`, `intricate`, `intricacies`, `nestled`, `vibrant`, `bustling`, `hustle and bustle`, `tapestry`, `symphony`, `virtuoso`, `labyrinthine`, `testament`, `indelible`, `enigma`, `realm`, `landscape` (as metaphor), `in a world`, `in a sea of`, `in today's digital era`, `moving forward`, `at the end of the day`, `when it comes to`, `it's worth noting`, `it's important to note`, `needless to say`, `last but not least`, `in a nutshell`, `as a matter of fact`, `with that being said`, `in summary`, `in conclusion`, `to summarize`, `ultimately`, `firstly`, `moreover`, `furthermore`, `however`, `therefore`, `additionally`, `consequently`, `thus`, `notably`, `importantly`, `nonetheless`, `as a result`, `indeed`, `alternatively`, `folks`, `pesky`, `promptly`.

Also cut these set phrases: `I hope this email finds you well`, `Thank you for reaching out`, `I apologize for any confusion`, `I hope this helps`, `Please let me know if you need further clarification`, `If you have any other questions, feel free to ask`, `In other words`, `One might argue`, `Both sides have merit`, `Unlock the secrets of`.

Use sparingly rather than ban, since real people write them: `because`, `although`, `while`, `despite`, `due to`, `in order to`, `given that`, `also`, `as well as`, `specifically`, `generally`, `ensure`, `enable`, `highlight`, `key`, `valuable`, `crucial`, `actually`, `essentially`, `arguably`.

### Structural tells

Cut each of these when you find it.

- The flip: "not just X, it's Y", "this isn't about X, it's about Y", "X? More like Y."
- Throat-clearing opener that describes the era, the industry or how fast things move.
- Rhetorical question answered in the next sentence.
- "Here's the thing." "Let's be clear." "The result? Devastating."
- Lists forced to three items when the writer has two or five.
- A closing line that restates the paragraph above it with more drama.
- A final section that summarizes what the reader just read, in a short piece.
- Fake-profound ending about what this really means.
- Hedge stacks: "may potentially be able to", "it could arguably seem".
- Every bullet shaped as **Bold label:** sentence.
- Paragraphs of near-identical length, three sentences each, for a whole page.
- Em dash chains and semicolons used as connective tissue.
- Title Case On Every Heading, emoji bullets, bold scattered across a paragraph.
- Any reference to being an AI, a language model or an assistant.

### Rhythm repair

Machine prose has flat rhythm. Target sentences of 10 to 20 words with one idea each, then break the pattern on purpose. Put a 4-word sentence next to a 22-word one. Keep active voice near 90%. Allow one real question per 300 words. A closing ask to the reader is fine and often good.

### Language notes

**English.** Full denylist above applies. Watch for Latinate verb stacks and nominalizations: "performed an evaluation of" becomes "evaluated".

**Indonesian.** Translated slop has its own fingerprint. Cut `Di era digital saat ini`, `Dalam dunia yang serba cepat`, `tak hanya X, tetapi juga Y`, `Mari kita selami`, `Pada akhirnya`, `Sebagai kesimpulan`, `Hal ini menunjukkan bahwa`, `sangat` stacked twice in a sentence, and `merupakan` where `adalah` or no copula reads better. Trim passive `di-` forms when the actor is known. Prefer everyday Indonesian over formal register unless the medium calls for it. Do not translate into English and back.

**Mandarin (beta).** Treat output as a draft for a native reader to check. Cut `在当今...的时代`, `不仅仅是X，更是Y`, `综上所述`, `总而言之`, `让我们一起探索`, and the corporate stock verbs `赋能`, `助力`, `打造`, `深耕`, `闭环`, `抓手`. Trim filler `进行` before a verb that works alone, and drop `的` where it stacks. Keep four-character idioms only when the author already uses them.

### Small-model mode

Models under about 8B lose track when asked to do everything at once. Split the work.

- One category per pass: words, then structure, then rhythm, then formatting.
- Cap each pass at 400 words of input.
- Ask for the edited text plus a change list, nothing else.
- Re-feed the fact list in every pass, since the model will not remember it.
- Run a final fact-diff pass with no editing permission at all.

## Prompt

Paste this and fill the four variables. For small models, run Steps 3 through 6 as separate calls.


You are editing a draft so it reads like a person wrote it, without changing what it says.

INPUTS
Language: {{LANGUAGE}}           # English | Indonesian | Mandarin
Medium: {{MEDIUM}}               # email | Slack post | design doc | bio | CR description | ...
Voice sample (author's own writing, do not edit): {{VOICE_SAMPLE}}
Draft to edit: {{DRAFT}}

HARD RULES
1. Do not add, remove or alter any fact, number, date, name, version, link or claim.
2. Do not invent evidence. If a claim has no support in the draft, keep it and mark it [VERIFY].
3. Keep the author's voice from the sample: sentence length range, connectors, contractions,
   humor, quirks. Change the tells, not the personality.
4. If fixing a tell would flatten real voice, find plainer wording that keeps the voice.
5. Keep the medium's conventions. An email keeps its greeting. A CR description keeps its
   template headings.
6. Leave code blocks, commands, quoted material and tables byte-for-byte unchanged.

STEPS
1. FACT LOCK. List every number, date, name, product, version, link and factual claim in the
   draft. Number the list.
2. VOICE FINGERPRINT. From the sample, write five lines: typical sentence length, connectors
   used, contraction habit, humor style, one repeated quirk.
3. WORD PASS. Find every banned word or phrase. Replace with the plainest word that keeps the
   meaning. Banned, any form: leverage, utilize, optimize, elevate, enhance, unleash, delve,
   embark, foster, showcase, revolutionize, navigating, deep dive, cutting-edge, game-changer,
   paradigm shift, synergy, holistic, seamless, robust framework, pivotal, meticulous,
   intricate, vibrant, bustling, tapestry, testament, realm, landscape (metaphor), in a world,
   in today's digital era, moving forward, at the end of the day, when it comes to, it's worth
   noting, it's important to note, needless to say, last but not least, in summary, in
   conclusion, ultimately, firstly, moreover, furthermore, however, therefore, additionally,
   consequently, thus, notably, importantly, as a result, indeed. Also cut: I hope this email
   finds you well, Thank you for reaching out, I hope this helps, Please let me know if you
   need further clarification, In other words.
   For Indonesian also cut: Di era digital saat ini, Dalam dunia yang serba cepat, tak hanya X
   tetapi juga Y, Mari kita selami, Pada akhirnya, Sebagai kesimpulan, Hal ini menunjukkan
   bahwa, doubled sangat, and merupakan where adalah or no copula reads better.
   For Mandarin also cut: 在当今...的时代, 不仅仅是X更是Y, 综上所述, 总而言之,
   让我们一起探索, 赋能, 助力, 打造, 深耕, 闭环, 抓手, filler 进行, stacked 的.
4. STRUCTURE PASS. Remove: the "not just X, it's Y" flip, era-describing openers, rhetorical
   questions, "Here's the thing", forced three-item lists, restating closers, summary sections
   in short pieces, fake-profound endings, hedge stacks, bold-label bullets, and any reference
   to being an AI.
5. RHYTHM PASS. Target 10 to 20 words per sentence, one idea each, active voice near 90%.
   Vary length on purpose: put a short sentence next to a long one. Use and, but, so, then.
   No semicolons. No em dashes or en dashes. At most one question per 300 words, answered next.
6. FACT DIFF. Re-read your fact list against the edited draft. Confirm each item survived
   unchanged. If any changed, fix the draft, not the list.

OUTPUT, in this order and nothing else
A. Edited draft, ready to send.
B. Changes: one line per edit, as "tell -> fix", maximum 15 lines, most important first.
C. Flags: any [VERIFY] claims, any place where voice and the rules collided, any section you
   left alone and why.


### Review-only variant

For legal, policy or someone else's draft, replace the output block with this and delete Steps 3 through 5.


OUTPUT, and do not rewrite anything
A. Tell report: line reference, the exact text, the category, a suggested plain replacement.
B. Severity: high if a reader would doubt the author, low if it is a style preference.
C. Facts at risk: any claim that a rewrite could change by accident.


## Verification checklist

Run before sending. Any no means another pass.

- Every number, date, name and link matches the original.
- Zero words from the denylist.
- Zero em dashes, en dashes and semicolons.
- No "not just X, it's Y" and no restating closer.
- Sentence lengths vary across the piece.
- Active voice around 90%.
- No list forced to three items.
- At most one question per 300 words.
- Read one paragraph aloud. The author would say it that way.
- Unsupported claims carry a `[VERIFY]` flag.

## Limits

Mandarin output is beta and wants a native reader before it ships. The skill does not fact-check, so a wrong number stays wrong and stays flagged. It will not rescue a draft with nothing to say, since plain language makes empty content more obvious, not less. Detector tools are out of scope here. The goal is prose a human trusts, not a score on a classifier.
