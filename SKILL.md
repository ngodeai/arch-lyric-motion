---
name: arch-lyric-motion
description: Build or revise portrait Arch Linux + Hyprland 3D kinetic-typography lyric videos from a user's own audio and exact lyric excerpt. Use for the approved native curved OLED camera style, phonetic typing, neon terminal/editor UI, music-player transitions, caret-following camera, reusable project and verified MP4. Not a music-generation skill or generic subtitle maker.
---

# Arch Lyric Motion

Produce an editable locally rendered lyric video with the approved V7 style:
a 3D curved Arch Linux/Hyprland desktop, Kitty → live lyrics player → Neovim
→ split editor/player, moving camera tracking the actual insertion point,
semantic per-glyph neon, detailed simulated UI interactions, and user's original
audio. V2.2 uses the approved Electric Blue skin by default: deep navy/black, crisp cobalt/electric-blue edges and cyan UI accents. Keep semantic lyric/syntax colors and original red-white NgodeAI lockup. Preserve explicitly approved elements when revising.

## Workflow

1. **Acquire the right inputs.** Use user-provided audio and exact excerpt lyrics
   (or authorized local copies). Inspect actual duration and sung excerpt.
   Never retrieve protected music, substitute a song, reconstruct missing portions,
   invent lyrics, or force unsung words into the clip. No clip yet? Ask for it.
   Ask for exact lyric excerpt or verify a transcription of supplied recording.
2. **Align pronunciation, not BPM.** Build local word/syllable/grapheme cues
   from the uploaded recording. Read [alignment.md](references/alignment.md)
   for the included local CTC/ASR and manual review workflow.
   scripts/alignment/align.py emits renderer-compatible JSON plus evidence.
   Exit 2 / review_required means never final-export; correct cues or obtain
   human timecodes, not invent timing. A hash-bound structural candidate may
   use the visibly labeled diagnostic-only preview below. For a clipped/edit
   remix with fuller supplied text, use the local excerpt-discovery route in
   alignment.md: independently observe phrases, match only user-supplied
   words in acoustic order, omit unsupported rows, and review excerpts.
   Context-dependent candidates are diagnostic hypotheses only: require a
   distinctive observed lexical anchor plus supported temporal neighbors;
   never silently promote them to confirmed lyrics or extrapolate a missing tail.
   A passing auto candidate still needs listening review.
3. **Configure and prepare.** Use [schema.md](references/schema.md). Put local
   audio path, metadata, exact words and verified cues in config. Run:

       python "$SKILL/scripts/prepare.py" config.json --out project

   Optionally merge alignment output with --alignment aligned/timed_lines.json.
   This builds an editable project, glyph cues, audio features, dynamic cover art,
   terminal/editor/player surfaces, phased 120Hz camera and actual caret tracking.
   It changes no existing project.
4. **Preview before full render.** Follow [rendering.md](references/rendering.md)
   for installation, preview, chunk reuse, QA and delivery. Render a 6–9 second
   sample crossing actual words and a movement/UI transition. Listen against
   audio (or obtain user's specific confirmation if direct listening unavailable);
   inspect decoded frames. Fix local cue/visual problems first. Do not claim
   listened-to sync if you couldn't listen or timing is model-estimated.
5. **Full export and QA.** After reviewed timing, use project render.py with
   --reviewed-sync, default 480×854 at 60fps (approved V7). Use 4.4s resumable
   chunks, one worker by default; checkpoint completed verified video-only chunks before starting the next in unstable environments. Mux original audio track once. Run qa.py and visually inspect contact
   sheet, then deliver MP4 and editable project (caches not needed) via authorized
   destination. See [choreography.md](references/choreography.md) for gates and
   revision lessons before changing motion.

## Non-negotiable motion rules

- Per-glyph typing begins at actual utterance/syllable anchors; held vowels and
  pauses hold caret. No whole-word pop, beat-only sync, or compressed tail lyrics.
  New glyphs glow briefly; no broad distracting flashes.
- Camera angles energetic and varied (alternating yaw, pitch, roll,
  macro/pullback); global smooth 120Hz interpolation. Angles aren't triggered
  by each glyph. Translate eye and target together to track the **actual
  measured glyph caret** in curved display. Follow horizontally and
  return/scroll vertically at real line change.
- Supporting hover/click, keyboard badge, completion, LSP/selection and
  launcher move with cues. Don't obscure live lyric or pretend interface
  actually launches software.
- An approved feature stays unchanged when next request is narrower:
  e.g. angle vs target, typography vs timing, UI vs camera. Compare actual
  artifact frames and hash invariant data, not just plan. Approved intervals are locked: retain exact word/glyph arrays and absolute camera/cuts; change only unapproved rows or the requested surface detail. See choreography/rendering references for preservation and recovery procedures.

Bundled fonts and normalized camera preset are reusable; project art is
generated from current metadata. No prior track audio/lyrics, generated prior
cover art, private paths or model checkpoint bundled.

Retain [attribution and font licenses](references/attribution.md) with exported
editable projects.

## Branding

Use the supplied red-white NgodeAI icon and wordmark together as a compact
transparent lower-right watermark on every export, including previews.
The watermark is a fixed screen-space composition, added after the 3D camera
and optical effects; do not rotate, crop, recolor, distort or attach it to the
monitor. Both original alpha PNGs and their hashes travel with the project.
The renderer's QA checks both visible marks at the exact screen-space position.

**Diagnostic-only alignment review:** If the local alignment result is
review_required but structurally valid and hash-bound to the supplied audio,
the default remains fail-closed. Only to inspect and correct cues, explicitly
prepare with --diagnostic-preview, then render with --preview START END.
A static SYNC REVIEW label is added to every frame. Never deliver this as a
final lyric master or mark it reviewed without actual evidence. A diagnostic
project cannot full-export, even with --reviewed-sync; after genuine review
and cue correction prepare a NEW normal project.

## Default skin

Use the generic project config palette electric-blue (default). If explicitly requested, original-pink selects the legacy preset. This changes ambient wallpaper, cover art, window/chrome and canvas surfaces only; do not hue-shift the text palette, per-character emissions, waveform colors or NgodeAI watermark. Palette-only revisions must retain identical cue/camera/source-audio hashes. Preview a matched frame before scaling up a user-requested recolor.
