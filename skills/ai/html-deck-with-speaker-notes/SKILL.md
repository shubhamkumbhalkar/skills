---
name: html-deck-with-speaker-notes
description: Turn rough material into a single-file HTML slide deck with audience-calibrated slides and a written speaker track. Use for design reviews, demos, team talks, and exec updates when you want a deck plus the words you will actually say.
tags: [presentations, slides, html, speaker-notes, technical-communication, prompt-template, writing]
---

## Overview

Most decks fail in one of two ways. Either the slides carry the whole talk and nobody can read them, or the slides look clean and the speaker has no idea what to say over them. This skill fixes both at once by writing the talk track first and the slides second, then shipping both in one HTML file that runs offline in any browser.

The output is a single `.html` file. No build step, no CDN calls, no npm install. Slides scale to the window, arrow keys advance, `n` opens a notes panel for your own screen, and browser print gives you a PDF with the notes under each slide for handouts.

Audience calibration is the part people skip. A VP, a room of senior engineers, and a customer pilot group need different openings, different depth, and different asks. The prompt below forces that choice before any slide gets written.

## Usage

### When to use

- Design reviews, architecture walkthroughs, and tech talks where you present live.
- Weekly or monthly updates to a skip-level or a partner team.
- Demo walkthroughs where the sequence of clicks matters and you want it in notes.
- Conference or internal CFP talks that need a rehearsal script with timings.
- Any deck you want to hand to a teammate who then presents it without you.

### When not to use

- Long-form written documents. A 6-pager or a design doc should stay prose.
- Decks that must live in a corporate PowerPoint template with brand review. Export the content and rebuild it there, or use this only for drafting the structure and notes.
- Heavy data visualization that needs a real charting library and live queries. Build the charts separately and drop in static images.
- Anything carrying customer data, credentials, internal hostnames, or restricted material. Decks get forwarded. Strip that content or do not build it here.

### Inputs you need before starting

Raw material (doc, notes, ticket thread, metrics), the audience, the time slot, and the one decision or action you want at the end. If you cannot name the ask, you are not ready to build slides.

## Process

### Pick the audience and the ask

Write both in one line before anything else. Example: "Audience is three senior engineers plus my manager. Ask is approval to move the auth check into the gateway."

Then set depth from this table.

| Audience | Open with | Depth | Numbers | Ask |
|---|---|---|---|---|
| Exec or VP | The decision and the cost of waiting | Interfaces and risk, no internals | Dollars, latency SLO, headcount weeks | One decision, stated on a slide |
| Peer engineers | The problem and the constraint that makes it hard | Data flow, failure modes, tradeoffs you rejected | p99, error rate, throughput | Review feedback or a design call |
| Mixed room | A 30 second concrete scenario | Shallow main line, detail in appendix slides | One headline metric | Decision from one person, context for everyone else |
| Customers or users | What they can do now that they could not before | Behavior only, zero internals | Time saved, steps removed | Try it and report back |

### Budget the slides

One slide per 90 to 120 seconds of speaking. A 20 minute slot is 10 to 13 content slides plus a title and a close. Cut to the budget before writing, not after.

Per slide: one idea, a headline that states a claim rather than a topic, at most six lines, at most twelve words per line. "Latency dropped 60% after batching" beats "Latency improvements."

### Write the notes first

For each slide write 60 to 120 words of spoken language, the way you talk, contractions included. End each note with one transition sentence into the next slide. Add an "If asked:" line for the question you expect, with the answer in two sentences.

Writing notes first exposes slides that have no story behind them. If you cannot write 60 words, delete the slide.

### Compress notes into slides

Pull only what the audience needs on screen to follow the words. Everything else stays in notes. Diagrams and numbers belong on the slide. Explanation belongs in your mouth.

### Build the single HTML file

Use the template below. Each slide is a `<section class="slide">` with a `<aside class="notes">` inside it.

### Rehearse against the clock

Read the notes out loud, time it, and cut the slowest slide. Do this once before you present. It catches more problems than any amount of slide polish.

## Prompt

Paste this into your coding agent along with your raw material.


You are building a presentation as a single self-contained HTML file. Write the
speaker notes before the slide content.

CONTEXT
- Raw material: <paste doc, notes, metrics, ticket links, or point at files>
- Audience: <role, seniority, how many, what they already know>
- Time slot: <minutes, including Q&A>
- The ask: <the one decision or action I want when I stop talking>
- Tone: <plain and technical / warm and plain / formal>
- Must mention: <facts, names, numbers that cannot be dropped>
- Must not mention: <anything confidential, unannounced, or restricted>

