# Chandra OCR Evaluation

Evaluation scripts for [Chandra OCR](https://huggingface.co/datalab-to/chandra) - a Qwen3-VL based OCR model from Datalab.

## Installation

```bash
pip install chandra-ocr
```

## Usage

### Option 1: Using vLLM Server (Recommended)

1. Start the vLLM server in a separate terminal:
```bash
chandra_vllm
```

2. Run evaluation:
```bash
python eval.py
```

### Option 2: Using HuggingFace (Local)

```bash
python eval.py --method hf
```

## Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--method` | `vllm` | Inference method: `vllm` or `hf` |
| `--batch_size` | `1` | Batch size for inference |
| `--prompt_type` | `ocr` | `ocr` for plain text, `ocr_layout` for markdown |
| `--output_dir` | `evaluation_results_chandra` | Output directory |
| `--max_samples` | `None` | Limit number of samples (for testing) |
| `--dataset_name` | `wnkh/medieval-latin` | HuggingFace dataset |
| `--dataset_config` | `final` | Dataset configuration |
| `--dataset_split` | `test` | Dataset split |

## Examples

```bash
# Quick test with 10 samples
python eval.py --max_samples 10

# Full evaluation with layout output
python eval.py --prompt_type ocr_layout

# Use local HuggingFace model with batching
python eval.py --method hf --batch_size 4
```

## Output

The script generates:
- `detailed_results.json` - Per-sample predictions and metrics
- `metrics_summary.json` - Aggregate metrics (CER, WER, etc.)
