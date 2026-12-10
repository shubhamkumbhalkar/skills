---
name: visual-style-prompt-builder
description: Turn a rough visual idea into a reusable style card with a positive prompt, a negative prompt, model-specific variants, and a shot-by-shot video plan. Use it for image generation, motion design, diagrams, doc and slide art, launch posts, and keeping one look consistent across dozens of renders.
tags: [prompt-engineering, image-generation, video, motion-design, creative-direction]
---

## Overview

Most image and video prompts fail for one reason. The writer names a mood instead of naming a process. "Cinematic, beautiful, highly detailed" gives the model nothing to hold onto, so every render drifts. "Risograph duplicator print, two inks only, fluorescent pink over medium blue, 1mm registration offset, visible roller streaks on uncoated paper" gives it a recipe.

Big public style galleries make this concrete. The odysseus project (github.com/shihaanhussain/odysseus) catalogs 5,001 animation, motion, and image styles, each with a prompt, a negative prompt, and a video plan. The lesson is in the structure, not the count. A style is a small reusable asset with four parts: a name, a look spec, a suppression list, and a motion spec.

This skill builds those assets. You describe what you want in one sentence. The agent returns a style card you can save, reuse, hand to a teammate, and diff later. The same card then produces a Midjourney prompt, a Flux prompt, an SDXL prompt with weights, and a Veo or Kling video plan without you rewriting the look from scratch each time.

For engineers, the practical wins are diagrams that match across a design doc, README headers that look deliberate, slide art that holds one look for 30 slides, and short demo videos that do not look like stock.

## Usage

Use it when:

- You need the same look across many images, such as a doc set, a slide deck, a blog series, or an icon family.
- A prompt gives good results once and junk the next four times, and you want to pin down why.
- You are moving a still look into motion and need camera moves, timing, and shot order.
- You want to port one look across models, from Midjourney to Flux to SDXL to a video model.
- Someone sends a reference image and asks "make more like this" and you need the look written down.
- You are building a prompt library, a design system for generated art, or a team style guide.

Skip it when:

- You want one throwaway image and do not care about repeating it. Write a plain prompt.
- The task is photo editing of an existing asset, such as background removal or upscaling.
- The output is a precise technical diagram with exact labels and topology. Use a diagram tool, then apply a style card only to decorative framing.
- You are copying a living artist's signature look. Describe the technique and the materials instead, and never put the artist's name in the prompt.

## Process

1. **Read the brief.** Pull out subject, action, setting, delivery format, aspect ratio, and target model. Ask at most two questions if a blocker exists, then assume and state the assumption.
2. **Pick a style family.** Name one family from the reference lists below, or name two and declare which one leads. "Cel animation leading, risograph print as texture layer" beats a soup of adjectives.
3. **Write the look spec.** Fill six fields with physical nouns: medium and process, line quality, color rule, light, texture and artifacts, composition and framing. No mood words allowed in these fields.
4. **Build the positive prompt** with the slot order in the Prompt section. Front-load the style family and the medium, because most samplers weight early tokens harder.
5. **Build the negative prompt** from style leaks first, then artifacts, then anatomy, then watermarks. Only list what this style can plausibly drift toward. A 40-word catch-all negative prompt fights your positive prompt.
6. **Write the motion spec** if video is in scope. Camera move, subject motion, frame rate feel, timing, transitions, and a loop rule.
7. **Produce model variants.** Same look, different syntax and parameter names. Note where a model ignores negatives.
8. **Write the video plan** as a beat sheet with timecodes, one line per shot, plus the style-lock settings that keep shots matching.
9. **Run the self-check** at the bottom. Strip any word that does not change a pixel.

## Prompt

Paste this into your agent. Fill the brief line and run it.


You are a creative director and prompt engineer. Build one reusable style card
from my brief. Physical description only. No mood adjectives in the look spec.

BRIEF: <subject, action, setting, delivery format, aspect ratio, target model(s),
        motion yes or no, reference image attached yes or no>

Rules:
- Name the style family first. If you blend two, say which leads and which is
  the texture or accent layer.
- Describe process and materials, not vibes. "Gouache on cold-press paper,
  visible brush edges, 4-color limit" not "artistic and expressive".
