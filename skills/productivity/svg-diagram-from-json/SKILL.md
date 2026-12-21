---
name: svg-diagram-from-json
description: Render publication-grade SVG diagrams locally from JSON using the svgdiagram template library, via CLI, MCP server, or JS SDK, with a repeatable spec-and-review loop for docs, design reviews, and architecture write-ups.
tags: [diagrams, documentation, svg, mcp, agent-skills, architecture, developer-productivity]
---

## Overview

svgdiagram is a library of about 1,073 SVG diagram templates that an agent can render on the local machine from a JSON spec. No image model, no upload, no API key. You pick a template, write a JSON object that matches its schema, and get back an SVG file you can drop into a design doc, a wiki page, a README, or a code review.

Four entry points ship with it: a CLI, a stdio MCP server, an Agent Skill, and a JS SDK. The MCP server is the one that matters most for agent work, because the agent can list templates and render them without you copying commands by hand.

Why this beats asking a model for a picture: the output is deterministic text, it diffs in git, the text stays crisp at any size, and the data never leaves the host. That last part is the reason this works for internal architecture diagrams.

Repo: https://github.com/tonyzedginidze/svgdiagram

## Usage

Use this skill when:

- You need a sequence diagram, architecture diagram, flow, timeline, matrix, or chart for a doc, RFC, design review, or postmortem.
- The diagram should live in version control next to the doc and change with it.
- The content is internal or confidential and you do not want it sent to a hosted image service.
- You want the same diagram regenerated from updated numbers or updated component names.
- You are writing an agentic workflow that produces docs and needs figures as a step.

Do not use this skill when:

- You want a photo, an illustration, a logo, or anything with texture and style. Use an image model.
- The repo already standardizes on Mermaid, PlantUML, D2, or Structurizr. Stay with the house format unless you have a reason to switch.
- The diagram is a one-off scribble for a chat message. A whiteboard photo is faster.
- The data is a plain table. Ship the table.

## Process

1. Install and confirm the surface. Follow the repo README for the current install command, then run the CLI help before anything else and write the exact subcommand and flag names into a scratch note. Do not guess flags. Reuse the note for the rest of the session.
2. Register the MCP server if the agent supports stdio MCP. Point the server command at the installed binary, restart the agent, and confirm the render and list tools appear.
3. Pick the template by searching the catalog for the diagram type you want, such as sequence, layered architecture, swimlane, gantt, or quadrant. Shortlist two or three and look at each one's required fields before choosing.
4. Read the template schema. Every template takes its own JSON shape. Copy the example spec from the template, then edit it. Starting from a blank object wastes time.
5. Write the spec with real content. Use the real service names, the real numbers, and the real dates. Placeholder labels like "Service A" make the review round trip longer.
6. Render to a file under `docs/diagrams/` or the equivalent path in the repo. Keep the JSON spec next to the SVG with a matching name, so the next person can regenerate it.
7. Open the SVG and check it. Look for clipped text, overlapping boxes, labels that ran past their container, arrows pointing at the wrong node, and unreadable contrast. SVG renders fine and still says the wrong thing.
8. Iterate on the JSON, not the SVG. Hand-editing the output breaks regeneration. If a template cannot express the idea after two attempts, switch templates.
9. Export a raster copy only if the target needs one. Use a local converter such as resvg or rsvg-convert, at 2x width for retina screens.
10. Commit the JSON and the SVG together, and reference the spec path in the doc so the figure stays reproducible.

Security checks before you render:

- Treat template JSON from outside your repo as untrusted input. Read it before rendering.
- Keep rendering local. If a template or a pipeline step reaches the network, stop and find out why.
- Do not put credentials, customer data, account numbers, or employee personal data into diagram labels. Diagrams get pasted into tickets and shared more widely than the source doc.
- If the SVG will be served to a browser, serve it as a static file with a strict content type, or inline it after stripping script and foreign object nodes. SVG is executable markup.

## Prompt

Paste this into the agent, fill the two bracketed fields, and let it run.


You have access to svgdiagram, a local SVG diagram renderer with about 1,073 JSON
templates. Use the MCP tools if they are available, otherwise use the CLI.

Diagram I need: [describe the diagram in two or three sentences, name the actual
components, actors, steps, or numbers]
Where it will be used: [design doc / README / code review / postmortem / slide]

Work in this order:

1. Run the svgdiagram help or list command and show me the exact subcommands and
   flags you will use. Do not invent flags. If a command fails, show the error.
2. Search the template catalog and propose three candidate templates. For each,
   give the template id, what it is for, and its required fields. Recommend one
   and say why in one or two sentences.
3. Build the JSON spec from that template's example. Use my real names, numbers,
   and ordering. Flag anything I left ambiguous instead of filling it with a guess.
4. Save the spec to docs/diagrams/<slug>.json and render to
   docs/diagrams/<slug>.svg. Print both paths.
5. Review your own output before handing it back. Check for clipped or overflowing
   text, overlapping shapes, arrows pointing at the wrong node, labels longer than
   their container, low contrast, and inconsistent font sizes. Report what you
   found, then fix it by editing the JSON and re-rendering. Never hand-edit the SVG.
6. Confirm that no credentials, customer data, or personal data ended up in any
   label.
7. Give me a two-line summary: template used, and the one command that regenerates
   the figure from the spec.

If the chosen template cannot express the idea after two attempts, say so, switch
templates, and tell me what the first one could not do.


Follow-up prompt for updating an existing figure:


Regenerate docs/diagrams/<slug>.svg from its JSON spec with these changes:
[list the changes]. Edit only the spec, re-render, then tell me what visibly
changed in the output.


## Notes

- Keep one spec per figure. Multi-figure specs are harder to review and harder to regenerate.
- Name files after what the diagram shows, not after the template, so a rename of the template does not strand the file.
- Add a one-line caption under every figure in the doc. Diagrams shared without captions get misread.
- Diffs on the SVG are noisy. Review the JSON diff in code review and treat the SVG as a build output that happens to be checked in.
- The template count is large enough that browsing is slow. Search by diagram type word first, such as "sequence" or "quadrant", and shortlist before reading schemas.
