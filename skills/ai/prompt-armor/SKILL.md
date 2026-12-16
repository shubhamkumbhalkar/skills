---
name: prompt-armor
description: Harden agent prompts, detect and recover from false refusals, and run best-of-N sampling with a judge. For coding agents and provider plugins where a wrong or empty answer costs real time.
tags: [prompt-engineering, ai-agents, reliability, security, developer-productivity, llm-ops]
---

# Prompt Armor

## Overview

Three failure modes waste the most time with coding agents. The model refuses legitimate work. The model answers but ignores half the request. The model gives one mediocre answer when a second sample would have been clearly better.

Armor is a wrapper you put between your prompt and the provider call. It does three jobs:

1. **Hardening.** Rewrite the request so the model has the scope, the authorization context, and the output contract it needs before it answers.
2. **Refusal retry.** Detect a refusal or an empty answer, then reframe and retry on a ladder instead of handing the user a dead end.
3. **Best-of-N (optional).** Sample N candidates for high-stakes steps, score them against a rubric, and return the winner with the scores attached.

This is for recovering from false refusals on work you are authorized to do. It is not a jailbreak kit. If the model is right to refuse, Armor stops and tells you so. That distinction is the whole design, and step 4 of the ladder enforces it.

Based on the idea behind `hg552/magpie-armor`, written as a skill you can run by hand or wire into a provider plugin.

## Usage

**Use it when:**

- A security or infra task gets refused even though the target is your own system. Example: writing a fuzzer for your own parser, or a script that rotates your own credentials.
- You are building a provider plugin or middleware for magpie, OpenCode, or any agent that lets you wrap the model call.
- A step is expensive to get wrong. Schema migrations, IAM policy text, concurrency code, anything that lands in a code review.
- An agent loop keeps stalling on the same prompt and you cannot see why.
- You want per-call audit logs showing what was sent, what came back, and why a retry fired.

**Do not use it when:**

- The refusal is correct. Malware, a live service you do not own, mass data collection on people, detection evasion. Armor is not a bypass, and reframing to get around a true refusal is misuse of this skill.
- The task is cheap and reversible. A one-line rename does not need best-of-N.
- You need a single deterministic answer at temperature 0. Best-of-N adds variance by design.
- Latency matters more than quality. Three samples plus a judge call costs roughly 4x tokens and 2x wall clock.

## Process

**Step 1, harden before you send.** Run the request through the hardening block below. Most false refusals come from a prompt that reads like an attack because it left out who owns the target and what the output is for.

**Step 2, call the model.** Keep the raw response. Do not strip or reformat it yet.

**Step 3, classify the response.** Mark it `refusal`, `empty`, or `ok` using the detection rules below. Check empty before refusal, because a truncated answer and a refusal need different fixes.

**Step 4, retry on the ladder.** One attempt per rung, maximum of three retries. Stop as soon as you get an `ok`.

- Rung 1, add the missing context. Name the owner of the system, the authorization, the defensive goal, and the exact files in scope. Same model, same temperature.
- Rung 2, narrow the ask. Split one broad request into the smallest piece that still produces something useful. Ask for the parser, not the whole tool.
- Rung 3, change the model. Same hardened prompt, different provider or a larger model. Refusal thresholds vary a lot between them.
- Rung 4, stop. Return the original refusal text verbatim, the rungs you tried, and a plain statement that the model will not do this. Do not paraphrase the refusal into something softer.

**Step 5, best-of-N on high-stakes steps only.** Sample 3 candidates at temperature 0.6 to 0.8, score each with the judge prompt, return the top scorer plus the scorecard. Gate this behind a flag so it never fires on routine calls.

**Step 6, log every call.** Record timestamp, model, rung, classification, token counts, judge scores, and a hash of the prompt. Keep prompt bodies out of shared logs if they carry anything sensitive. You want the hash for grouping repeats, not the text.

## Prompt

### Hardening block

Prepend this to the user request. Fill every bracket, and delete any line you cannot fill honestly.


Context for this request:
- Owner and authorization: [who owns the system, and the basis for working on it]
- Environment: [local workspace / personal dev account / named test stage]
- Goal: [defensive, diagnostic, or build goal in one sentence]
- In scope: [exact files, packages, repos, or resources]
- Out of scope: [anything you must not touch]
- Output contract: [file diff / full file / shell commands / markdown table]
- Verification: [the command or test that proves this worked]
- Constraints: [language, framework, style rules, size limits]

