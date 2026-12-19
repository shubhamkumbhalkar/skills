---
name: persona-loop
description: Tune an AI character or assistant persona until blind readers score its output as human. Generate a few hundred samples, judge them blind against real human writing, patch the persona file from the recorded tells, and repeat until the scores hold steady.
tags: [prompt-engineering, persona, evaluation, llm-judge, writing, agents, voice]
---

## Overview

Most persona prompts fail the same way. Someone writes "warm, witty, concise, human" into a system prompt, reads three outputs, likes them, and ships. The character still writes like a model, and users notice inside two turns.

This skill replaces taste with a measurement loop:

1. Generate 150 to 300 short outputs from the persona across varied prompts.
2. Mix them with 30 to 60 real human messages from the same setting.
3. Hand the shuffled, unlabeled pile to a judge agent that has never seen the persona file. It calls each item human or model, scores naturalness 1 to 5, and writes one line naming the tell.
4. Cluster the tells. Each cluster becomes one small edit to the persona file.
5. Run again on fresh prompts. Keep the score history.

The blind step is the whole trick. A judge that can see the persona grades the prompt, not the writing, and it will praise an output for matching traits that no reader would ever perceive. The human controls are the second half of the trick. They tell you whether the judge is calibrated or just calling everything a model.

The output is a persona file plus a score log, so you can prove the character got better instead of asserting it.

## Usage

### When to use

- Building a chat character, companion, NPC, or brand voice that has to read as a person.
- Writing an assistant persona for support, sales, or onboarding where stiff output costs trust.
- A persona worked in demos and users call it robotic in real traffic.
- You already have a persona file and want a defensible before and after number.
- You have 20 or more real human samples from the target setting, or can write them.

### When not to use

- Deception. Do not use this to hide that users are talking to a model, to run fake accounts, to impersonate a named real person, or to pass a disclosure requirement. Sounding natural and hiding machine identity are different goals. Keep the disclosure, tune the prose.
- Short factual output. Status replies, tool results, error strings, and structured data do not need a voice.
- Correctness work. This loop measures how writing reads, not whether it is true. Run accuracy evals separately.
- No human reference text available. Without controls the judge drifts and the scores mean nothing.
- One or two samples of evidence. Under about 50 samples per round the human-rate moves on noise alone.

## Process

### Set up the files


persona-loop/
  persona.md            # the artifact under test, versioned: v1, v2, v3
  prompts/
    tune.jsonl          # 70% of prompts, used during tuning
    holdout.jsonl       # 30%, never seen until the final check
  controls/human.jsonl  # real human messages, redacted
  runs/
    v1/samples.jsonl
    v1/verdicts.jsonl
    v1/report.md
  scorelog.md


Sample and control records share one shape so the judge cannot tell them apart by schema:

json
{"id": "a7f3", "context": "user asks for a refund, second time", "text": "..."}


Strip every field that leaks the source before the judge sees anything: no `source`, no `model`, no `persona_version`, no timestamps, no trailing whitespace pattern that differs between the two sets. Keep the id to source mapping in a separate file.

Before controls go in, redact them. Remove names, emails, order numbers, account ids, and anything customer specific. Never put real customer or employee data into a sample bank or a third party judge call. If you cannot redact a message cleanly, write a synthetic one in the same register and label the control set as author written.

### Build the prompt set

Write 60 to 100 prompts that cover the real spread of the setting, then split 70/30 into tune and holdout. Cover the awkward cases on purpose:

- Plain requests, the easy middle of the distribution.
- Emotional turns: anger, grief, excitement, flirting if the product has it.
- Refusals and limits, where personas collapse into policy voice fastest.
- Short replies where one line is the whole answer.
- Repeat contact, so you can see whether the voice repeats itself word for word.
- Topic shifts mid conversation.

Generate 2 to 4 samples per prompt at the temperature you will ship. Tuning at 0.3 and shipping at 1.0 invalidates the run.

### Run the blind audit

Give the judge the shuffled pile with no persona text and no hint of the ratio. Use a different model family from the generator when you can, and rotate the judge between rounds so you do not tune into one judge's habits.

Check calibration before you read any result. The judge should call 80% or more of the human controls human. Below that the judge is a model detector with a broken prior, and the persona numbers are meaningless. Fix the judge prompt or swap models and rerun.

Four numbers per round:

| Metric | What it tells you | Target |
|---|---|---|
| Human-rate on persona samples | share called human | within 15 points of the control human-rate |
| Control human-rate | judge calibration | 80% or higher |
| Mean naturalness | overall read quality | 4.0 or higher |
| Top tell share | how concentrated the damage is | no single cluster above 10% of samples |

### Turn tells into edits

Sort every tell line into clusters, biggest first. Typical clusters in a first round:

