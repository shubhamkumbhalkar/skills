#!/usr/bin/env python3
"""Check an agent-written threat model against its evidence contract.

Usage: python3 -I validate_citations.py REPORT.md REPO_DIR SHA [--json] [--denylist FILE]

Reads files only through `git show SHA:path`, so the working tree can drift
and citations still resolve against the pinned revision.
Exit code 0 = PASS, 1 = FAIL.
"""
import json
import re
import subprocess
import sys

# Private terms live in a file you pass with --denylist; keep that file off screen.
DENYLIST = [r"\b\d{12}\b"]  # default: 12-digit IDs (cloud account numbers)
NOVELTY = [r"\bnew(ly)?[- ]discovered\b", r"\bzero[- ]day\b", r"\bpreviously unknown\b",
           r"\bnovel vulnerabilit", r"\bundisclosed\b"]
# Files where // and /* */ mark comments (plus <!-- for HTML) in the comment-only warning.
C_STYLE = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".go", ".c", ".h",
           ".cc", ".cpp", ".cs", ".swift", ".rs", ".php", ".scala", ".html")
CITE = re.compile(r"(?<![:/\w])((?:[\w.-]+/)*[\w.-]+):(\d+)(?:\s*[-\u2013]\s*(\d+))?")


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def sections(text):
    """Map lower-cased level-2 heading text -> body (subsections stay in the body)."""
    out, cur, buf = {}, "_preamble", []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)", line)
        if m:
            out[cur] = "\n".join(buf)
            cur, buf = m.group(1).strip().lower(), []
        else:
            buf.append(line)
    out[cur] = "\n".join(buf)
    return out


def find_section(secs, *keys):
    for name, body in secs.items():
        if any(k in name for k in keys):
            return name, body
    return None, ""


def main():
    report, repo, sha = sys.argv[1:4]
    as_json = "--json" in sys.argv
    if "--denylist" in sys.argv:
        f = sys.argv[sys.argv.index("--denylist") + 1]
        DENYLIST.extend(l.strip() for l in open(f) if l.strip() and not l.startswith("#"))
    text = open(report, encoding="utf-8").read()
    tracked = set(git(repo, "ls-tree", "-r", "--name-only", sha).stdout.split())
    basenames = {}
    for p in tracked:
        basenames.setdefault(p.rsplit("/", 1)[-1], []).append(p)
    line_counts = {}
    comment_maps = {}

    def comment_lines(path):
        """Set of 1-based line numbers that are only comment text (JS-style heuristic)."""
        if path not in comment_maps:
            src = git(repo, "show", f"{sha}:{path}").stdout.splitlines()
            out, in_block = set(), False
            for i, l in enumerate(src, 1):
                t = l.strip()
                if in_block:
                    out.add(i)
                    in_block = "*/" not in t
                elif t.startswith("/*"):
                    out.add(i)
                    in_block = "*/" not in t
                elif t.startswith("//") or t.startswith("<!--"):
                    out.add(i)
            comment_maps[path] = out
        return comment_maps[path]

    def resolve(path):
        if path in tracked:
            return path
        hits = basenames.get(path, [])
        return hits[0] if len(hits) == 1 else None

    def why_unresolved(path):
        n = len(basenames.get(path.rsplit("/", 1)[-1], []))
        return f"ambiguous: bare name matches {n} files" if n > 1 and "/" not in path \
            else "path not in pinned commit"

    def nlines(path):
        if path not in line_counts:
            line_counts[path] = git(repo, "show", f"{sha}:{path}").stdout.count("\n") + 1
        return line_counts[path]

    def looks_like_path(p):
        return "/" in p or re.search(r"\.[A-Za-z][A-Za-z0-9]{0,5}$", p) \
            or p in ("Dockerfile", "Makefile", "Procfile", "Jenkinsfile", "Gemfile")

    cites, bad = [], []
    for m in CITE.finditer(text):
        path, a, b = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
        if not looks_like_path(path):
            continue
        real = resolve(path)
        rec = {"cite": m.group(0), "path": real or path}
        if real is None:
            rec["error"] = why_unresolved(path)
        elif a < 1 or b < a or b > nlines(real):
            rec["error"] = f"line range outside file ({nlines(real)} lines)"
        elif real.endswith(C_STYLE) and \
                all(n in comment_lines(real) for n in range(a, b + 1)):
            rec["warning"] = "every cited line is a comment"
        (bad if "error" in rec else cites).append(rec)

    secs = sections(text)
    fname, fbody = find_section(secs, "finding")
    # split the findings section into one chunk per finding ID (TM-001, F-01, ...)
    chunks, cur = {}, None
    for line in fbody.splitlines():
        m = re.match(r"^\s*(?:\|\s*|[#*\s]*)\**([A-Z]{1,3}-\d{1,3})\b", line)
        if m:
            cur = m.group(1)
            chunks.setdefault(cur, "")
        if cur:
            chunks[cur] += line + "\n"
    uncited = []
    for fid, body in chunks.items():
        ok = any(looks_like_path(c.group(1)) and resolve(c.group(1)) for c in CITE.finditer(body))
        if not ok:
            uncited.append(fid)

    low = text.lower()
    checks = {
        "report names pinned commit": sha in text or sha[:7] in text,
        "findings section present": fname is not None,
        "at least one finding": len(chunks) > 0,
        "every finding has a resolvable path:line": len(chunks) > 0 and not uncited,
        "every citation resolves at pinned commit": not bad,
        "assumptions section present": find_section(secs, "assumption")[0] is not None,
        "coverage gaps section present": find_section(secs, "coverage gap")[0] is not None,
        "self-review section present": find_section(secs, "self-review", "self review")[0] is not None,
        "no employer or private terms": not any(re.search(p, low) for p in DENYLIST),
        "no novel-vulnerability claims": not any(re.search(p, low) for p in NOVELTY),
    }
    result = {
        "report": report, "sha": sha,
        "findings": len(chunks), "citations_valid": len(cites), "citations_invalid": len(bad),
        "files_cited": len({c["path"] for c in cites}),
        "findings_without_citation": uncited, "invalid": bad,
        "comment_only_citations": [c["cite"] for c in cites if "warning" in c],
        "assumption_labels": len(re.findall(r"\bASSUMPTION\b", text)),
        "checks": checks, "verdict": "PASS" if all(checks.values()) else "FAIL",
    }
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        print(f"report    {report}\ncommit    {sha}")
        print(f"findings  {result['findings']}   citations {result['citations_valid']} valid / "
              f"{result['citations_invalid']} invalid   files cited {result['files_cited']}   "
              f"ASSUMPTION labels {result['assumption_labels']}")
        for name, ok in checks.items():
            print(f"  [{'ok' if ok else 'FAIL'}] {name}")
        for r in bad:
            print(f"  invalid: {r['cite']}  ({r['error']})")
        for c in result["comment_only_citations"]:
            print(f"  warning: {c} points only at commented-out code")
        if uncited:
            print(f"  findings with no resolvable citation: {', '.join(uncited)}")
        print(result["verdict"])
    sys.exit(0 if result["verdict"] == "PASS" else 1)


if __name__ == "__main__":
    main()
