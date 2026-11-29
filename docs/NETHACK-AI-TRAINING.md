# NetHack AI Edition — Evidence-grounded training pipeline (Phase 1)

Status: experimental; `feature/offline-ondevice-ai`. **No fine-tuned model has been created or deployed.** The live tablet still uses its established Qwen3-0.6B Q4_K_M GGUF and existing wiki-index.sqlite. No game files or private application storage are modified by these scripts.

## Why this pipeline exists

Tablet tests exposed three different failure classes:
- A: armour/AC question was blocked for repetitive generated text.
- B: low-HP wand question was blocked for insufficient relevant evidence.
- C: food/depth questions produced fictitious 2% prayer odds and later "evil food shops" / "far look" claims.

The objective is to improve **grounded, abstaining answers**; a model that confidently invents rules is worse than an attributed reference excerpt. Fine-tuning is an experiment, not a substitute for retrieval and fact checking.

## Source and version

Reuse the **existing PC-built** SQLite FTS4 database at:
`C:\Projects\NetHack-AI-Edition\Amphitere\offline-wiki\wiki-index.sqlite`.

This is the output of `scripts/Build-OfflineWikiIndex.py` and contains `wiki_fts(title, body, url)`. No second wiki download is necessary if that file is already present. The underlying wiki dump mixes NetHack versions and variants, and raw wikitext extraction loses some templates and context. **Review all facts for the actual game's rules/version**, especially numeric values, conducts, prayer and command syntax.

NetHackWiki source and licensing: https://nethackwiki.com/wiki/NetHackWiki:Copyrights . Record source titles and URLs with every example. Review attribution and CC BY-SA obligations before redistributing a dataset or derivatives.

## Stage 1 — Create review candidates (standard-library Python only)

Run in PowerShell from `C:\Projects\NetHack-AI-Edition\Amphitere`, on the development branch after pulling:

```powershell
$Wiki = ".\offline-wiki\wiki-index.sqlite"
py -3 .\scripts\Build-NetHackReviewQueue.py --wiki $Wiki --output .\offline-wiki\review-queue.jsonl
```

The queue contains proposed questions, **raw wiki excerpts**, matching page URLs and empty answers. Every record has `reviewed: false`. These are **not** automatically correct model outputs and cannot be used to train.

Review candidates one by one. Use the correct source passage (edit `evidence` to an **exact substring** of the indexed article). Write an accurate `answer`, annotate `review_notes`, and set `reviewed: true` only when approved against the target game version. For evaluation cases, write `must_include` and `must_not_include` phrases to catch known errors. Preserve `split: train` or `split: eval`, and do not copy evaluation answers into training examples.

Keep **at least 10 reviewed training cases** to permit the initial training experiment and reserve independent held-out evaluation questions. More varied, carefully reviewed examples are preferable to many synthetic near-duplicates. In particular test invented mechanics and how to explicitly say *I do not know the equipment / inventory / resistance from your status values*.

## Evidence refinement before approval — NetHack 5.0.0

The Android port is **NetHack 5.0.0**: see `include/patchlevel.h` (VERSION_MAJOR 5, VERSION_MINOR 0, PATCHLEVEL 0), rather than blindly applying 3.6 or variant-specific advice.

The 13-case audit identified six answers with weak or fragmented evidence: nh-003, nh-005, nh-007, nh-010, nh-011 and nh-013. A follow-up script searches the existing local wiki article for a focused, contiguous passage containing related mechanics. It does **not** claim that matching text validates the answer, and does not mark any record approved.

```powershell
py -3 .\scripts\Refine-NetHackEvidence.py --wiki .\offline-wiki\wiki-index.sqlite --queue .\offline-wiki\review-queue.jsonl --report .\offline-wiki\evidence-refinement.csv
```

Verify the Monk's role-specific −20 melee to-hit modifier directly against the *checked-out engine*, not only the wiki:

```powershell
py -3 .\scripts\Check-NetHackEngineRules.py --root . --output .\offline-wiki\engine-rule-check.json
```

This reports the 5.0.0 version macros, Monk role penalty value, armour-dependent melee modifier, and spellcasting armour code path. It exits non-zero if key structures no longer match. This structural source check is not a substitute for gameplay validation.

