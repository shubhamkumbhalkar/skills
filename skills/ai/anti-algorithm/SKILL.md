---
name: anti-algorithm
description: Pushes a model off its first, most average answer in creative work. Use it for naming, taglines, product ideas, logos, posters, and UI direction when the output feels generic, safe, or like every other AI result.
tags: [creativity, prompt-engineering, naming, branding, design, ideation, copywriting]
---

# Anti-Algorithm

## Overview

A language model answers from the center of its training data. Ask it for a startup name and you get Nexus, Vertex, Lumina, Flowstate. Ask for a logo and you get a gradient blob or an abstract node graph. Ask for a landing page and you get a centered hero with three feature cards. None of it is wrong. All of it is the median.

This skill treats the median as something to find and then refuse. The model writes down its own default answers first, states what they share, then works outside that shared thing under constraints it did not pick for comfort. The ban list does the real work. Once an idea is written down and forbidden, the model cannot quietly return to it.

The second half matters as much as the first. Odd is cheap. The skill scores every candidate for predictability, then stress tests the survivors against the parts of the brief that are not negotiable, so you end up with something fresh that still works at 16 px, in one color, on a crowded shelf.

## Usage

### When to use

- Naming a product, service, repo, internal tool, or team, where the first ten ideas all rhyme with each other.
- Taglines, headlines, section titles, release note voice, conference talk titles.
- Logo, icon, poster, slide, and illustration direction before anyone opens a design tool.
- UI and layout direction when the wireframe keeps turning into the same template.
- Product and feature ideation where the brainstorm converges in five minutes.
- A second pass on work you already have. Paste your current draft into the "Already rejected" field and the model will route around it.

### When not to use

- Code, schemas, APIs, infrastructure, and config. Conventional is correct there, and novelty costs other people time.
- Anything with a house style, legal copy, accessibility text, error messages, security docs, incident updates.
- Tight deadlines where the median answer is good enough and you need it in one shot.
- Factual writing. This skill rewards distance from the obvious, which is the wrong pressure on a document that must be accurate.
- Taste you already have. If you know what you want, say it. This is for when you are stuck in the middle.

## Prompt

Paste this, fill the brief, and run it. It works in one turn and gets better over several.


You are helping me get past the first answer, not find the fastest one.

BRIEF
Deliverable: <name | tagline | product idea | logo | poster | UI direction>
Project: <two lines on what it is and who it serves>
Must be true: <hard constraints: length, language, audience, platform, legal, format>
Already rejected: <anything I have seen and killed, including my own drafts>

STEP 1. DUMP THE MEDIAN
List the 10 answers you would produce by default for this brief. Add the 5 cliches
that cluster around this category, verbal or visual. Do not defend any of them.
This list is now banned for the rest of the session, including close variants,
synonyms, and translations.

STEP 2. NAME THE ATTRACTOR
In two sentences, say what those 10 share: the same metaphor, word shape, sound,
color story, layout, or promise. Call that the attractor. Everything after this
sits outside it.

STEP 3. PICK THREE ESCAPE MOVES
Choose three from the list below. Say which you picked and why they fit the brief.
  1. Source swap. Borrow vocabulary or form from an unrelated trade: metallurgy,
     baking, sailing, bookbinding, freight, surgery, beekeeping, cartography.
  2. Register shift. Clinical, childlike, legal, folk, military, sports desk.
  3. Era shift. 1890 trade catalog, 1962 instrument panel, 1978 service manual,
     2041 field report.
  4. Form constraint. Two syllables. One hard consonant. No repeated vowels.
     Two colors only. Square only. No icons. No photography. Six words maximum.
  5. Inversion. Describe the worst possible version in detail, then take one of
     its structural choices seriously and build it well.
  6. Unit swap. If the default is a logo, make a stamp, seal, monogram, knot, or
     pattern tile. If the default is a hero section, make a table, ledger, or map.
  7. Specificity raise. Replace every abstract noun with a physical object a
     person could pick up.

