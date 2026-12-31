# Installation, preview, export and QA

Python ≥3.10, supported Node.js ≥20, ffmpeg and ffprobe on PATH, standard
Python/Node dependencies. Install in suitable isolated environment.
No remote services, embedded model or credentials.

    SKILL=/absolute/path/arch-lyric-motion
    python -m pip install -r "$SKILL/scripts/requirements.txt"
    npm install --prefix "$SKILL/scripts"
    export NODE_PATH="$SKILL/scripts/node_modules${NODE_PATH:+:$NODE_PATH}"

Optional acoustic alignment: install scripts/alignment/requirements.txt
and bring compatible locally installed model/tokenizer and optional ASR.
See [alignment.md](alignment.md); don't download protected tracks or bundle
model weights. For standalone project run npm install --prefix project
instead of exporting NODE_PATH pointing to skill. Prepare locates skill
scripts/node_modules automatically.

    python "$SKILL/scripts/prepare.py" config.json --out project
    # optional: --alignment aligned/timed_lines.json
    python project/render.py project --preview 4 12 --jobs 1
    python project/qa.py project project/TRACK-SLUG_preview.mp4 --start 4 --out project/qa-preview
    # Listen and inspect BEFORE full export; reprepare into a new folder if needed.
    python project/render.py project --reviewed-sync --jobs 1
    python project/qa.py project project/TRACK-SLUG_final.mp4 --out project/qa-final

TRACK-SLUG is sanitized title in project.json; renderer prints actual path.
Use --out to choose filename. Preview range must lie within supplied clip,
snapped to frame boundaries; use printed actual start for QA. Use
--reviewed-sync only after listening review or explicit confirmed timing.
If direct listening unavailable, do not claim listened. Show preview and
request local feedback or use verified user timecodes. Default 480×854 60fps;
scale both even dimensions together (e.g. 720×1280). 240×426 @30fps acceptable
for smoke test, not final quality claim. FPS divides camera's 120Hz.

### Resumability and fidelity

- Video-only chunks retain global frame times, not local resets. 4.4s default,
  one worker; increase explicitly only when host resources are reliable. Inspect logs under project/chunks
  content signature. Cache keyed by scripts/assets/audio/camera and render
  settings. Reuse only exact verified frame count; atomic part-to-final rename.
  After interruption rerun same command. Do not reprepare existing project.
- Concat exact H.264 frame chunks then mux original user audio once AAC
  192kb/s from original timebase; no pitch/rate/volume edits, generated
  soundtrack, analysis stem or new music. Verify decode, frames, start times,
  durations, audio identity and decoded waveform correlation; silent smoke
  test uses RMS.
- qa.py validates cue word order, glyph arrays and monotonic timing, camera
  invariants, audio hash, and decoded contact sheet. Metrics don't prove
  phonetic correctness or aesthetic quality. Inspect moving preview and listen.
- Deliver MP4 + editable archive with scripts, JSONs, licensed fonts,
  generated graphics and user audio; omit cache chunks and installed deps.
  Deliver only authorized recipients.
- If host resets, save source checkpoint and completed files before lengthy
  exports; continue from matching source. Don't claim completion before
  successful render, decode, upload.

### Smoke test without music

    python "$SKILL/examples/make_fixture.py" /tmp/arch-fixture
    python "$SKILL/scripts/prepare.py" /tmp/arch-fixture/fixture.json --out /tmp/arch-fixture/project
    python /tmp/arch-fixture/project/render.py /tmp/arch-fixture/project --width 240 --height 426 --fps 30 --jobs 1
    python /tmp/arch-fixture/project/qa.py /tmp/arch-fixture/project /tmp/arch-fixture/project/signal-garden_final.mp4

Original neutral text and silent WAV only. It tests layout, camera and
portable pipeline, not accuracy of actual singing model.

Windows PowerShell: after installing dependencies to the skill scripts folder,
set the shared dependency location with
$env:NODE_PATH = (Join-Path $SKILL 'scripts/node_modules')
or install locally with npm install --prefix project before standalone renders.

### Screen-space NgodeAI branding

The original NgodeAI icon and wordmark PNGs are included in assets and copied
to each project. Watermark class composites both, side-by-side and centered,
after the curved-camera projection, neon/bloom and vignette. At 480×854 the
icon is 22 px tall, wordmark 15 px, gap 6 px, right margin 17 px, bottom margin
18 px. Scale to output width (minimum readable height on preview sizes).
No opaque box; only a small translucent drop shadow for readability. The
source PNG bytes stay intact. Changing the brand assets invalidates cached
chunks automatically. QA verifies source hashes and fixed expected location
on multiple actual decoded native-resolution frames; inspect visual contrast
in the rendered contact sheet, not only the transparent overlay.

### Diagnostic-only alignment preview (explicit opt-in)

When align.py returns review_required and supplies a structurally valid
candidate with exact audio_sha256 and duration, default prepare still rejects
it. To make a visual review sample only:

    python "$SKILL/scripts/prepare.py" config.json --alignment aligned/timed_lines.json --diagnostic-preview --out sync-review-project
    python sync-review-project/render.py sync-review-project --preview 4 12
    python sync-review-project/qa.py sync-review-project sync-review-project/TRACK-SLUG_sync-review.mp4 --start 4

The candidate's words, ordering, syllables, timestamps, source hash and
duration undergo normal checks. Draft/error/missing hash are refused.
The project is explicitly diagnostic_only with status review_required;
every rendered frame has a fixed SYNC REVIEW label in the top-left plus
NgodeAI watermark bottom-right. Full export is prohibited even when the
reviewed-sync flag is provided. Review audio and correct actual phonetic
cues, then create a NEW project from a genuinely confirmed alignment config,
without diagnostic-preview. No relabeling existing diagnostic footage as final.
The QA report checks both the label and brand lockup in decoded frames.

### Recovery and approved-prefix invariants

In a host prone to disconnects, prioritize durability: use --jobs 1 and finish/checkpoint one 4.4s chunk at a time. If a single chunk repeatedly dies before its MP4 header finalizes, reduce chunk length to 2.2s. Do not treat a partial file as valid. Before computing the next part, verify exact frame count and decode the completed video-only chunk; save it durably (with its cache signature, global frame start and count) along with the editable project. On restore, put byte-identical completed chunks back under the matching cache signature. Reuse only inputs with identical hashes; never render again merely because the host restarted. If approved chunks have mixed lengths, concatenate verified video-only pieces in global-frame order, confirm total frames and continuous joins, then mux the original source audio once. Save the completed MP4 immediately after full decode and before time-consuming secondary visual checks; verify secondary QA by restoring the durable MP4 if necessary. Keep interim checkpoint artifacts separate from the final deliverable.

When modifying only theme or other approved-independent appearance, compare cue/timeline, camera and original-audio hashes. Don't regenerate already approved timing or change orbit gratuitously. When appending lyrics after a user-approved range, pin prior absolute cut times and approved camera samples/cues; blend the new measured-caret translation smoothly after the approved boundary. Never use a palette request as an opportunity to modify sound, camera, text or timing.

Palette regression smoke test (neutral synthetic silent fixture, no song):

    python "$SKILL/examples/test_palette.py" /tmp/arch-palette-test --render

This prepares default Electric Blue and explicit original-pink, verifies exact
cue/camera/audio/brand parity, rejects an invalid preset, and optionally
renders and decodes a short blue sample. Use a new output directory each run.