Read the report. `NEEDS_REVIEW` means no suitably connected passage was found, not that the mechanic is false; a reviewer may need to inspect another article or the actual 5.0 engine source. `EXCERPT_UPDATED` means only that an actual passage was selected. All answers still require human review.

Particular attention: a Monk armour penalty needs the exact 5.0 implementation checked; Ring nutrition and slow digestion have exceptions; cockatrice *corpse* contact must not be conflated with attacks by a living monster; Elbereth has significant version-specific rules.

## Stage 2 — Validate and prepare

```powershell
py -3 .\scripts\Prepare-NetHackTraining.py --wiki $Wiki --reviewed .\offline-wiki\review-queue.jsonl --output .\offline-wiki\training
```

Validation blocks unapproved records, missing source titles, mismatching URLs, evidence not appearing **verbatim** in the indexed body, malformed records, duplicate IDs and train/eval question overlap. This cannot establish whether the written answer actually follows from the source; a human must do that.

Outputs:
- `training/train.jsonl`: assistant-message training targets with source evidence supplied to the model.
- `training/eval.jsonl`: held-out cases and expected answers. **Never train on this file.**
- `training/manifest.json`: counts and SHA-256 hashes for reproducibility.

Do not commit `offline-wiki/` generated files, XML dumps, model weights, local player status or source extracts without an explicit licensing/privacy review.

## Stage 3 — Establish a real baseline

Run the *existing* working tablet model against the held-out questions **without changing its GGUF**. Gather answers and save `baseline-predictions.jsonl`, one JSON object per evaluation ID, e.g.:

```json
{"id":"nh-004","answer":"...actual answer copied from existing Qwen3..."}
```

Then score the same cases before and after a training experiment:

```powershell
py -3 .\scripts\Evaluate-NetHackAnswers.py --eval .\offline-wiki\training\eval.jsonl --predictions .\offline-wiki\baseline-predictions.jsonl --output .\offline-wiki\training\baseline-report.json
```

The scorer reports answered counts, missing required phrases and forbidden phrases present. **A string-match pass is not proof of correctness.** Manually check every output for unsupported facts, numeric hallucinations, command confusion, source mismatch, and whether unknown state is acknowledged. Compare answer accuracy, refusal quality, latency and sustained memory on the Tab A8.

## Stage 4 — Optional LoRA experiment (not part of initial setup)

Only after source review and a baseline:
1. Create a separate Windows Python virtual environment with a **compatible CUDA PyTorch**, `transformers`, `accelerate` and `peft`. Check package compatibility for the local Qwen3 checkpoint and GPU.
2. Obtain **the official Transformers checkpoint for the same Qwen3-0.6B family**, separately from the tablet's quantized GGUF. **Do not use the GGUF as a training checkpoint.** Store it locally outside Git.
3. Run this *opt-in experiment*, with a small max-step setting first:

```powershell
py -3 .\scripts\Train-NetHackLora.py --base "C:\Models\Qwen3-0.6B" --train .\offline-wiki\training\train.jsonl --output "C:\Models\nethack-qwen3-lora" --max-steps 50
```

This produces a separate **LoRA adapter**, not a working Android GGUF. The script requires CUDA and at least ten reviewed training examples. On an RTX 3070 8 GB, experiment conservatively and watch VRAM; success and throughput are not guaranteed. **Do not merge, convert or replace the deployed model** until a held-out side-by-side evaluation beats the original model and tablet performance is verified.

## Release gates

- Wiki question coverage and evidence relevance across food, combat, items and roles.
- Source-backed mechanical accuracy and correct version handling, manually audited.
- Robust refusals for missing inventory, nearby enemies, resistances and unsupported percentages.
- Held-out test improvement over existing Qwen3, including the previously failed test A/B/C topics.
- Tablet CPU latency, RAM and battery heat no worse than an agreed limit.
- Preserve NetHack savegames, Samsung keyboard, ASCII viewport, controller input, current GGUF and offline wiki.
- License/attribution review before sharing a derivative model or wiki-derived training dataset.

Training cannot guarantee correctness; keep retrieval-time sources and a conservative answer gate even after fine-tuning.
