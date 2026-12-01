---
name: inkworks-3d-explainer
description: Build a single-file interactive 3D "how it works" page that looks like an engineering drawing sheet. Use it when you need to explain a system, protocol, request path, or agent workflow to other engineers and a static boxes-and-arrows picture is not enough. Produces one self-contained HTML file with a step walkthrough, callouts, a title block, and a text fallback.
tags: [documentation, three-js, architecture-diagrams, data-viz, html, technical-writing, developer-tools]
---

# Inkworks: 3D How-It-Works Sheets

## Overview

This skill turns a system description into one HTML file that an engineer can open and understand in two minutes. The page draws the system in 3D with flat ink lines on paper, the way a drafting sheet looks: thin construction lines, 45 degree hatching, leader lines to numbered callouts, and a title block in the bottom right corner with sheet number, revision, author, and date.

The page is a walkthrough, not a wall art piece. Each step moves the camera, dims the parts that do not matter, highlights the ones that do, and prints a short paragraph of text. Readers can also drag to orbit, click any part for its callout, and link straight to a step with a URL fragment.

What you get at the end:

- One `.html` file with no build step and no network calls at runtime
- A `spec` object near the top of the file holding nodes, links, and steps, so edits are data edits
- A `<noscript>` and WebGL-failure path that still carries the full explanation as text
- Keyboard and screen reader support for the step sequence

Good targets for this skill: a request path across services, a retry and backoff loop, a consensus round, a cache invalidation flow, an agent tool-calling loop, a token or credential exchange, a data pipeline with fan-out.

## Usage

### When to use

- A reader needs to see spatial or layered structure: tiers stacked, shards side by side, a packet crossing boundaries, a mesh of retries
- The thing has an order of operations worth stepping through, roughly 4 to 12 steps
- You are writing an onboarding doc, a design review appendix, a wiki page, or a conference talk prop and want something people keep open
- A flat diagram already exists and keeps getting questions like "wait, which one talks to which"

### When not to use

- The content is a table, a decision tree, or a simple two-box flow. Draw it flat and move on.
- The structure is unknown. Write the step list in plain text first, then come back.
- The page must render inside a markdown viewer, an email, or a wiki that strips scripts. Export a static image instead.
- The data is live or sensitive. This page is a drawing, not a dashboard. Keep real hostnames, account IDs, ARNs, IP ranges, customer data, and internal URLs out of it. Use `payments-api`, `region-a`, `tenant-1`.
- Mobile-first reading is the main case. Orbit controls on a phone are rough. Ship a static sheet with the same title block.

### Operating notes

Open the finished file with `file://` directly. Do not start a server to view it. If a server is genuinely needed, bind it to `127.0.0.1` and say so.

## Process

1. **Collect the system facts.** Ask for or read the component list, who calls whom, what carries the data, and where the boundaries sit (process, host, VPC, trust zone). Stop and ask if the caller direction on any link is unclear. A diagram with a reversed arrow is worse than no diagram.

2. **Write the step list in plain text, before any code.** Number 4 to 12 steps. One sentence each, present tense, naming the component that acts. If you cannot write step 6, the model of the system is not ready. Show this list to the user and keep going.

3. **Lay out the geometry.** Assign each node a position on a coordinate grid you can reason about. Group by tier along one axis, by shard or replica along another, by layer along the third. Keep coordinates on whole or half units. Hand-tuned beats force-directed here, because a drafting sheet wants straight runs and right angles.

4. **Fill in the spec object.** Use this shape:

js
const spec = {
  title: "Write path: ingest to durable store",
  subtitle: "Single region, quorum of 3",
  sheet: { number: "SH-01", rev: "A", author: "S. Author", date: "2026-02-10", scale: "NTS" },
  nodes: [
    { id: "client", label: "Client SDK", shape: "box",  size: [2, 1, 1],    pos: [-8, 0, 0], group: "edge" },
    { id: "lb",     label: "Load balancer", shape: "wedge", size: [1.6, 1, 1.6], pos: [-4, 0, 0], group: "edge" },
    { id: "w1",     label: "Writer 1",  shape: "box", size: [1.6, 2, 1.6], pos: [0, 0, -2.5], group: "quorum" },
    { id: "w2",     label: "Writer 2",  shape: "box", size: [1.6, 2, 1.6], pos: [0, 0,  0 ],  group: "quorum" },
    { id: "w3",     label: "Writer 3",  shape: "box", size: [1.6, 2, 1.6], pos: [0, 0,  2.5], group: "quorum" },
    { id: "log",    label: "Commit log", shape: "cylinder", size: [1.2, 2, 1.2], pos: [5, 0, 0], group: "store" }
  ],
  links: [
    { from: "client", to: "lb", label: "HTTPS", style: "solid" },
    { from: "lb", to: "w2", label: "route", style: "solid" },
    { from: "w2", to: "w1", label: "replicate", style: "dashed", bidir: true },
    { from: "w2", to: "w3", label: "replicate", style: "dashed", bidir: true },
    { from: "w2", to: "log", label: "fsync", style: "heavy" }
  ],
  boundaries: [
    { label: "Trust boundary", contains: ["lb", "w1", "w2", "w3", "log"], style: "chain" }
  ],
  steps: [
    {
      title: "Client signs and sends the write",
      focus: ["client", "lb"],
      camera: { preset: "iso", target: "client", zoom: 1.0 },
      text: "The SDK signs the request and opens one TLS connection to the load balancer. Retries reuse the same idempotency key.",
      callouts: [{ node: "client", text: "Idempotency key set here, once per logical write." }]
    }
  ]
};


