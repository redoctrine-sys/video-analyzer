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

- `SKILL.md` — the skill (≈800 lines): precision rules, evidence labels, the
  5-stage pipeline (ingest → tool-based scene detection and pacing map →
  verified transcript → audio metrics → layered report), the measured
  deep-visual layer (Tahap 1.5: `visual_dalam` v1/v2/v3 + the V4 reading
  protocol), the Layer K source-decision output (per-shot source specs
  consumed by footage-finder and video-creator), batch mode and creator
  profiles, and the 8-layer report format.
- `references/breakdown-pacing.md` — measurement spec for the frame→time map
  (`times.txt`) and counted pacing metrics (`pacing.txt`): cut counts, gap
  statistics, slow-open/static/very-fast/single-shot flags, and the bimodal
  pacing distribution (p10/p50/p90, coefficient of variation, shots <1 s /
  ≥10 s / ≥20 s).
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
- `references/visual-dalam.md` — metric definitions and `[T]` thresholds for
  the deep-visual layer: transition taxonomy and classification thresholds,
  per-shot palette/tone/texture metrics, the Sample & Tile depth map, and the
  V2 composition/lighting metrics with their label-mapping rules. The
  measuring engine is `scripts/ukur_visual.py`. The file also carries the
  Layer K section: the explicit source-decision rule table, the output
  spec format, and the candidate-check rules; its decision engine is
  `scripts/keputusan_sumber.py`.
- `references/protokol-visual-dalam.md` — the V4 reading protocol: a 9-point
  checklist per sampled frame (plus tiles), a diagram-character block,
  per-shot batching rules and a scene-synthesis rule — structured by-eye
  judgement anchored to the measured `v1`/`v2` numbers, with the right to
  confirm or correct `v2` labels in writing.
- `references/toleransi-sumber-bawaan.json` — the Layer K default
  tolerances for candidate checks (palette ΔE ceiling, saturation and
  brightness bands, composition equivalence, composition-score floor),
  ratified by the user as a working standard on 2026-12-02 and
  overridable per production.
- `references/lisensi-model.md` — the model/donor licence registry,
  verified from primary sources: Grounding DINO (Apache-2.0), Places365
  (code MIT, pretrained weights CC BY), Depth Anything V2 Small
  (Apache-2.0), and the method donors with their verified statuses.

## Version history