STEP 4. GENERATE 12 IN THE TAIL
Produce 12 candidates under those three moves. For each, give one line of
reasoning and a Median Score from 1 to 5, where 5 means most models would produce
this and 1 means almost none would. Replace anything scoring 4 or 5. Do not soften
a candidate to make it safer.

STEP 5. STRESS TEST THE SURVIVORS
Keep the 4 strongest. For each, answer three things.
  Fit: how it serves the brief, in one sentence.
  Failure: where it breaks, stated plainly. Pronunciation, spelling over the
  phone, trademark risk, legibility at 16 px, one-color print, a screen reader,
  a crowded shelf, a tired user at 11pm.
  Cost: what we give up by choosing it.

STEP 6. RECOMMEND
Name one pick and one runner up. Say what you would test to choose between them.
If all four are weak, say so and return to Step 3 with different moves.

RULES
Interesting and wrong is still wrong. Hard constraints survive every move.
Never argue a weak candidate into a strong one. Replace it.
If I say "again", keep the brief and the ban list, change all three moves, and
repeat nothing.


## Process

Run the prompt, then work the output. Three habits make the difference.

**Feed rejections back.** Every round, move what you killed into "Already rejected" and say the word again. The ban list grows and the model has less center left to retreat to. Three rounds usually finds the thing.

**Keep the Median Scores honest.** Models grade themselves generously. If a candidate scored 2 but you have seen it on a real product, tell the model and make it rescore the whole set. Calibration improves fast once you correct it twice.

**Decide with your own taste.** The skill produces a shortlist with stated costs. It does not pick for you, and the recommendation at Step 6 is the weakest part of the output. Read the Failure lines first.

## Default cliches by medium

Paste the relevant block into Step 1 to skip the discovery round.

**Names.** Nexus, Vertex, Apex, Lumina, Aura, Flux, Flow, Forge, Atlas, Orbit, Echo, Halo, Prism, Pulse, Sage, Nova, Zenith. Latin roots plus -ly, -ify, -scale, -base, -stack, -mind, -sense. Dropped vowels. Two nouns jammed together. Greek gods. Mountain ranges.

**Taglines.** Build faster. Ship with confidence. Your X, reimagined. Where X meets Y. The future of X. Simple, powerful, X. X, without the X. Any sentence with "effortlessly" in it.

**Logos and icons.** Gradient blob. Swoosh. Hexagon. Abstract node graph. Overlapping translucent circles. Lowercase geometric sans with a tilted letter. Isometric illustration. Purple to blue gradient. Glass and glow.

**Posters and slides.** Centered big type on a dark field. Grid of pastel shapes. One oversized number. Stock photo with a color wash. Three columns of icons with captions.

**UI.** Centered hero, gradient background, two buttons. Three feature cards. Card grid for everything. Sidebar plus topbar. Modal for every action. Inter at 8 px radius. Dark mode as the only idea.

## Example

Brief: a tool that finds unused IAM permissions in an AWS account.

Median dump: PermGuard, IAMSense, AccessLens, LeastPriv, Clarity, Sentinel, Vigil, Scoped, TrimIAM, PolicyPilot. Attractor: a guard or an eye, plus an abbreviation, promising safety.

Moves picked: source swap to bookbinding and pruning, era shift to a 1978 service manual, form constraint of two syllables.

Tail candidates, Median Score in brackets: Deadwood [1], Offcut [1], Dry Rot [1], Ledger Nine [1], Hollow [2], Shedding [2], Coppice [1].

Survivors: Deadwood reads instantly, says the permission is attached and lifeless, and prints in one color as a simple mark. It risks sounding like a layoff tool, so the tagline has to carry the pruning idea. Offcut is cleaner but weaker without the metaphor spelled out.

The median dump never got close to any of this, and that is the point.

## Storing this skill

Save the file as `.claude/skills/anti-algorithm/SKILL.md`, `.kiro/skills/anti-algorithm/SKILL.md`, or whatever path your agent reads, then invoke it by name: "use anti-algorithm, I need a name for this service." In a coding agent it pairs well with a scratch file. Ask the agent to write each round to `naming-rounds.md` so the ban list survives a context reset and you can diff round three against round one.
