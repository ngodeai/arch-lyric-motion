# Configuration and exact cue contract

JSON, paths relative to config or authorized absolute paths. Use actual user
track metadata. Words/timestamps below are neutral schema examples only, NOT
inferred lyrics or actual measured audio.

    {
      "title": "Signal Garden",
      "subtitle": "Local audio",
      "palette": "electric-blue",
      "audio": "my-authorized-clip.wav",
      "language": "id",
      "lyrics": ["Neon rises", "Quiet screens glow"],
      "words": [
        {"text":"Neon","start":0.4,"end":0.9,
         "syllables":[{"text":"Ne","start":0.4,"end":0.65},{"text":"on","start":0.65,"end":0.9}],
         "glyphOnsets":[0.4,0.50,0.65,0.80]},
        {"text":"rises","start":0.95,"end":1.5},
        {"text":"Quiet","start":1.8,"end":2.4},
        {"text":"screens","start":2.45,"end":3.0},
        {"text":"glow","start":3.1,"end":3.8}
      ],
      "cuts": [1.6, 2.7, 3.5],
      "bpm": 120,
      "maxRowGraphemes": 23
    }

- title, audio, lyrics, words required; subtitle, language, cuts, bpm,
  maxRowGraphemes, alignmentMode and palette optional. Omit unknown BPM; title is displayed
  in header/art and a safe slug and TypeScript identifier derived. Four
  workspaces require ≥3s source.
- lyrics is array of nonempty explicit lines (or newline-delimited text).
  Whitespace normalized; long rows wrap at word boundaries; exact token
  sequence, case and punctuation retained.
- words[].text matches supplied lyric token exactly in order. start/end finite
  seconds relative to original clip; positive ordered nonoverlapping intervals.
  Word sequence must match audible excerpt. Omit actually unsung text only
  after checking excerpt with user.
- Optional syllables: text pieces concatenate exactly to word; ordered
  intervals inside it. glyphOnsets: one raw acoustic start per Unicode
  grapheme (regex \\X), monotonic anchors bounded by word. Compiler smooths
  clusters *inside actual syllable*, not popping full word. If only measured
  word intervals, within-word timing approximate and requires review.
- alignmentReport.status=manual_confirmed only from genuinely reviewed output.
  review_required and low-confidence configs refused; auto_candidate requires
  listening preview. Full render requires --reviewed-sync unless manual-confirmed
  or synthetic silent fixture.
- cuts: exactly 3 interior seconds, increasing and ≥0.65 seconds apart
  (adaptive minimum for short clips). Default auto-selects row onsets near
  36.5%, 59.5%, 90.5% of runtime with bounded transition overlap.
- maxRowGraphemes (12–36, default 23) controls wrapping. Display font size
  fits measured width of lyric plus code wrapper. Exact Unicode graphemes
  supported; inspect complex-script shaping/fonts (Latin/Indonesian proven).

## Project output

- project.json: metadata, copied source-relative audio path, decoded duration,
  SHA256; source-cues.json: exact original text + timings.
- assets/arch-timeline.json: normalized lyric rows, graphemes, reveal[], fade[],
  syllables[[text,start,end]], syllableIndex[], actual spectrum and workspace
  schedules; seconds.
- assets/audio_features.json: actual 120Hz bass/kick envelope; 38 frequency
  bands in timeline, never new music.
- camera-base.json, camera.json, caret-120hz.json: base orbit, translated
  eye/target, measured texture-space caret. QA_camera.json has invariant and
  projected visibility checks.
- assets/desktop[0..3].png: generated static illustrations, not source footage.
- uiEvents: generated schedules start, end, click, moveAt, accept, or selected
  row. Selection skipped if no completed row fits before transition.
- Scripts copied into project so it can render independently.

All projects include a watermark metadata record with the two original
NgodeAI transparent asset hashes, lockup layout and proportional margin.
It is applied by default in fixed output-screen space, independent of camera.

Diagnostic candidates: explicit prepare.py --diagnostic-preview permits
review_required only when the report has matching audio_sha256 and duration,
and normal structural validation passes. Creates diagnostic_only metadata;
render.py accepts preview only and the output retains a visible SYNC REVIEW
label. A newly prepared reviewed config is required for a final.

If excerpt discovery emits diagnosticPreviewAllowed:false, even explicit
diagnostic-preview must stop; the observed words are not sufficiently
supported. Obtain more independent acoustic evidence or user-confirmed
exact excerpt/timestamps. Do not weaken the report status for rendering.

Palette preset: electric-blue is the V2.2 default for a new audio project. Optional original-pink restores the earlier ambient theme. No arbitrary hue shift: the preset only controls wallpaper/monitor chrome, cover art, player background/progress/status accents and code canvas surfaces. It is recorded in project.json, source-cues.json and timeline metadata. A palette edit changes content-cache signature; exact lyrics, timecodes, caret coordinates, camera orbit and NgodeAI assets must remain unchanged. Invalid palette names are rejected.
