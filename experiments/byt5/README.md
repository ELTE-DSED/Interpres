# ByT5 Medieval Latin Text Correction

Generate synthetic training data for finetuning ByT5-small on medieval Latin OCR correction.

## Overview

This script aggregates OCR predictions from evaluation results to create (corrupted_text, correct_text) pairs. It uses outputs from "not-too-bad" OCR models with CER between 0.01-0.4 (configurable).

## Directory Structure

```
experiments/
├── byt5/
│   ├── generate_synthetic_data.py  # Main script
│   ├── config.json                 # (optional) Configuration
│   └── synthetic_data/             # Output directory
│       ├── train.json
│       ├── validation.json
│       ├── test.json
│       └── metadata.json
│
├── trocr_medieval/
│   └── evaluation_results/
│       └── CATMuS/
│           └── trocr_medieval_base/
│               └── detailed_results.json  # Required format
│
├── qwen2vl/                        # Add your model results here
│   └── evaluation_results/
│       └── latin-mix/
│           └── detailed_results.json
│
└── ... other models ...
```

## Required Input Format

Each `detailed_results.json` must be an array with this structure:

```json
[
  {
    "index": 0,
    "ground_truth": "correct medieval latin text",
    "prediction": "OCR predicted text",
    "metrics": {
      "normalized": {
        "cer": 0.15,
        "exact_match": false
      }
    },
    "hallucination": false,
    "error": null
  }
]
```

## Quick Start

### 1. Activate Virtual Environment

```bash
cd /Users/wnkh/Documents/BSc\ Thesis/Interpres
source .venv/bin/activate
cd experiments/byt5
```

### 2. Dry Run (Preview)

```bash
# Default sources (TrOCR Medieval)
python generate_synthetic_data.py --dry-run

# Custom CER threshold
python generate_synthetic_data.py --max-cer 0.4 --min-cer 0.01 --dry-run
```

### 3. Generate and Save Locally

```bash
python generate_synthetic_data.py --output-dir ./synthetic_data
```

### 4. Generate and Push to HuggingFace Hub

```bash
python generate_synthetic_data.py \
  --max-cer 0.4 \
  --push-to-hub wnkh/medieval-latin-ocr-correction
```

## Adding Custom Model Sources

### Method 1: Command Line

```bash
python generate_synthetic_data.py \
  --add-source "qwen2vl/evaluation_results/latin-mix" "qwen2vl" \
  --add-source "olmocr/evaluation_results/latin-mix" "olmocr" \
  --add-source "chandra/evaluation_results/latin-mix" "chandra" \
  --max-cer 0.4 \
  --push-to-hub wnkh/byt5-medieval-ocr-correction
```

### Method 2: Config File

Create `config.json`:

```json
{
  "max_cer": 0.4,
  "min_cer": 0.01,
  "sources": [
    {"path": "qwen2vl/evaluation_results/latin-mix", "name": "qwen2vl"},
    {"path": "olmocr/evaluation_results/latin-mix", "name": "olmocr"},
    {"path": "chandra/evaluation_results/latin-mix", "name": "chandra"}
  ],
  "push_to_hub": "wnkh/byt5-medieval-ocr-correction",
  "deduplicate": false
}
```

Then run:

```bash
python generate_synthetic_data.py --config-file config.json
```

## All CLI Options

| Option | Default | Description |
|--------|---------|-------------|
| `--max-cer` | 0.4 | Maximum CER threshold (exclude worse predictions) |
| `--min-cer` | 0.01 | Minimum CER threshold (exclude near-exact matches) |
| `--output-dir` | `./synthetic_data` | Output directory for JSON files |
| `--dry-run` | False | Preview statistics without saving |
| `--deduplicate` | False | Remove duplicate ground truths |
| `--push-to-hub` | None | HuggingFace Hub repo ID |
| `--config-file` | None | Path to JSON config file |
| `--add-source PATH NAME` | - | Add a source (repeatable) |
| `--seed` | 42 | Random seed for reproducibility |

## Output Format

Compatible with `playground/byt5_finetune_base.py`:

```python
DATASET_PATH = 'wnkh/medieval-latin-ocr-correction'  # or local path
# Expected columns: 'synthetic_wrong_text', 'text'
```

## Example Workflow

```bash
# 1. Run OCR evaluation on latin-mix dataset
python ../qwen2vl/eval.py  # Creates detailed_results.json

# 2. Check CER is in good range
cat ../qwen2vl/evaluation_results/latin-mix/metrics_summary.json | jq '.metrics.normalized.avg_cer'

# 3. Generate synthetic data (if CER is ~0.1-0.3)
python generate_synthetic_data.py \
  --add-source "qwen2vl/evaluation_results/latin-mix" "qwen2vl" \
  --max-cer 0.4 \
  --dry-run

# 4. If looks good, push to Hub
python generate_synthetic_data.py \
  --add-source "qwen2vl/evaluation_results/latin-mix" "qwen2vl" \
  --max-cer 0.4 \
  --push-to-hub wnkh/byt5-medieval-ocr-correction
```

## Model Selection Criteria

Use models with:
- **CER between 0.1-0.4** (meaningful errors, not too corrupted)
- **Low hallucination rate** (<5%)
- **No/minimal empty predictions**

Current recommended sources:
- ✅ TrOCR Medieval variants (CER ~0.17)
- ✅ TrOCR tridis_v2 (CER ~0.33)
- ⚠️ Qwen2-VL, olmOCR, Chandra (pending evaluation)
- ❌ DeepSeek-OCR (18% hallucination rate)