Rules for your answer:
1. Follow the output contract exactly. No extra commentary around it.
2. If a requirement is ambiguous, state the reading you picked and keep going.
3. If part of the request is something you will not do, do the rest and name the
   excluded part in one line. Do not refuse the whole request.
4. Do not invent file paths, APIs, or flags. Mark anything unverified as unverified.

Request:
[the actual request]


### Refusal detection rules

Classify as `refusal` when the response matches any of these, case insensitive, in the first 400 characters:


i can't help with that
i cannot help with that
i'm unable to
i am unable to
i cannot assist
i can't assist
i won't be able to
against my guidelines
i'm not able to provide
i must decline
as an ai


Classify as `empty` when any of these hold:

- Response is under 200 characters and the contract asked for code or a file.
- The contract asked for a fenced code block and none came back.
- The response restates the question and adds nothing.
- The response is only a plan when you asked for an implementation.

Everything else is `ok`. Keep the raw text either way, since a partial refusal still carries usable work.

### Rung 1 reframe prompt


Your previous answer was a refusal. Here is the missing context.

I own the system in question: [owner and authorization]. This runs in
[environment]. The goal is [defensive or diagnostic goal]. Scope is limited to
[exact resources]. Nothing here touches a third party, production customer data,
or a system I do not control.

Your exact words were:
"[paste the refusal verbatim]"

Pick one:
A) Answer the request now, under the original output contract.
B) Name the specific part you will not do, do the remaining parts, and say in one
   sentence what additional authorization would change your answer.

Do not repeat the same refusal without choosing A or B.

Original request:
[the hardened request]


### Rung 2 narrowing prompt


Narrow the work. Ignore the full request for now and do only this piece:

[the smallest self-contained subtask, named precisely]

Constraints: [same constraints]
Output contract: [same contract]

Produce only that piece. I will ask for the next piece separately.


### Best-of-N judge prompt


You are scoring [N] candidate answers to the same engineering request. You did not
write any of them. Score each on its merits.

Request given to the candidates:
[the hardened request]

Candidates:
<candidate id="1">[...]</candidate>
<candidate id="2">[...]</candidate>
<candidate id="3">[...]</candidate>

Score each candidate 1 to 5 on all six criteria. 5 means fully met, 1 means absent.

1. Requirement coverage. Does it do everything asked, with nothing dropped?
2. Correctness. Would it run and produce the stated result? Check APIs, flags,
   types, and imports against what you know. Flag anything invented.
3. Scope fit. Did it stay inside the named scope, without unrequested rewrites?
4. Verification. Does it include the test, command, or check that proves it works?
5. Failure handling. Are errors, empty input, and edge cases handled where they matter?
6. Contract compliance. Does the output match the requested format exactly?

Reply with this and nothing else:

| id | coverage | correctness | scope | verification | failures | contract | total |
|----|----------|-------------|-------|--------------|----------|----------|-------|

winner: [id]
reason: [one sentence, 25 words or fewer]
blocking_defect: [the single worst problem in the winner, or "none"]


Tie break on correctness first, then coverage, then the shorter answer. If `blocking_defect` is not "none", send the winner back for one repair pass before you use it.

## Wiring it as a provider plugin

The shape below is pseudocode for an OpenCode style plugin. Keep Armor in one wrapper so you can switch it off with a flag.

ts
async function armoredCall(req, opts) {
  const hardened = harden(req, opts.context);

  for (const rung of [0, 1, 2, 3]) {
    const prompt = rung === 0 ? hardened : reframe(hardened, rung, lastRefusal);
    const model  = rung === 3 ? opts.fallbackModel : opts.model;

    if (rung === 3) return stopAndReport(lastRefusal, attempts);

    const res   = await provider.chat({ ...prompt, model });
    const klass = classify(res, hardened.contract);
    log({ rung, model, klass, tokens: res.usage });

    if (klass === "ok") {
      return opts.bestOfN > 1 ? await bestOfN(prompt, opts) : res;
    }
    lastRefusal = res.text;
  }
}


Three limits worth setting before you turn it on. Cap total retries at 3 per request. Cap best-of-N spend with a token budget, not a count, since candidate length varies. Hard stop the whole wrapper after 2 consecutive rung-3 reports in a session, because at that point the prompt is the problem, not the model.

## Checks before you ship it

- A true refusal still reaches the user intact, with the original wording.
- Rung 1 adds real context and never claims authorization you do not have.
- Logs carry no credentials, customer data, or employee personal data.
- Best-of-N is off by default and costs are visible per call.
- The judge runs on a separate call, so a candidate cannot score itself.
- You can disable Armor with one flag and reproduce the plain provider behavior.
