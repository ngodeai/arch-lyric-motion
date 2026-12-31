<div align="center">

<img src="arch-lyric-motion/assets/ngodeai-wordmark.png" alt="NgodeAI" height="56">

# Arch Lyric Motion

**Portrait 3D kinetic-typography lyric videos — rendered locally from your own audio and exact lyrics.**

A 3D curved Arch Linux + Hyprland desktop where typing *is* the choreography: per-glyph phonetic typing in Neovim, a live lyrics player, simulated UI interactions, and a 120 Hz camera that tracks the real insertion caret.

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![Node 20+](https://img.shields.io/badge/Node.js-20%2B-339933?logo=node.js&logoColor=white)](#requirements)
[![ffmpeg](https://img.shields.io/badge/ffmpeg-required-007808?logo=ffmpeg&logoColor=white)](#requirements)
[![Local only](https://img.shields.io/badge/inference-100%25%20local-00b4d8)](#privacy-and-authorship)
[![Output](https://img.shields.io/badge/output-480%C3%97854%20%4060fps-3a86ff)](#full-export-and-qa)

</div>

---

## Demos

Real exports produced by this skill. GIFs are previews — click through for the full 60 fps MP4 with audio.

| | |
|---|---|
| <img src="arch-lyric-motion/demo/preview-jj-perlahan.gif" alt="JJ Perlahan demo" width="280"> | <img src="arch-lyric-motion/demo/preview-merry-christmas.gif" alt="Merry Christmas demo" width="280"> |
| **JJ — Perlahan** · Arch/Hyprland V7 · 26s · 60 fps<br>[▶ Watch MP4](arch-lyric-motion/demo/JJ_Perlahan_Arch_Hyprland_V7_FINAL.mp4) | **Merry Christmas, Please Don't Call** · 26s · 30 fps · diagnostic sync-review render<br>[▶ Watch MP4](arch-lyric-motion/demo/NgodeAI_Merry_Christmas_Please_Dont_Call_SYNC_REVIEW.mp4) |

The second clip is a labeled `SYNC REVIEW` diagnostic render — the fail-closed preview that adds a static watermark to every frame until cues pass listening review. It is never a final master.

---

## What it renders

- **3D curved OLED desktop** — native CPU ray-cylinder projection of a portrait virtual monitor (836×1310) inside a 480×854 @ 60 fps frame, with 120 Hz interpolated camera motion.
- **Kitty → live lyrics player → Neovim → split editor/player** — the full workspace sequence with Waybar, Arch/Hyprland labels, fastfetch, Cava/btop widgets, LSP diagnostics, minimap, and statusline.
- **Per-glyph typing synced to utterance** — glyph onsets land on actual syllable anchors; held vowels and pauses hold the caret. No whole-word pop, no beat-only guessing.
- **Caret-following camera** — yaw/pitch/roll orbit plus eye+target translation that follows the measured glyph caret on the curved surface, with dynamic scroll on long rows.
- **Electric Blue skin (default)** — deep navy/black, cobalt rims, cyan UI accents. Legacy `original-pink` palette stays available; lyric semantic colors and the red-white NgodeAI lockup are never hue-shifted.
- **Your audio, untouched** — original track muxed once at the end; no pitch, rate, or volume edits, no generated soundtrack.
- **Fail-closed alignment** — low-confidence or unreviewed timing cannot silently become a final export.
- **QA-gated delivery** — `qa.py` checks cue order, glyph arrays, monotonic timing, camera invariants, audio hash, and produces a decoded contact sheet.

---

## Pipeline

```mermaid
flowchart LR
    A[Your audio] --> D[prepare.py]
    B[Exact lyric excerpt] --> C[align.py]
    C -->|timed_lines.json| D
    D --> P[Editable project]
    P --> R[render.py<br/>preview 6-9s]
    R --> L{Listen + inspect}
    L -->|revise cues| D
    L -->|ok| F[render.py --reviewed-sync<br/>resumable chunks]
    F --> Q[qa.py]
    Q --> M[Final MP4<br/>+ editable project]
```

1. **Acquire inputs** — your audio and the exact lyric excerpt (never scraped, ripped, or invented).
2. **Align pronunciation** — local CTC/ASR emits `timed_lines.json` with evidence; anything uncertain is flagged `review_required`.
3. **Prepare** — compiles config + cues into an editable project: glyph cues, audio features, generated cover art, terminal/editor/player surfaces, 120 Hz camera plan, caret tracking.
4. **Preview** — render a 6–9 s window crossing real words and a UI transition; listen and inspect decoded frames.
5. **Export & QA** — resumable 4.4 s chunks, original audio muxed once, QA contact sheet, deliver MP4 + project (caches omitted).

---

## Requirements

- Python ≥ 3.10
- Node.js ≥ 20
- `ffmpeg` and `ffprobe` on `PATH`
- Optional acoustic alignment: extra requirements + your own **local** CTC ONNX model and tokenizer (faster-whisper optional for independent ASR verification)

No remote services, no embedded model weights, no credentials.

## Quick start

```bash
SKILL=/absolute/path/arch-lyric-motion

# Install renderer deps
python -m pip install -r "$SKILL/scripts/requirements.txt"
npm install --prefix "$SKILL/scripts"
export NODE_PATH="$SKILL/scripts/node_modules${NODE_PATH:+:$NODE_PATH}"

# Optional: alignment deps
python -m pip install -r "$SKILL/scripts/alignment/requirements.txt"
```

### 1. Write a config

See [`references/schema.md`](arch-lyric-motion/references/schema.md) for the full contract. Minimal shape:

```json
{
  "title": "Signal Garden",
  "subtitle": "Local audio",
  "palette": "electric-blue",
  "audio": "my-authorized-clip.wav",
  "language": "id",
  "lyrics": ["Neon rises", "Quiet screens glow"],
  "words": [
    {"text": "Neon", "start": 0.4, "end": 0.9,
     "syllables": [
       {"text": "Ne", "start": 0.4, "end": 0.65},
       {"text": "on", "start": 0.65, "end": 0.9}
     ],
     "glyphOnsets": [0.4, 0.50, 0.65, 0.80]},
    {"text": "rises", "start": 0.95, "end": 1.5},
    {"text": "Quiet", "start": 1.8, "end": 2.4},
    {"text": "screens", "start": 2.45, "end": 3.0},
    {"text": "glow", "start": 3.1, "end": 3.8}
  ],
  "cuts": [1.6, 2.7, 3.5],
  "bpm": 120,
  "maxRowGraphemes": 23
}
```

### 2. Prepare, preview, export

```bash
# Build editable project (optionally merge aligned/timed_lines.json)
python "$SKILL/scripts/prepare.py" config.json --out project
python "$SKILL/scripts/prepare.py" config.json --out project \
  --alignment aligned/timed_lines.json

# Preview a 6–9 s window, listen, inspect frames BEFORE full export
python project/render.py project --preview 4 12 --jobs 1
python project/qa.py project project/TRACK-SLUG_preview.mp4 --start 4 --out project/qa-preview

# Full export after reviewed timing
python project/render.py project --reviewed-sync --jobs 1
python project/qa.py project project/TRACK-SLUG_final.mp4 --out project/qa-final
```

`TRACK-SLUG` is derived from the sanitized title in `project.json`; the renderer prints the actual path. Default output is 480×854 @ 60 fps; even dimensions scale together (e.g. 720×1280).

### Smoke test without music

```bash
python "$SKILL/examples/make_fixture.py" /tmp/arch-fixture
```

Generates a synthetic silent fixture that exercises the pipeline end to end.

---

## Alignment workflow

`scripts/alignment/` turns your recording into renderer-ready cues:

- Character-level CTC ONNX alignment with configurable stride, normalization, blank ID, and word separator.
- Optional local vocal separation (`--stem vocals.wav` or compatible MDX model) for analysis only — never substitutes the rendered audio.
- Optional local faster-whisper verification (`local_files_only=True`).
- Exit code `2` / `review_required` means **stop**: correct cues or supply human timecodes. Timing is never invented.
- Excerpt discovery for clipped/remix edits: observe phrases locally, match only user-supplied words in acoustic order, omit unsupported rows, and review.

Read [`references/alignment.md`](arch-lyric-motion/references/alignment.md) for the full workflow and model contract.

### Diagnostic-only preview

If alignment is `review_required` but structurally valid and hash-bound to the audio, you can inspect cues with:

```bash
python "$SKILL/scripts/prepare.py" config.json --out project --diagnostic-preview
python project/render.py project --preview 4 12
```

Every frame carries a static `SYNC REVIEW` label. Diagnostic projects can never be full-exported, even with `--reviewed-sync`. After genuine listening review and cue correction, prepare a **new** normal project.

---

## Project layout

```
arch-lyric-motion/
├── SKILL.md                     # Operating contract for agents
├── assets/                      # Fonts (+ OFL/upstream licenses), camera preset, NgodeAI lockup
├── demo/                        # Sample exports and preview GIFs
├── examples/                    # Silent fixture generator + guard/palette/diagnostic tests
├── references/
│   ├── alignment.md             # Local acoustic alignment workflow
│   ├── attribution.md           # Upstream motion design + font licenses
│   ├── choreography.md          # Visual grammar, motion gates, revision rules
│   ├── rendering.md             # Install, preview, chunked export, QA, delivery
│   └── schema.md                # Config + exact cue contract
└── scripts/
    ├── prepare.py               # Config + cues → editable project
    ├── render.py                # Chunked renderer (reference-friendly entry)
    ├── native-render.py         # Canvas + CPU ray projection renderer
    ├── native-shell.mjs         # Desktop/UI/lyric compositor
    ├── camera.py                # 120 Hz orbit + caret tracking
    ├── desktop_assets.py        # Generated wallpaper/cover/UI chrome
    ├── qa.py                    # Cue, camera, audio-hash, contact-sheet QA
    ├── watermark.py             # Screen-space NgodeAI lockup
    ├── interactions.js          # Simulated hover/click/keyboard choreography
    ├── export-caret.mjs         # 120 Hz caret layout export
    ├── arch-shell.js            # Shell/UI surface definitions
    └── alignment/               # Local CTC alignment CLI + tests
```

---

## Design rules (non-negotiable)

- Typing starts at real utterance/syllable anchors; held vowels and pauses hold the caret.
- Camera angles vary smoothly and are **not** triggered per glyph; eye and target translate together to track the actual caret.
- Simulated UI (hover, click, LSP, launcher) follows cues, never obscures live lyrics, and never claims to launch real software.
- Approved elements stay locked on narrower revisions: cue/camera/source-audio hashes remain identical for palette-only changes; approved intervals retain exact word/glyph arrays and absolute camera/cuts.
- Watermark is a fixed screen-space composition added after 3D camera and optical effects — never rotated, cropped, recolored, or attached to the monitor.

---

## Privacy and authorship

- Runs fully local. No network calls, no hosted inference, no credentials, no bundled song audio or lyrics.
- You supply the audio and exact lyric excerpt (or authorized local copies). The skill never retrieves protected music, substitutes a song, reconstructs missing audio, or invents lyrics.
- The alignment CLI ships no audio, model checkpoints, or fixtures; bring your own locally licensed model.
- Deliver exports only to authorized recipients.

## Attribution & licenses

- Motion design adapted from [vscode-lyric-studio](https://github.com/adityaputrabramasta/vscode-lyric-studio) by Aditya Putra Bramasta (MIT). Keep `assets/LICENSE.upstream` in derivative projects.
- [Cascadia Code](https://github.com/microsoft/cascadia-code) — SIL OFL-based license in `assets/LICENSE-CascadiaCode.txt`.
- Space Grotesk — OFL 1.1, notice in `assets/OFL-SpaceGrotesk.txt`.
- DejaVu Sans Mono — `assets/LICENSE-DejaVu.txt`.
- NgodeAI icon and wordmark — original owner-supplied PNGs; not for reuse outside authorized branding.
- Wallpaper, cover art, and mock editor/player surfaces are generated by `scripts/`, not record art or source footage.

See [`references/attribution.md`](arch-lyric-motion/references/attribution.md) for the complete list.