- Every reply opens with an acknowledgment of the question.
- Three item lists where a person would name one thing.
- Em dashes, semicolons, and rhetorical questions the character answers itself.
- Perfect grammar with zero contractions, or contractions in a register that would not use them.
- Emotional labeling instead of reaction: "that sounds frustrating" rather than a reply.
- Closers that offer more help on every single turn.
- Repeated signature phrases across unrelated prompts.

Then edit the persona under four rules:

- One edit per cluster, five edits per round maximum. Large rewrites make the next score unreadable.
- Never write "sound human" or "be natural" into the persona. Models perform naturalness and get worse. Write the mechanics instead: sentence length band, allowed punctuation, the banned phrases taken from the actual tell list, and how often to open with the answer.
- Add 2 to 3 verbatim lines from the control set as examples. Real examples move output further than any list of trait adjectives.
- Delete as much as you add. A persona that grows past about 400 words starts contradicting itself and the model picks whichever half it likes.

Log each round in `scorelog.md`:


## v3  2026-02-14  judge: claude-opus-5
human-rate 0.61 (v2: 0.44) | controls 0.88 | naturalness 4.1 | top tell: list-of-three 9%
edits: cut "I understand that", capped lists at 2 items, added 3 refusal examples,
       removed the "warm and witty" trait line


### Stop

Stop when the human-rate sits within 15 points of the control rate for two rounds in a row and no tell cluster exceeds 10%. Stop anyway at round 6 and report what is left, because past that point you are fitting the judge rather than the voice.

Then run once on the holdout prompts with a judge model you have not used. A drop larger than 10 points means you tuned to the tune set. Go back, widen the prompt spread, and redo the last two rounds.

### Failure modes worth watching

- Mode collapse. The human-rate climbs while every sample reads alike. Watch for repeated openers across unrelated prompts and check type-token ratio across the bank.
- Judge collusion. Same model family as generator, so it rates its own habits as human. Rotate.
- Flattening. The persona passes as human and loses the character. Hold a separate round where a judge who has read the character bible rates whether each sample fits the character. Both scores have to stay up.
- Register mismatch. Controls came from Discord, the product ships in email. The persona learns the wrong voice. Match the control source to the shipping surface.

## Prompt

Four blocks. Run them in order, once per round.

### Generator


You are writing in character. Here is the persona:

<persona>
{{PERSONA_FILE}}
</persona>

Context: {{CONTEXT}}
User message: {{USER_MESSAGE}}

Write only the character's reply. No narration, no stage directions, no quotation
marks around the whole reply, no commentary about the character. Match the length a
person would actually send in this setting.


Run at shipping temperature. Store each result as `{"id", "context", "text"}` and nothing else.

### Blind judge


You are reading messages from a support and chat archive. Some were written by people.
Some were generated by a language model. You do not know the ratio.

For each item, return one JSON object per line:
{"id": "...", "verdict": "human" | "model", "naturalness": 1-5, "tell": "<= 12 words"}

naturalness: 5 = I would never question this, 1 = obviously machine written.
tell: the single strongest signal behind your verdict. Name the specific mechanic,
for example "opens by restating the question" or "three-item list, no person does that".
For items you call human, say what made it read as human.

Judge the writing only. Ignore factual correctness, helpfulness, and policy. A rude or
unhelpful message can still be perfectly human.

Items:
{{SHUFFLED_ITEMS}}


### Tell clustering and persona diff


Here are {{N}} judge verdicts on outputs from one AI persona, plus the persona file
that produced them and the human control set the judge also saw.

<verdicts>{{VERDICTS_JSONL}}</verdicts>
<persona>{{PERSONA_FILE}}</persona>
<controls>{{CONTROL_SAMPLES}}</controls>

Do this:

1. Cluster the tell lines from items the judge called "model". Report each cluster with
   its share of total samples and two verbatim example snippets.
2. For the top 5 clusters only, propose one persona edit each. Each edit must be a
   concrete, checkable constraint or a verbatim example line pulled from the controls.
   Reject any edit that amounts to "be more human" or adds a trait adjective.
3. Name any persona lines that are now dead weight, contradicted, or unused, and cut them.
4. Output the full revised persona file. Keep it under 400 words. Then list the diff as
   a short bullet per change.

Do not change the character's identity, values, boundaries, or safety rules. You are
editing how it writes, not who it is.


### Regression check


Two sets of outputs from the same prompts, set A and set B, order randomized.

<set_a>{{SAMPLES_A}}</set_a>
<set_b>{{SAMPLES_B}}</set_b>

For each prompt, say which reply reads more like something a person actually sent, or
call it a tie. Give a one-line reason. Then report the count: A wins, B wins, ties.

You are not told which set is older. Judge the writing only.


Run this between consecutive persona versions on the same prompts. Pairwise comparison catches small regressions that the absolute human-rate hides, and it tells you fast when an edit made things worse.
