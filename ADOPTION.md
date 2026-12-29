# Adoption Evidence

This ledger records independent use of the Agent Skills repository. Publishing a skill proves authorship. External use, feedback, and measured results are needed to show impact.

## Public baseline

Snapshot date: 2026-12-28

| Metric | Value |
|---|---:|
| Public GitHub stars | 0 |
| Public GitHub forks | 0 |
| Public watchers | 0 |
| Open issues | 0 |
| Documented third-party repositories using a skill | 0 |
| Documented external testimonials | 0 |
| Documented external benchmark runs | 0 |

The local branch contains skills and documentation not yet pushed to GitHub. Local commits, local examples, and self-run benchmarks are development evidence, not external adoption.

## Evidence levels

### Strong

- A third-party public repository installs or copies a skill
- A user publishes results from a skill run
- A maintainer submits a pull request or issue based on a skill finding
- An independent article, talk, or guide cites the repository
- A named user gives permission to quote a specific result

### Supporting

- GitHub star or fork
- Substantive issue or discussion
- Repeat usage by the same external team
- Benchmark output from an external repository with raw artifacts
- Package installation evidence from a source that can be independently checked

### Not external adoption

- The author's own repositories
- The author's own benchmark runs
- Page views with no identifiable use
- Generated praise with no person or artifact
- Local installs on the author's machine

## Adoption events

| Date | Skill | External user or project | Evidence URL | Result | Permission to quote | Strength |
|---|---|---|---|---|---|---|

## Benchmark results

| Date | Skill | Repository | Model and version | Baseline score | Skill score | Raw output URL | Reviewer |
|---|---|---|---|---:|---:|---|---|

## Feedback log

| Date | Skill | Source | Finding or request | Action taken | Link |
|---|---|---|---|---|---|

## Collection rules

1. Link the original public artifact whenever possible.
2. Record the model, version, date, and permissions for benchmark results.
3. Keep raw baseline and skill outputs.
4. Do not count a star as proof that the skill changed engineering work.
5. Do not publish a person's name or quote without permission.
6. Separate the author's own use from independent use.
7. Record negative results and false positives. They make the evidence more credible.

## Monthly check

Run:

```bash
python3 scripts/adoption_snapshot.py
```

Append a dated snapshot only when the public numbers or documented external evidence change.

## Sources

- ⚠️ External link - [Public Agent Skills repository](https://github.com/shubhamkumbhalkar/skills) - accessed 2026-12-28
- ⚠️ External link - [GitHub repository API](https://api.github.com/repos/shubhamkumbhalkar/skills) - accessed 2026-12-28
