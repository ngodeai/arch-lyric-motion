# Local audio/lyric alignment component

Run the commands below from the skill folder scripts/alignment, or use absolute script paths. For actual integration, pass the original config plus --alignment /path/to/aligned/timed_lines.json to scripts/prepare.py; the compiler checks status, exact words, duration and source audio hash. The new reusable acoustic CLI was validated with synthetic controls and manual review flow; actual checkpoint inference must be tested with your local model and audio before relying on it.

Reusable **Arch Lyric Motion** preprocessing. The only song source is the audio file supplied by the user. Lyric rows must be exact text the user supplied or approved from transcription of their own upload. No search, stream rip, lyrics scraping, external song download, music recreation, or remote inference is performed here. This folder includes **no audio, model checkpoints, user lyrics, or generated fixtures**.

## Setup

Python 3.10+ and `ffmpeg` on PATH. In a local virtual environment:

```sh
python -m pip install -r requirements.txt
# Recommended independent ASR verification:
python -m pip install 'faster-whisper>=1.1'
```

Bring your own *local* acoustic model (not a model repo name). This CLI targets 16 kHz character-level CTC ONNX with one waveform input `[1,samples]`, optional attention mask, and output `[1,frames,vocab]`. Defaults are wav2vec2 stride 320 samples (20 ms), 200-sample center and mean/variance normalization. Change parameters for other compatible exports. Vocab JSON maps token string to numeric ID; e.g. `{"[PAD]":0,"a":1,...,"|":27}`. Supply `--blank-id` if blank is not recognized; `--word-separator none` for models without a boundary token. Use a matching model/tokenizer pair and check licensing. An Indonesian-compatible export previously used in the one-off alignment workflow is the local quantized model and matching vocab from [nauvalwastaken/wav2vec2-large-xlsr-indonesian-onnx](https://huggingface.co/nauvalwastaken/wav2vec2-large-xlsr-indonesian-onnx). That prior run used a separate prototype; this reusable CLI has not been tested end-to-end with those checkpoint weights.

Optional:
- `--stem vocals.wav` from a local separator, exactly matching original audio start/duration, OR `--mdx-model /local/Kim_Vocal_2.onnx` for compatible stereo 4x3072x256 MDX vocal separation. The latter assumes 44100 Hz, n_fft=7680, hop=1024, 256-frame context and is model-specific; if shape differs, pre-separate externally. Separation is for analysis only, never used to replace the rendered song.
- `--asr-model /local/faster-whisper-model-dir` runs both unprompted and lyric-guided ASR fully locally using `local_files_only=True`. The user text is an initial prompt, not verification. Singing, stutters, pitch-shifted audio, and instrumental passages may result in missing or confused recognition even with strong measured CTC path scores.

## Usage

`project.json` example with **neutral placeholder text**, not song lyrics:

```json
{
  "title": "Example",
  "audio": "recorded_example.wav",
  "language": "id",
  "lyrics": ["Halo dunia", "Selamat pagi."]
}
```

```sh
python align.py --config project.json --model /local/model.onnx --vocab /local/vocab.json \
  --stem /local/vocals.wav --asr-model /local/faster-whisper-model-dir --out aligned/
```

Omit `--stem` if unavailable; omit the ASR flag only when unavailable and **expect review_required**. The algorithm compares the mixture, optional vocal stem and pitch-adjusted variant using monotonic character CTC paths, retaining token evidence and cross-pass spread. It does not fit words to equal-duration beats. It maps silent punctuation to adjacent glyph anchors while preserving text, groups Indonesian graphemes into approximate orthographic syllables (language-specific heuristic, not phonetic ground truth), and uses separated vocal energy only to estimate final visual sustain. Other languages use one conservative syllable group per word unless manual syllables are provided. Complex Unicode requires `regex`; renderer should segment graphemes rather than JS UTF-16 code units.

### Output schema

- `timed_lines.json`: same project object with exact `lyrics` and `words`, and compact `alignmentReport`. `words` contain:
  `{"text":"Halo","start":0.91,"end":1.32,"syllables":[{"text":"Ha","start":0.91,"end":1.13},{"text":"lo","start":1.13,"end":1.32}],"glyphOnsets":[0.91,0.98,1.13,1.18],"confidence":0.72}`. Numbers here are **schema examples only**.
- `alignment_report.json`: all alignment metrics, per-glyph/token raw path timings and probabilities, cross-pass time spread, optional ASR results and warnings.
- `word_timings.json`: legacy `[[text,start,end],...]`
- `grapheme_ctc.json`: legacy `[[text,[one onset per grapheme]],...]`
- `syllable_ctc.json`: legacy `[[text,[[syllable,start,end],...]],...]`

Times are seconds relative to the full input audio. Trim/cut source audio first, or maintain its timebase carefully: the exact lyric excerpt must belong to that audio. Paths correspond to original clip even for pitch-normalized analysis. Configuration is validated for exact words, ordered nonoverlapping intervals, grapheme counts and syllable reconstruction. A failed validation must be handled by manual review, not auto-filling timing. Use the original audio when muxing final visuals.

### Quality gate (mandatory)

The heuristic confidence is **not calibrated probability**, and automatic matching is never equivalent to a person listening. The CLI returns:
- **0 / auto_candidate**: no heuristic gate failure; run a listening preview anyway, especially opening, long vowel, transition and end. Only publish once it matches the supplied pronunciation.
- **2 / review_required**: the estimated words are available as review candidates; do not feed them directly into final render. Analyze reports, obtain accurate timecodes or ask user to provide exact sung excerpt/timing, correct only the mismatched sections. If there is no reliable audible vocal, do not invent timing.
- **1 / error**: incompatible model/vocab, absent file, impossible/invalid path, etc.; do not render an invalid candidate.

If the exact excerpt ends before a supplied line, do not force remaining words into the last seconds. If a clip contains two choruses, repeat only the words actually supplied and audible. Gaps or held vowels stay visible/caret-hold; do not type imaginary characters. Keep CTC onsets as primary anchors, use short alpha interpolation (2–6 frames at 60 fps), never pop full words or space letters across the entire song. For model diagnostics the report includes unprompted CTC char decode, unprompted transcript agreement, and guided transcript separately. A match from the guided pass alone is insufficient. When model evidence and manually observed sound disagree, use actual user-provided timecodes or listener-verified corrections.

### Review/manual fallback

Prepare corrected JSON with the same exact `lyrics` and `words` schema. Supply actual syllable/glyph anchors from the user's reviewed timecodes. We do not create word timing by a prompt or uniformly spreading lyric text. Run:

```sh
python align.py --config project.json --manual-cues reviewed.json --confirmed-manual --out aligned/
```

The explicit confirmation flag is an assertion from a listening review, not a way to mark a weak auto candidate approved. All cues must be present and validated; if the user gives only some anchors, keep other uncertain areas under review until confirmed. Inspect `alignmentReport.status` in wrappers. `--emissions` accepts local `.npz` matrices (`logits`, `seconds`) but always requires review because they are not independently verified against the input audio.

## Tests

```sh
python test_alignment.py
```

Covers repeated labels and blanks, impossibly short transcript, unsupported semantic graphemes, exact case/punctuation mapping, deterministic Indonesian syllables, monotonic/manual validation, synthetic CTC fixture and confidence gate. The synthetic neutral fixture is temporary and tests control flow, not model speech recognition or a song. No network is required.

### No exact lyrics text yet?

If the user only supplied an audio file, create a **local unprompted transcription draft** rather than retrieving song lyrics from a website:

```sh
python draft_transcript.py --audio user_uploaded.wav --asr-model /local/faster-whisper-model-dir \
  --language id --out transcript_review.json
```

Optional `--stem` is a local vocal-only analysis file with the same timebase. The draft CLI **always exits 2 / review_required** and puts text in `draft_lyrics`, not `lyrics`. Review the sung words and clip boundaries; put only exact, reviewed words into the project config, then run the CTC aligner. A blank or low-confidence draft is not a reason to fetch missing music/lyrics, invent syllables, or claim sync. This wrapper is syntax-checked, not tested against ASR checkpoint weights in this package.

## Edited or clipped songs: review-only adaptive discovery

When a complete supplied song does not match an excerpt, do not force the full
text into its duration. Use independent local ASR across waveform/rate views,
then match exact source phrases in temporal order, including independently
observed repetitions. Backing/ad-lib parentheticals may be omitted **only as a
flagged hypothesis**; unsupported text is not generated. A diagnostic candidate
is not a final lyric transcript.

```sh
python align_excerpt.py --config full-user-text.json --stem same-timebase.wav \
  --asr-model /local/faster-whisper --factors 1,.85 \
  --model /local/ctc.onnx --vocab /local/vocab.json --out review
```

CTC is optional for the diagnostic pass; where CTC evidence is weak, observed
ASR word spans are only approximations (grouped tokenization and glyph reveals
are explicitly review-only). The adaptive path always exits 2 and records
`review_required`; `excerpt-config.json` and `timed_lines.json` can be used
only through the explicit diagnostic review workflow. No `--confirmed-manual`
until the complete actual excerpt and its sound timing have been reviewed.
Never publish uncovered tail or omitted lyrics as a completed lyric video.

V2.1 diagnostic-only extension: one phrase between uniquely identified neighboring
source rows may be proposed when it has its own nonoverlapping ASR word sequence,
at least one distinctive exact lexical match (five or more letters), and further
partial lexical evidence. The report marks the row context-dependent. Unpaired
tails and gaps without that evidence are NOT filled. Individual exact ASR word
matches are prioritized over grouped approximations; neither is a phonetic
certificate. Review all group allocations, ad-libs, and missing tail against
the original uploaded audio before confirming a final.
