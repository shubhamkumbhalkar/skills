---
name: engineer-skill-pack
description: Build and maintain a portable .agents skill library for a code repo, with ready-to-copy SKILL.md files for coding, review, debugging, and release, wired so more than one AI agent reads the same files.
tags: [agentic-workflows, developer-productivity, code-review, debugging, release-engineering, prompt-engineering, skill-authoring]
---

## Overview

Most good prompts die in chat history. You explain your test layout, your commit rules, and your rollback steps to an agent on Monday, and you explain them again on Thursday to a fresh session.

A skill pack fixes that. It is a folder of small markdown files in your repo, one per recurring job, that an AI agent reads before it starts work. The `.agents` directory convention keeps those files in version control next to the code they describe, so they get reviewed, diffed, and inherited by every teammate who clones the repo.

This skill covers four starter files that pay for themselves in the first week: write code, review a diff, debug a failure, and cut a release. It also covers how to wire one folder into several agents so you are not maintaining four copies of the same rules.

Target layout:


.agents/
  README.md                     # index: one line per skill, what fires when
  skills/
    write-code/SKILL.md
    review-diff/SKILL.md
    debug-failure/SKILL.md
    cut-release/SKILL.md
  context/
    architecture.md             # services, data stores, boundaries
    conventions.md              # naming, error handling, logging, test layout
    commands.md                 # build, test, lint, deploy, exact strings


Keep `context/` thin and factual. Skills tell the agent how to act. Context tells it what is true about this repo.

## Usage

### When to use

- You repeat the same setup prompt to an agent more than twice a week.
- A teammate asks how to run the tests or cut a release and the answer lives in someone's head.
- Agent output drifts between sessions: right code, wrong test directory, wrong commit format.
- You are onboarding to a repo and want the rules written down while they are still surprising to you.
- You run more than one agent and want shared rules instead of per-tool copies.

### When not to use

- One-off scripts or throwaway spikes. The skill costs more than the task.
- Rules that change every sprint. Put those in a ticket, not a skill.
- Secrets, tokens, internal hostnames, or customer data. Skill files get committed and shared.
- A task the agent already gets right without instruction. Adding a skill there only adds tokens and risk of conflicting advice.
- Policy you cannot test. If you cannot write a case that fails without the skill, you have written a wish, not a rule.

## Process

1. **Audit two weeks of agent chats.** Collect every instruction you typed more than once. Group them. Most teams land on build and test commands, review standards, failure triage, and release steps. That grouping is your file list.

2. **Write the four starter skills, one page each.** Under 150 lines. Each file needs a trigger, numbered steps the agent follows in order, hard constraints, and a worked example from this repo with real file paths and real command strings.

3. **Pin the exact commands.** Copy them from a terminal where they just passed. `npm test -- --runInBand packages/api` beats "run the tests". An agent that guesses a command burns three turns discovering the right one.

4. **Add negative rules.** Every rule you write exists because something went wrong. Say what not to do and why in one clause: "Do not edit generated files under `src/gen`, they are rebuilt by `make codegen` and your change will vanish."

5. **Wire one folder to every agent.** Keep `.agents/` as the single source. Link tool-specific paths to it so all agents read the same bytes:

   bash
   ln -s ../.agents/skills .claude/skills
   ln -s ../.agents/skills .cursor/skills
   printf 'Read .agents/README.md before starting work.\n' >> AGENTS.md
   

   Commit the links and the `AGENTS.md` line together, so a clone works for the next person with no setup.

6. **Test each skill with two cases.** Pick a task the skill should handle and a near-miss it should not. Run both in a clean session. The skill passes when the first case follows the steps and the second case does not drag in rules that do not apply. Log what the agent actually did, not what it said it would do.

7. **Revise on real failures only.** When an agent gets something wrong, fix the skill file in the same commit as the code fix. Keep a short changelog at the bottom of each SKILL.md so reviewers can see why a rule exists. Delete rules nothing has needed in three months.

### Review checklist before you commit a skill

- Trigger is specific enough that a reader can say yes or no.
- Every command is pasted from a run that passed.
- At least one negative rule with a stated reason.
- One worked example using real paths from this repo.
- No secrets, no internal hostnames, no customer data.
- A teammate who has never seen the repo could follow it.

## Prompt

Paste this into an agent with your repo open. Fill the three brackets.


Build a .agents skill pack for this repo.

Repo: [name and one-line purpose]
Stack: [languages, frameworks, build tool, test runner, deploy target]
Pain points: [the 3 things you re-explain to agents most often]

Step 1. Read before writing.
Read the build config, the test config, the CI pipeline definition, the
contributing guide, and the last 30 commit messages. List the exact command
strings for build, test, lint, format, and deploy. If a command is ambiguous,
say so and ask me instead of guessing.

Step 2. Propose the file list.
Propose 4 to 6 skills with a one-line trigger each. Start from: write-code,
review-diff, debug-failure, cut-release. Drop any that do not fit this repo,
and add ones my pain points call for. Wait for my yes before writing files.

Step 3. Write the files.
Create .agents/README.md as an index, .agents/context/ for facts about the
repo, and one .agents/skills/<slug>/SKILL.md per approved skill.

Each SKILL.md uses this shape:
  --- name, description, tags --- frontmatter, name in kebab-case
  ## Overview       what this skill does and why, 3 to 5 sentences
  ## Usage          when to use, when not to, as two short lists
  ## Process        numbered steps the agent follows in order
  ## Examples       one worked case with real paths and real commands
  ## Constraints    hard rules, each with the reason it exists

Rules for the content:
- Under 150 lines per file. Cut anything the agent would get right anyway.
- Every command string copied from this repo, never invented.
- Every rule traceable to something in the repo or in my pain points. If you
  cannot point at the source, leave it out and tell me what you dropped.
- Include negative rules. Name the generated directories, the files not to
  touch, and the commands that are unsafe to run locally.
- No secrets, tokens, internal hostnames, or customer data in any file.
- Plain prose. Short sentences. No filler.

Step 4. Wire it up.
Add the symlinks or config each agent in this repo needs so they all read
.agents/skills. Add one line to AGENTS.md pointing at .agents/README.md.

Step 5. Test plan.
For each skill, give me one task it should handle and one near-miss it should
decline, with the command I run to check. Then stop and report: files created,
rules you dropped for lack of evidence, and questions you still have.


### Follow-up prompt for a single new skill


Write one SKILL.md for [task], to go in .agents/skills/[slug]/SKILL.md.

Before writing, grep this repo for how [task] is done today and quote what you
find. Base every step on that, not on general practice. Where the repo is
silent, say so in the file and mark the step as a proposal.

Same shape as the other files in .agents/skills. Under 150 lines. Exact
commands only. Include the near-miss case the skill should decline, and give
me the two tests that prove it works.


### Follow-up prompt for revising a skill after a failure


An agent following .agents/skills/[slug]/SKILL.md got this wrong:
[what you asked] -> [what it did] -> [what you wanted]

Find the line in the skill that allowed this. Fix that line. Do not rewrite
the file and do not add a new section unless the gap is real. Show me the diff
and one sentence on why it closes the gap. Add a dated line to the changelog
at the bottom of the file.


## Constraints

- Skill files are committed code. Review them like code and keep credentials out.
- One source folder. Copies drift within a week and you will not notice which one the agent read.
- A rule with no test is a comment. Either write the failing case or delete the rule.
- Trim as hard as you add. A 500-line skill pack gets skimmed by the agent and ignored by your team.
- Commands belong in `context/commands.md`, not scattered across six skills. Fix a command string once.