- **3.9.0** (2026-12-03) — on-screen text measurement, repeated-asset detection, and a comparison mode, from an Opus-led fix round against a combined three-lens critique. (1) New `scripts/ukur_teks_layar.py` (Tahap 1.4): sampled-frame OCR through a pluggable engine (RapidOCR, then pytesseract) with the `[TERBUKTI-OCR]` evidence label and derived leak/overlap/margin findings — stated honestly in the skill: the real OCR path has **not yet run** (no engine is installed; the engine choice is the pending decision D1), only the derivation logic is tested, on synthetic data, and the no-engine path exits with an honest refusal. (2) Layer V1 gains `aset_berulang`: cross-shot dhash repetition detection (an asset appearing in ≥3 non-adjacent shots is a finding; verified on a synthetic A-B-A-C-A video). (3) `pacing.txt` now carries the bimodal distribution — shots <1 s, ≥10 s, ≥20 s, p10/p50/p90, coefficient of variation, and a bimodality readout — tested against hand counts and end-to-end on synthetic video. (4) A reference-vs-work comparison mode with fixed table rows (missing data is printed as TIDAK ADA DATA, never skipped) and the `pita-acuan-<kanal>.json` reference-band convention [T] until ≥3 reference videos back a band; the band file is also the target source consumed by story-and-shots §3a and produksi-vo. (5) The V1 sweep's 98% transition recall is now labelled in-sample. Housekeeping: the calibration history moves out of SKILL.md into `references/visual-dalam.md`, and donor provenance is consolidated into a single table.
- **3.8.2** (2026-12-03) — hotfix and calibration round following the post-fix re-score. (1) The `--paksa` invalidation leak is closed: forcing a re-measure over another video's working folder now invalidates ALL derived artifacts (stale v2 sections no longer ride into the new `visual.json`, and a stale `objek-latar.json` is deleted), `ukur_objek_latar.py` stamps the sha256 of its source video, and `keputusan_sumber.py` refuses an object/background file whose stamp does not match the `visual.json` being read — the two-video mixing reproduction now passes 17/17. (2) The D3 candidate gate is recalibrated against the set of production assets whose tonality the user's eye accepted: the anchor target now uses the full recorded aggregate palette (top-5; top-3 covered only 77.5% of the reference's pixels) with its own palette cap (`jangkar_jarak_palet_maks` 20.0 ΔE76) and a spread term (`jangkar_faktor_sebar` 1.0 × inter-shot IQR); anchor verdicts on that set moved from 1 PASS / 12 FAIL / 6 N-A to 11 PASS / 2 FAIL / 6 N-A — the 2 remaining FAILs are pure content failures (a mandatory object absent) that must stay FAIL, and the absolute floors were left unchanged because a grid simulation proved raising them changes no verdict. The new numbers are labelled [T]: calibrated against the accepted set, not part of the D3 ratification. (3) V1/V2 calibration: transition recall on the production-segmented reference rose 73% → 98% (54/55, zero false positives) via a per-0.5 s change profile at 5 fps, now the `sapuan_gradual` default, with the moving-footage precision caveat recorded (candidate count on the moving reference rose 14 → 51; the additions' precision is unmeasured); the V2 composition label rule derived from region metrics was tested and **rejected by its own measurement** (1 correct flip against 20 wrong ones) — label error rates are stated unchanged and the region metrics ship as descriptive detail only; the softness metric is **removed** from `brief_create` (it measured detected edge contrast, not softness), while the raw edge gradient stays published as a contrast statistic. (4) Layer K route-class calibration from the blind test: ARCHIVE-STILL is no longer triggered by duration (the ≥20 s rule was structurally dead on short-shot video) but by content class plus presentation stillness from the V3 motion fields (`gerak`) — calibration-set recall 0/17 → 7/17; GENERATE gained photo-evidence guards (`noise_sigma`) so dark or desaturated photographs stop matching the render signature; the ANIMATE window widened (minimum duration 8.0 s → 3.5 s) to reach short animated diagrams; DINO noise objects on diagram-flagged shots (`building` / `animal` / `computer screen`) are suppressed from mandatory objects unless confident and consistent across sampled frames. Decided-shot routing accuracy on the calibration set rose 62.0% → 72.1%. Status warning, also stated in the skill: after this tuning the Juliane-Fern set is **no longer a blind set** — it is now a regression set, and the next blind claim requires new material with labels frozen by a human before the tool runs.
- **3.8.1** (2026-12-03) — deep-visual layer completed (V3 + full Layer K), plus the closing-review fix package. New `scripts/ukur_objek_latar.py` adds the V3 layer over sampled frames only: open-vocabulary object detection (Grounding DINO tiny, tiered — 1 frame per shot by default at ~25 s/frame on CPU), background/scene classification (Places365, marked not-applicable on diagram-flagged shots) and background depth (Depth Anything V2 Small); model and donor licences are verified from primary sources in the new `references/lisensi-model.md`. Layer K is now full: spec entries carry mandatory objects and background structure from the V3 output, and the candidate check verifies mandatory-object presence by name; shot scale stays `null`, honestly deferred to a queued tool. Layer K is stated throughout as a **route suggestion under a human gate, not a production gate**: on a blind test against a video that played no part in forming its rules, routing scored 51.8% overall (62.0% of decided shots) against a 37.6% majority baseline, with the `BELUM-PUTUS` escalation absorbing the shots the old fallback would have misrouted. Fix package from the closing external review: (1) the stale-frame bug in `ukur_visual.py` is fixed — extraction now overwrites, every run records the video's sha256 in `visual.json`, and a working folder belonging to a different video is refused (this bug was also present in the published 3.6.0); (2) the A6 fallback no longer guesses SEARCH — undecidable shots return `BELUM-PUTUS` and require V4 protocol notes or a human decision; (3) the candidate-check gate is repaired — candidate and reference must be measured at the same sampling depth, saturation/brightness tolerances gained absolute floors for desaturated material, composition is demoted from verdict to warning, and a new anchor-target mode judges candidates against the whole video's tonal anchor; (4) ratification stamps are split — the tolerance numbers are the ratified working standard, the routing rules remain running calibration; (5) claims corrected — routing accuracy is stated with its majority baseline and directed-sample results are bounded as samples. First production proof: a full re-creation of an in-house documentary driven by this layer's spec and a locked diagram style sheet — the worst archive outliers were healed and the maximum palette distance fell 37% against the original cut, with the eye verdict accepting the tonality.
- **3.6.0** (2026-12-02) — Layer K (minimal): source decisions. New `scripts/keputusan_sumber.py` derives a per-shot source specification from the `v1`+`v2` measurements (plus optional V4 protocol notes, whose composition labels and diagram verdicts override the raw measured ones): measured reference traits → one of five routes (SEARCH footage / ARCHIVE-STILL / CREATE procedural / GENERATE AI / ANIMATE code) via an explicit rule table (A0–A6, documented in the new Layer K section of `references/visual-dalam.md`), each entry carrying a one-line reason citing its triggering numbers, match tolerances for candidate footage, and a create brief on create routes; mandatory-object, background and shot-scale fields stay `null` until the V3 layer exists. A candidate-check mode judges a measured candidate against one spec entry with per-trait pass/fail and measured misses. First recorded runs: full decision coverage on both fixed test videos (76/76 and 5/5 detector shots), directed samples routed correctly 8/8 and 5/5 (no reconstruction or graphic routed to SEARCH), and production-mode pattern mapping 5/5 from real production-ledger descriptions. Default tolerances live in the new `references/toleransi-sumber-bawaan.json`, ratified by the user as a working standard (decision D3, 2026-12-02; numbers unchanged from the initial estimates, still revisable) — including the calibration rule that candidates are judged as they will be presented, normalised to the spec's presentation reference, not from raw files (candidate-check evidence: a raw archive still at brightness 202.7 against 66.6 in the final presentation, and an archive photo missing the saturation band by 0.18). One negative-control check remains unverified, and detector-shot granularity (production segments bundled into detector shots) is a recorded limit.
- **3.5.0** (2026-12-02) — deep-visual layer V4: the reading protocol. New `references/protokol-visual-dalam.md` — structured by-eye judgement over the measured output: a 9-point checklist per sampled frame, a diagram-character block, per-shot batching rules and a scene-synthesis rule (>40% dominant-colour shift), anchored to the `v1`/`v2` numbers (palette must be compared; `v2` technique labels are confirmed or corrected with written reasons; key-light direction is read from shadows). Runs fully without OCR — on-screen text is read by eye on frames/tiles, OCR input is an optional slot pending a user decision on the OCR engine. First recorded run: 11 test frames (7 Fern + 4 Tambora) filled completely, no checklist item blocked — 6 confirmations and 5 reasoned corrections of `v2` labels, 2 complete diagram-character blocks, and the scene-synthesis rule catching an intra-shot segment boundary the scene detector missed.
- **3.4.0** (2026-12-02) — deep-visual layer V2: measured composition and lighting, added to `scripts/ukur_visual.py` as `--lapis v2` (composition methods adapted from cvflix and lighting metrics from rea-video, both rewritten): Shi-Tomasi thirds proximity, flip symmetry, Canny+Hough leading lines and quadrant balance, combined into a 0–100 score plus a nearest-technique label from an 8-class pixel-derivable vocabulary (raw scores always stored beside the label); contrast ratio from luminance percentiles, shadow-edge softness and subject-region colour temperature; light direction emitted only as a `[T]` candidate. Full shot coverage on the three fixed test clips (pilot-A 6/6, Tambora 5/5, Fern 76/76) at +0.6–7% runtime over V1. Directed sanity checks: 5 of 9 known frames matched the eye; whole-frame wrong-label rates 27.8% (pilot-A) / 13.3% (Tambora) / 5.3% (Fern), all under the plan's 30% fail threshold, with the failure pattern (feature proxy catches subject contours and text lines, not structure) recorded as calibration debt. The YuNet face-region path is defensive and opt-in via `--model-yunet` only — it was not loaded in the recorded run; all numbers use the documented sharpest-region fallback.
- **3.3.0** (2026-12-02) — deep-visual layer V1: new `scripts/ukur_visual.py` writes a `visual_dalam.v1` section to `visual.json` — per-boundary transition classification from frame-diff + luminance profiles (`hard_cut` / fades to black or white / `dissolve` / wipe candidate, each with confidence and supporting numbers), J/L-cut candidates from audio RMS jumps, per-shot k-means palette (hex + share), signalstats saturation/brightness summarised per shot, and classic texture metrics (Laplacian-variance sharpness, noise σ, flat-block %, entropy), plus video-level aggregates. Sampling follows the Sample & Tile doctrine (`--kedalaman CEPAT|STANDAR|DALAM`, `--ubin 0|2|3`, `--frame-per-shot`); sampled frames and tiles are saved for later layers; metric definitions live in the new `references/visual-dalam.md`. First recorded runs: pilot-A 5/5 boundaries classified correctly against frame-by-frame eye checks; the Tambora final — where the old detector saw only 4 cuts — yields 40 transitions (36 dissolves + 4 hard cuts) at clean precision, with recall 73% against the production boundary list (dense dissolves merging together) recorded as `[T]` calibration debt.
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