- Never name a living artist. Describe the technique, tools, era, and printing
  or rendering process that produce the look.
- Put the style family and medium in the first 12 words of the positive prompt.
- Keep the negative prompt under 20 items and make each one a drift this
  specific style is likely to produce.
- Give real numbers: ink counts, grain size, focal length, aspect ratio, fps,
  shot durations in seconds, hex colors where a palette is fixed.

Return exactly these sections:

1. STYLE CARD (YAML) with fields:
   style_id (kebab-case), name, family, lineage (era and process in one line),
   look: {medium, line, color, light, texture, composition},
   palette: 3 to 5 hex values with role labels,
   motion: {camera, subject, timing, transitions, loop_rule}

2. POSITIVE PROMPT, model-agnostic core, one paragraph, slot order:
   [style family] + [medium and process] + [subject] + [action] + [setting] +
   [line and color rule] + [light] + [texture and artifacts] +
   [composition and framing] + [lens or format] + [finish]

3. NEGATIVE PROMPT, grouped and labeled:
   style leaks / render artifacts / anatomy and form / text and UI

4. MODEL VARIANTS, one block each, only for models in my brief:
   - Midjourney: prompt plus --ar --stylize --chaos --no and a seed note
   - Flux: prompt rewritten as plain prose sentences, with a note that Flux
     mostly ignores negative prompts, so convert each negative into a positive
     constraint
   - SDXL or SD 1.5: prompt with (token:weight) emphasis, plus suggested steps,
     CFG, sampler, and the negative prompt verbatim
   - Nano Banana or Gemini image: instruction-style edit prompt that names what
     to keep from the input image
   - Veo, Sora, Kling, or Runway: text prompt with camera move written as a
     sentence, since these have no negative field

5. VIDEO PLAN (only if motion is in scope), a table:
   timecode | shot | framing | camera move | subject motion | style lock | audio

6. CONSISTENCY SETTINGS: seed policy, style token or trigger word, reference
   image weight, character or subject sheet needs, and what to re-render first
   if shot 3 does not match shot 1.

7. THREE VARIATIONS of the style card, each changing exactly one axis
   (palette, light, or texture), with the one-line diff stated.


## Style families to pull from

Pick a family, then specify the process inside it.

**Drawn and painted:** cel animation, limited animation on twos, rotoscope, ink wash, watercolor on cold-press, gouache, oil impasto, charcoal and white chalk, colored pencil, marker comp, airbrush, botanical plate, anatomical plate, cartography, storyboard sketch, matte painting.

**Print and reproduction:** risograph, screenprint with halftone, woodblock, linocut, letterpress, cyanotype, newsprint 4-color misregistration, comic book Ben-Day dots, manga screentone, zine photocopy, embossed foil.

**Photographic:** 35mm color negative, large format sheet film, Polaroid peel-apart, cross-processed slide film, infrared, long exposure light trails, tilt-shift, macro with 2mm depth of field, flash-on-camera snapshot, daguerreotype, wet plate collodion.

**Dimensional and craft:** claymation, puppet stop motion, paper cutout, kirigami, pixilation, felted wool, embroidery and cross-stitch, stained glass, tile mosaic, sand animation, light painting, miniature set with forced perspective.

**Digital and synthetic:** flat vector, isometric technical illustration, blueprint and wireframe, pixel art with a fixed palette, voxel, low-poly untextured, toon-shaded 3D with outline pass, PBR photoreal render, clay render with ambient occlusion only, chrome and liquid metal, holographic foil, CRT phosphor, VHS tracking error, datamosh, ASCII and ANSI art, oscilloscope vector display.

**Collage and process:** photomontage with cut edges, double exposure, xerox degradation across generations, torn paper layers, scanned object with flatbed shadow.

## Camera and motion vocabulary

Name the move. Models respond to craft terms far better than to "cinematic".

**Camera position change:** push in, pull out, dolly left or right, truck, crane up, crane down, orbit or arc shot, drone pullback, top-down descent.

**Camera rotation only:** pan, tilt, whip pan, roll.

**Lens and focus:** rack focus from foreground to subject, dolly zoom, zoom punch-in, breathing handheld, locked-off tripod, gimbal glide.