RULES
1. Slide budget = (speaking minutes / 1.75), rounded down, plus a title slide and
   a close slide. Do not exceed it. Tell me what you cut and why.
2. One idea per slide. Headline states a claim, not a topic. Max 6 lines, max 12
   words per line. No slide is a wall of text.
3. Calibrate depth to the audience. Execs get decisions, costs, and risk.
   Engineers get data flow, failure modes, and rejected alternatives. Customers
   get behavior only.
4. Speaker notes: 60 to 120 words per slide, written the way a person talks. End
   every note with one transition line into the next slide. Add one "If asked:"
   line with a two sentence answer to the most likely question.
5. Use real numbers from the material. If a number is missing, insert
   [NEEDS NUMBER: what] rather than inventing one. List every placeholder at the
   end of your reply.
6. Prose style: no em dashes, no semicolons, no corporate filler. Short active
   sentences. Do not use these words: leverage, robust, seamless, elevate,
   showcase, pivotal, holistic, synergy, paradigm, game-changer, delve.
7. Zero network dependencies. No CDN links, no web fonts, no external scripts or
   images. Inline all CSS and JS. The file must work with the laptop offline and
   under a strict content security policy.
8. No credentials, tokens, customer identifiers, internal hostnames, or account
   IDs anywhere in the file, including notes and comments. Use <REDACTED>
   placeholders and flag each one to me.
9. Close with a slide that states the ask in one sentence, plus a backup slide
   list for Q&A material you cut.

OUTPUT
- One file: <name>.html, using the provided template structure.
- Then a short plan table: slide number, headline, seconds, purpose.
- Then the list of placeholders and redactions I need to fill in.


Follow-up prompts that pay off:

- "Cut this to 12 minutes. Show me which slides merge and which move to backup."
- "Rewrite for a VP who has 7 minutes and has never heard of this system."
- "Give me three questions this deck invites but does not answer, with answers."
- "Read slide 6 back as pure spoken text and tell me where I lose the room."

## Template

Save as `deck.html`. Replace the title, the slides, and the footer label. Keys: arrows or space to move, `n` for the notes panel, `Home` and `End` to jump, browser print for PDF with notes.