5. **Render it.** Technical rules that make the drafting look work:

   - Orthographic camera, not perspective. A drafting sheet has no vanishing point. Set an isometric default of roughly `(1, 0.8, 1)` normalized, looking at the scene center.
   - Fills are `MeshBasicMaterial` in the paper color with `polygonOffset: true` and a factor around 1. Edges are `LineSegments` built from `EdgesGeometry` on top. No lights, no shadows, no physically based materials. Flat ink only.
   - Three line weights and nothing more: construction 1px at 35 percent opacity, outline 1.5px, emphasis 2.5px for the active path. Use a thick-line helper (`Line2` style) so weight holds on retina screens.
   - Hatching goes on cut faces and on grouped volumes, 45 degrees, spacing near 6px, same ink color at 25 percent opacity. Render it as a texture drawn once to a canvas, not as geometry.
   - Add a seeded jitter of about 0.5 percent of node size to edge vertices for the drawn-by-hand feel. Seed it from the node id so the sheet looks identical on every reload. Random per frame reads as noise and makes people seasick.
   - Labels and callouts live in HTML, positioned over the canvas by projecting the node's world position each frame. Text inside WebGL goes blurry and is unreadable to screen readers.
   - Leader lines are SVG paths in an overlay: a short angled segment off the part, then a horizontal shoulder into the numbered callout. Number callouts in step order.
   - Palette, pick one and stick to it. Paper: background `#f4f1e8`, ink `#1b1b1b`, accent `#b03a2e`. Blueprint: background `#0d2b45`, lines `#cfe3f7`, accent `#ffd166`. Keep contrast at 4.5:1 or better for all text.
   - Grid floor with 5 unit major lines and 1 unit minor lines, minor at 15 percent opacity. It gives scale without noise.
   - Title block, bottom right, fixed HTML, with a thin double rule border: title, subtitle, sheet number, revision, scale, author, date.

6. **Wire the interaction.**

   - Step controls: previous and next buttons, left and right arrow keys, number keys 1 through 9 jump to a step
   - URL fragment `#step=3` restores state on load and updates on change, so people can link a specific step in a code review comment
   - Camera tweens of 600ms with ease-in-out. Honor `prefers-reduced-motion` by cutting straight to the final camera with no tween and no auto-rotate.
   - Click or tap a part to pin its callout. Escape clears it.
   - Hover raises outline weight and shows the label. Keep hit testing to a raycast against simple box proxies, not the drawn geometry.
   - An `aria-live="polite"` region announces the step title and text on change. Step buttons are real `<button>` elements in a `<nav>`.
   - A collapsed "Read as text" panel lists every step title and paragraph in order. This is the fallback when WebGL is missing and the thing search engines and screen readers actually read.

7. **Check before handing it off.** Walk this list and fix what fails:

   - [ ] File opens from disk with no console errors and no network requests in the devtools network tab
   - [ ] Three.js is vendored into the file or pinned to an exact version with an integrity hash, never a floating `@latest`
   - [ ] Every node in `links` and `steps` exists in `nodes`, checked at load with a console assertion
   - [ ] Every step has non-empty `text`, and every arrow direction matches the real caller
   - [ ] Reading the text panel alone still explains the system
   - [ ] No real hostnames, account IDs, ARNs, IPs, employee names outside the author field, customer data, or internal links
   - [ ] Keyboard alone can reach and drive every step
   - [ ] 60 fps on integrated graphics at 1440p with the full scene visible, measured, not assumed
   - [ ] Under 60 nodes and under 2 MB total
   - [ ] Geometries and materials get disposed if the page rebuilds the scene
   - [ ] Title block carries a revision letter, and you bump it when the drawing changes

