# Motion, visual choreography and review

## Visual grammar

- Portrait 480×854 @60fps matches approved delivery. Virtual monitor is
  836×1310; native ray-cylinder screen math, 120Hz orbit and two temporal
  pose samples per 60fps frame. This is recreated cinematic UI, not source
  recording. Native CPU projection approximates the reference WebGL look.
- V2.2 Electric Blue default: deep navy/black wallpaper, bright cobalt/electric-blue rim and cyan UI accents. Legacy violet/rose is optional via palette original-pink. Waybar, Arch/Hyprland labels, Kitty + fastfetch +
  Cava/btop widgets; player title/art from new title; Neovim syntax,
  indentation, gutter, LSP, diagnostics, minimap, mode/statusbar; split
  editor/Rust-style player. Simulated readings and code are artistic, not
  real measurements, actual software launches or actual diagnostics.
- Semantic lyric palette remains cyan, pink, mint, amber, ice blue, violet; 0.315s local luminous glyph
  decay + caret flare. Keep lyric legible; restrained bloom/no full-screen
  strobing. Use decoded source for spectrum; silence isn't a fabricated beat.
- Vary arc lengths and velocities, smooth yaw/roll/pitch with directional
  changes typically ~1.3s. Mix macro zolly, oblique low/high and wide
  transition. No angle reset per word.
- V7 tracking: export actual canvas-font layout at 120Hz. Transform caret
  texture to world using curved surface, aim slightly behind new glyph,
  translate both eye and target, two Gaussian smoothing passes. Angle,
  distance, roll, FOV and focal depth invariant. Blend tracking weight
  in workspace transitions/launchers to avoid chasing sliding offscreen panes.
  Long rows dynamically scroll.
- Focus Kitty click/ring+shortcut; terminal completion; launch Firefox
  → player; launch Neovim; hover LSP tooltip, click/Tab acceptance and
  selection sweep on completed code, VISUAL→INSERT; launch player → split
  with final selection/save. Derive time from scene and completed row.

## Lessons from approved iterative workflow

1. V1 generic recreation failed: stiff motion and beat/word timing divorced
   from actual singing. Never guess timing from text length or beat.
2. V2 oral alignment and curved OLED motion improved but words popped and
   camera snapped at word boundaries; use syllable/glyph anchors and continuous
   global camera independent of words.
3. V3 gradual phonetic typing and C2 camera smoothing solved stutter; too
   few left/right angles felt slow. Add camera variety without linking
   every movement to word onset.
4. V4 user approved energetic alternating angles; only localized cue correction
   for disputed words. Fix actual timing defect without changing approved rows.
5. V5 varied arc lengths, pitch/roll/zolly and per-character neon instead
   of repetitive sway. Keep luminous details local and visible.
6. V6 real-looking cursor clicks, launcher, selection, completion/tooltips
   and sharper code skin. Each gesture has a visible cause and response.
7. V7 approved measured caret-following focus. V6 static aim let a long
   active word leave frame; same exact orbit vector translated with actual
   caret corrected focus. Prior QA retained all 106 cues and increased safe
   frame coverage 48.1%→99.1% outside transition windows. Not a universal
   promise; measure every new track. Preserve approved design.

## Visual acceptance

Inspect actual decoded frames AND moving preview.
- First acoustic onset, normal/long vowels and gaps, final sung word and
  held tail. No extra invented lyric.
- Per-character reveal progression, color/lighting fade. Never slide words
  to a beat grid or show entire word at first syllable.
- Left/right changes and varied angles; no inter-word stall/reset.
- Actual caret near 40–65% screen width and 45–62% height during typing;
  allow brief composition exceptions in slides/launchers and row returns.
  Diagnostic wide safe window 32–72%, 39–68%; inspect if actual visibility
  <95% or safe coverage <90%.
- Correct line return/scroll, long code line, readable type and plausible
  surrounding code. No active lyric cropped out.
- Click/ripple lands on target; popups don't block lyric; selection
  highlights completed row; workspace transitions coherent.
- Check user-approved features unchanged by hashing cue and audio, comparing
  eye-target vector/roll/FOV, actual frames and timings.
- For exact revision of prior project, use separately delivered editable
  project as authorized regression fixture; don't overwrite it.

## Preserving an explicitly approved interval

For a targeted revision, freeze the approved project's source word objects, glyphRows/reveal/fade arrays, audio hash, camera pose vectors, cut times, UI-event schedule and approved palette unless that specific feature is being revised. When appending additional lyrics, retain previous rows and wrapping; don't re-align, reflow or retime approved words. Verify exact old/new cue prefix and fixed global cuts. If new future glyphs cause smoothed camera attraction before an approved boundary, retain the original camera eye/target/roll/FOV/focus samples through the approved frame index and blend **translation** to the new measured-caret trajectory after the boundary with continuous easing; orbit vector stays invariant. Preserve the original prefix shell layout and events for the approved range, and avoid premature scroll into a new row. For a palette revision only, regenerate ambient surfaces and UI accents but keep identical camera arrays, cue arrays, source-audio hash, lyric/syntax palettes and original mark. Verify actual frame comparison at the same global timestamp.

Do not force reuse of encoded frames if it creates a discontinuity. If using a verified approved clip in a review assembly, compare camera trajectory and cue/UI invariants before concat; verify decoded approved-frame hashes, and inspect adjacent decoded frames at both joins for natural motion. After final approval create a genuinely reviewed new config and render clean frames; don't merely rename diagnostic footage, and remove both visible diagnostic label and any review-only player subtitle. Record what the user actually confirmed, not invented acoustic precision.