html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Deck title</title>
<style>
  :root{--bg:#10131a;--fg:#f3f5f9;--muted:#98a2b3;--accent:#ff9f1c;--line:#262c36}
  *{box-sizing:border-box}
  html,body{margin:0;height:100%;background:#000;color:var(--fg);
    font:16px/1.55 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
  #stage{position:fixed;inset:0;display:grid;place-items:center;overflow:hidden}
  .slide{position:absolute;width:1280px;height:720px;background:var(--bg);
    padding:72px 88px;display:none}
  .slide.active{display:block}
  h1{font-size:54px;line-height:1.08;margin:0 0 24px}
  h2{font-size:38px;line-height:1.2;margin:0 0 22px}
  p,li{font-size:26px;margin:0 0 14px}
  ul{padding-left:30px}
  .kicker{color:var(--accent);font-size:17px;letter-spacing:.14em;
    text-transform:uppercase;margin:0 0 14px}
  .big{font-size:92px;font-weight:700;line-height:1;margin:0 0 8px}
  .muted{color:var(--muted)}
  .cols{display:grid;grid-template-columns:1fr 1fr;gap:44px}
  pre{font-size:20px;background:#0a0d12;border:1px solid var(--line);
    border-radius:8px;padding:18px;overflow:auto}
  footer{position:absolute;left:88px;right:88px;bottom:30px;display:flex;
    justify-content:space-between;color:var(--muted);font-size:15px}
  .notes{display:none}
  #notes{position:fixed;inset:auto 0 0 0;max-height:38vh;overflow:auto;
    background:#161a21;border-top:1px solid var(--line);padding:14px 22px;
    font-size:15px;line-height:1.6;display:none}
  #notes.show{display:block}
  #bar{position:fixed;top:0;left:0;height:3px;width:0;background:var(--accent)}
  @media print{
    html,body{background:#fff;color:#000}
    #stage{position:static;display:block}#bar,#notes{display:none}
    .slide{display:block!important;position:static;width:100%;height:auto;
      background:#fff;color:#000;padding:28px;transform:none!important;
      page-break-after:always;border-bottom:1px solid #ccc}
    .slide h1,.slide h2{color:#000}
    .notes{display:block;margin-top:20px;padding-top:12px;border-top:1px solid #999;
      font-size:12px;color:#333}
    footer{position:static;margin-top:16px}
  }
</style>
</head>
<body>
<div id="bar"></div>
<div id="stage">

  <section class="slide">
    <p class="kicker">Design review</p>
    <h1>Claim-style title goes here</h1>
    <p class="muted">Your name, team, date</p>
    <aside class="notes">
      <p>Open with the concrete scenario, not the agenda. Say who is in the room
      and what you want from them by the end.</p>
      <p>Next: the problem.</p>
      <p><b>If asked:</b> yes, this is scoped to one service. Cross-service work
      is a follow-up.</p>
    </aside>
    <footer><span>Team name</span><span>1</span></footer>
  </section>

  <section class="slide">
    <h2>Requests time out at p99 under retry storms</h2>
    <ul>
      <li>p99 hits 4.2s during retries, SLO is 800ms</li>
      <li>Retries triple load on the slowest shard</li>
      <li>Two incidents last quarter, both self-inflicted</li>
    </ul>
    <aside class="notes">
      <p>Give the incident in one sentence, then the number. Pause after 4.2s.
      Do not explain the fix yet.</p>
      <p>Next: why the obvious fix does not work.</p>
      <p><b>If asked:</b> the client already backs off. The problem is fan-out,
      not interval.</p>
    </aside>
    <footer><span>Team name</span><span>2</span></footer>
  </section>

  <section class="slide">
    <p class="kicker">The ask</p>
    <h1>Approve moving the auth check to the gateway</h1>
    <p class="muted">Two engineer weeks, rollback behind a flag</p>
    <aside class="notes">
      <p>State the ask, then stop talking. Let the silence do the work.</p>
      <p><b>If asked:</b> backup slides cover the latency math and the migration
      order.</p>
    </aside>
    <footer><span>Team name</span><span>3</span></footer>
  </section>

</div>
<div id="notes"></div>
<script>
  var slides=[].slice.call(document.querySelectorAll('.slide')),i=0,
      bar=document.getElementById('bar'),panel=document.getElementById('notes');
  function fit(){var s=Math.min(innerWidth/1280,innerHeight/720);
    slides.forEach(function(el){el.style.transform='scale('+s+')';});}
  function show(n){i=Math.max(0,Math.min(slides.length-1,n));
    slides.forEach(function(el,k){el.classList.toggle('active',k===i);});
    bar.style.width=((i+1)/slides.length*100)+'%';
    var nt=slides[i].querySelector('.notes');
    panel.innerHTML=nt?nt.innerHTML:'<p class="muted">No notes.</p>';
    history.replaceState(null,'','#'+(i+1));}
  addEventListener('keydown',function(e){
    if(e.key==='ArrowRight'||e.key==='PageDown'||e.key===' ')show(i+1);
    else if(e.key==='ArrowLeft'||e.key==='PageUp')show(i-1);
    else if(e.key==='Home')show(0);
    else if(e.key==='End')show(slides.length-1);
    else if(e.key==='n')panel.classList.toggle('show');});
  addEventListener('resize',fit);fit();
  show((parseInt(location.hash.slice(1),10)||1)-1);
</script>
</body>
</html>


Presenting with it: open the file, mirror your display rather than extending it only if you are reading from the laptop, and press `n` just before you start. The notes panel sits over the bottom of the slide, so hide it with `n` if you are projecting a single screen.

## Checklist before you present

- Every slide headline is a claim a reader can agree or disagree with.
- No slide exceeds six lines, and you can read the smallest text from the back of the room.
- Every slide has notes, and every note ends with a transition.
- The ask appears on a slide in one sentence.
- Every `[NEEDS NUMBER]` and `<REDACTED>` placeholder is resolved or deliberately left.
- The file opens with the laptop in airplane mode.
- You read the whole thing out loud once and it fit the slot with two minutes to spare.
- No credentials, customer data, hostnames, or account IDs in the markup or the notes.

## Variations worth keeping

Build a second file in the same style for your standing updates and reuse the structure each week. Keep a `backup.html` of cut slides so Q&A material stays one key away. For talks you give more than once, keep the notes as the source of truth and rebuild the slides when the audience changes.