## Prompt

Paste this into an agent session, fill the four bracketed parts, and let it run.

text
You are drafting an interactive 3D "how it works" sheet as a single self-contained HTML file.
It must read like an engineering drawing: flat ink lines on paper, orthographic view,
45 degree hatching, numbered callouts on leader lines, and a title block bottom right.

SYSTEM TO EXPLAIN:
[paste the component list, who calls whom, what each link carries, and the trust or process
boundaries. Use placeholder names only, no real hostnames, account IDs, or customer data.]

AUDIENCE AND GOAL:
[for example: new engineers on the team, who should come away able to say where retries happen
and which hop can lose data]

STYLE:
[paper | blueprint]

CONSTRAINTS:
[for example: 8 steps max, must work offline, must pass a screen reader pass]

Do this in order and show me the result of each stage:

1. Restate the system as a numbered list of 4 to 12 steps, one present-tense sentence each,
   naming the component that acts. Ask me about any link whose direction you had to guess.
   Do not write code yet.

2. Propose node positions on a coordinate grid. Group by tier on X, by replica on Z, by layer
   on Y. Keep coordinates on whole or half units. Show the list as a table.

3. Write the full HTML file. Requirements:
   - One file, no build step, no runtime network calls. Vendor Three.js inline or pin an exact
     version with an integrity hash.
   - A `const spec = {...}` object near the top holding title, sheet metadata, nodes, links,
     boundaries, and steps, so later edits are data edits.
   - OrthographicCamera, isometric default. MeshBasicMaterial fills in the paper color with
     polygonOffset, plus LineSegments edges from EdgesGeometry drawn on top. No lights, no
     shadows, no PBR.
   - Exactly three line weights: construction thin at low opacity, outline, and emphasis for
     the active path.
   - Canvas-generated hatch texture at 45 degrees for grouped volumes and cut faces.
   - Seeded per-node vertex jitter around 0.5 percent of node size, identical on every reload.
   - All text as HTML overlaid on the canvas by projecting world positions. No text in WebGL.
   - SVG leader lines with an angled segment then a horizontal shoulder into numbered callouts.
   - Grid floor, 5 unit major and 1 unit minor lines.
   - Fixed title block bottom right with title, subtitle, sheet number, revision, scale,
     author, date, inside a thin double rule.
   - Step controls: prev and next buttons, arrow keys, number keys, and a `#step=N` URL
     fragment that both restores and updates.
   - 600ms eased camera tweens, skipped entirely under prefers-reduced-motion.
   - Click a part to pin its callout, Escape to clear, hover to highlight.
   - aria-live region for step changes, real buttons, and a collapsed "Read as text" panel
     containing every step title and paragraph.
   - A WebGL-failure and noscript path that shows the text panel expanded.
   - Load-time assertions that every id used in links, boundaries, and steps exists in nodes.

4. Run this check and report each item as pass or fail, fixing the failures:
   no console errors from file://, no network requests, all ids resolve, every step has text,
   arrow directions correct, text panel alone explains the system, no sensitive strings,
   keyboard-only drive works, 60 fps target, under 60 nodes, under 2 MB.

5. Tell me which three facts you were least sure about, and what you assumed.

Open the file with file:// to view it. Do not start a web server.


## Variants

- **Sequence sheet.** Drop the 3D camera moves and keep the drafting style for a swimlane timeline. Same spec object, different renderer. Good for protocol handshakes.
- **Exploded view.** Add a slider that pushes layers apart along Y. Works well for a container, a pod, and a host sharing one picture.
- **Failure mode overlay.** Add `steps[].fault` with a node or link id. Draw it in the accent color with a break symbol, then show what the retry path does. Teams remember these better than the happy path.
- **Talk mode.** Bind the step index to presenter keys, hide the controls, and bump font sizes. Press the number of the step you want while on stage.

## Common failures and fixes

Z-fighting between fills and edges shows up as flickering lines. Set `polygonOffset: true` on the fill material with a factor near 1, and keep near and far planes tight.

Thin lines vanish on high density screens. Use a thick-line implementation with resolution passed in, and update it on resize.

Labels drift from their parts during camera tweens. Project positions inside the render loop, after the tween updates the camera, not on a separate timer.

A scene that reads as mush usually has too many nodes. Collapse a tier into one labeled block and link out to a second sheet. Two clear sheets beat one crowded one.

Jitter that changes every frame makes the drawing shimmer. Seed the random generator from the node id and compute the offsets once at build time.
