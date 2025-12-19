"""
Evaluation script for Rescribe OCR predictions.

Reads predictions from text files and compares against ground truth.
Uses the shared eval_metrics module for metric computation.
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime

from datasets import load_dataset

# Add parent directory to path to import eval_metrics
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "scripts"))
from eval_metrics import (
    compute_all_metrics,
    compute_sample_metrics,
    format_metrics_summary,
)

# Load dataset
d = load_dataset("wnkh/medieval-latin", "final", split="test")

# Path to predicted texts
TEXT_DIR = Path("/Users/wnkh/Documents/BSc Thesis/playground/data/test/text")
OUTPUT_DIR = Path("/Users/wnkh/Documents/BSc Thesis/Interpres/tests/evaluation_results/rescribe")


def read_text_file(filepath: Path) -> str:
    """Read text from a file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def main():
    # Collect predictions and ground truths
    predictions = []
    ground_truths = []
    all_results = []
    skipped = 0

    print(f"Loading {len(d)} samples...")
    print("-" * 60)

    for i, row in enumerate(d):
        gt_text = row['text']
        
        # Construct the file path based on the naming convention: {i:06d}_{i:04d}.txt
        filename = f"{i:06d}_{i:04d}.txt"
        filepath = TEXT_DIR / filename
        
        # Read predicted text from file
        pred_text = read_text_file(filepath)
        
        if not filepath.exists():
            skipped += 1
            continue
        
        # Compute per-sample metrics
        sample_metrics = compute_sample_metrics(pred_text, gt_text)
        
        result = {
            'index': i,
            'ground_truth': gt_text,
            'prediction': pred_text,
            'metrics': sample_metrics,
        }
        all_results.append(result)
        predictions.append(pred_text)
        ground_truths.append(gt_text)
        
        # Print progress every 500 samples
        if (i + 1) % 500 == 0:
            print(f"Processed {i + 1}/{len(d)} samples...")

    total_samples = len(predictions)
    
    # Compute aggregate metrics (raw, normalized, cleaned)
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(predictions, ground_truths)
    
    # Print results using formatted summary
    print("\n" + format_metrics_summary(all_metrics))
    
    print(f"\nTotal samples evaluated: {total_samples}")
    print(f"Skipped (missing files): {skipped}")
    
    # Save results
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Save metrics summary
    metrics_summary = {
        'model': 'Rescribe',
        'dataset': 'wnkh/medieval-latin/final',
        'split': 'test',
        'total_samples': total_samples,
        'skipped': skipped,
        'timestamp': datetime.now().isoformat(),
        'metrics': all_metrics,
    }
    
    metrics_file = OUTPUT_DIR / 'metrics_summary.json'
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_summary, f, indent=2, ensure_ascii=False)
    
    # Save detailed results
    results_file = OUTPUT_DIR / 'detailed_results.json'
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()