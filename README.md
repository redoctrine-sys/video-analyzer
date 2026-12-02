# video-analyzer

A standalone skill for dissecting a finished video (URL or local file) into a
layered, precision analysis report: storyline/structure, script, dialogue,
voice/audio, art/visual, hook & CTA patterns, a per-scene visual breakdown,
per-scene recreation prompts, and a replication playbook. Hard precision
rules throughout — timestamps and pacing come only from tool output,
transcripts are verified, and every claim carries an evidence label
(`[TERBUKTI-*]` / `[INFERENSI]` / `[TIDAK TERBACA]`).

The skill is written in Bahasa Indonesia. It is the video counterpart of
`script-analyzer` (which dissects the script as text) and `audio-analyzer`
(which dissects the sound in depth). It is an analysis skill, not a QC tool
for one's own productions.

## Contents

- `SKILL.md` — the skill (≈460 lines): precision rules, evidence labels, the
  5-stage pipeline (ingest → tool-based scene detection and pacing map →
  verified transcript → audio metrics → layered report), batch mode and
  creator profiles, and the 8-layer report format.
- `references/breakdown-pacing.md` — measurement spec for the frame→time map
  (`times.txt`) and counted pacing metrics (`pacing.txt`): cut counts, gap
  statistics, slow-open/static/very-fast/single-shot flags.
- `references/pola-hook-cta.md` — hook taxonomy (7 categories), three-layer
  hook alignment, madlib templates, pattern-interrupt inventory, and CTA
  mechanics with a strength scale.
- `references/video-panjang.md` — long-video layer: low-resolution analysis
  copies, perceptual-hash frame dedup, grid tiling, two-level dry runs, and
  the creator-profile distillation spec.
- `references/cross-check-gemini.md` — the optional Gemini native-video
  motion cross-check protocol: structured motion-only questions, model
  timestamps treated as indicative only, disagreements recorded as gaps.
- `references/kandidat-sintesis.md` — the synthesis candidate registry: donor
  skills and precision tools, license checks, and absorb/adapt/queue
  verdicts.

## Version history

- **3.2.0** (2026-12-02) — open-source tool absorption: `ukur_video.py` gains an optional `--detector scenedetect` mode (PySceneDetect, BSD-3-Clause — ContentDetector, same output format; the ffmpeg mode is unchanged and remains the default); new `scripts/transkrip_video.py` (faster-whisper, MIT) makes the Tahap 2 transcript a shipped machine — `[MM:SS] teks` segment lines plus a `#` summary block (word count, rough WPM), the format script-analyzer consumes; yt-dlp (Unlicense) is documented as the URL intake tool behind an explicit user-permission gate, never a default. Script references renamed to the canonical `script-forge`.
- **3.1.1** (2026-12-02) — prerequisite fix: `scripts/ukur_video.py` now checks ffmpeg/ffprobe and the Python packages `Pillow` + `imagehash` at startup and fails early with a clear message (previously the missing-package failure surfaced midway, after scene detection had already run); the requirement is stated as a hard prerequisite in the SKILL.
- **3.1.0** (2026-12-02) — the skill ships its measurement engine: `scripts/ukur_video.py` (scene detection, the fixed `pacing.txt` format, dhash frame dedup, labelled contact grids), harvested from the proven Fern production measurement pipeline. First recorded run: the Fern reference video "How a Pilot Hijacked a Plane" (716 s) → 75 cuts, 75 frames after dedup, 5 grids; two consecutive runs produce identical text outputs.
- **3.0.1** (2026-12-02) — release hygiene: the "Hubungan dengan skill
  lain" section now names the sibling analyzers (script-analyzer,
  audio-analyzer); a mandatory user-permission step precedes any Gemini
  upload (Tahap 3.5 and the cross-check protocol); the Tahap 1 shot-count
  examples are marked as internal-corpus illustrations; a local machine
  path was removed from `kandidat-sintesis.md`. No rule changes.
- **3.0.0** (2026-12-02) — long-video layer and Gemini motion cross-check
  adapted (methods rewritten, no code copied) from two gray-license donors
  with the user's permission; donors now 6 sources.
- **2.0.0** (2026-12-02) — breakdown & pacing layer and hook/pattern/CTA
  layer absorbed from two MIT-licensed donors; format & angle summary and
  replication playbook added to the report.
- **1.0.0** (2026-12-02) — initial release: synthesis of a per-scene visual
  deconstructor and a layered per-video analysis format, with evidence
  labels and tool-only timestamps.

## License

Proprietary — all rights reserved. See `LICENSE`.