**2D motion:** multiplane parallax with 3 layers, scale-and-slide on a still, Ken Burns with 4 percent drift, animated matte reveal, kinetic type on beat.

**Timing:** hold on twos for a hand-drawn feel, 8 fps stop motion stutter, speed ramp from 100 to 25 percent, 180 degree shutter motion blur, no blur for a crisp stop-motion look.

**Transitions:** hard cut on beat, match cut on shape, whip pan transfer, morph cut, dip to paper white, iris wipe.

**Loop rule:** state whether the last frame must return to frame one, and what must be identical for the cut to read clean.

## Negative prompt rules by model

- **SDXL and SD 1.5** honor negatives well. Order matters less than specificity. Keep it under 20 items.
- **Flux** largely ignores a negative prompt at normal guidance. Convert each negative into a positive constraint. Instead of "no text", write "clean paper with no printed characters".
- **Midjourney** uses `--no item, item`. It behaves like a soft weight, not a hard ban. Two or three items work. A long `--no` list washes out the image.
- **Veo, Sora, Kling, Runway** have no negative field. Put constraints in the sentence: "the camera stays locked off and the subject never leaves frame".
- **Nano Banana and Gemini image editing** respond to keep-and-change instructions. Say what to preserve from the input, then the single change.

Four buckets, in this order of payoff:

1. **Style leaks:** the neighboring style the model wants to default to. For flat vector, suppress "3D render, soft shadow, gradient mesh, bevel". For 2D animation, suppress "photoreal, depth of field, subsurface scattering".
2. **Render artifacts:** banding, jpeg blocks, oversharpened halos, plastic skin, blown highlights, mushy background.
3. **Anatomy and form:** six fingers, fused limbs, warped wheels, bent straight lines, broken perspective. List only what your subject risks.
4. **Text and UI:** watermark, signature, caption bar, logo, border frame, cropped edge.

## Consistency across renders

- **Lock a seed** for the look, then vary only the subject line. Record the seed in the style card.
- **Use one style token** repeated verbatim in every prompt, such as "riso two-ink flat print". Copy and paste it, do not paraphrase.
- **Feed a reference image** with a weight that bites but does not copy. Midjourney `--sref` around 100, IP-Adapter around 0.5 to 0.7 for SDXL.
- **Build a subject sheet** before any sequence: front, three-quarter, profile, plus a color callout. Generate it once, then reference it in every shot.
- **Render shot 1 last** for a sequence. Lock the style on the hardest shot first, usually the one with the most subject motion, then match the easy shots to it.
- **When shot 3 drifts**, change one axis at a time. Seed, then reference weight, then prompt wording. Changing all three teaches you nothing.

## Output template

yaml
style_id: riso-two-ink-poster
name: Risograph two-ink poster
family: print-reproduction
lineage: 1980s Japanese duplicator printing, soy ink on uncoated stock
look:
  medium: risograph duplicator print, uncoated 100gsm paper
  line: thick hand-inked contour, 1mm registration offset between inks
  color: two inks only, overlap reads as a third value, paper white is the fourth
  light: flat, no gradients, no cast shadows
  texture: ink mottling, roller streaks, occasional dust speck and drum line
  composition: centered subject, wide top margin, heavy text block lower third
palette:
  - "#FF48B0  fluorescent pink, ink 1"
  - "#0078BF  medium blue, ink 2"
  - "#5A2A86  overlap purple"
  - "#F4F1E8  paper white"
motion:
  camera: locked off, no move
  subject: 2-frame hold at 12 fps, 1px paper jitter
  timing: cut every 1.5s on the beat
  transitions: hard cut, no dissolve
  loop_rule: last frame matches frame one exactly, jitter offset reset to zero


## Self-check before you ship the card

- Every look field names a material, a tool, or a measurement. No mood words.
- The style family and medium sit in the first 12 words of the positive prompt.
- The palette has hex values and role labels.
- Each negative item is a drift this style actually produces.
- No living artist is named anywhere.
- The video plan has real timecodes that sum to the target duration.
- Someone else could read the card and get a matching render without asking you a question.
- Any word you cannot tie to a visible pixel change is gone.
