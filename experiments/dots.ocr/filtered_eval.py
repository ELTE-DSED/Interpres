"""
Recompute metrics from existing evaluation results, filtering out hallucinations.

Hallucination detection:
- Prediction length > ground truth length * max_length_ratio
- Prediction contains repeated characters (e.g., "000000...")

Usage:
    python recompute_metrics.py --input detailed_results.json --output evaluation_results_filtered
    python recompute_metrics.py --input detailed_results.json --max_ratio 3.0
"""

import argparse
import os
import sys
import json
import re
from datetime import datetime
from typing import Dict, Any, List

# Import eval_metrics - expects it to be in the parent directory
try:
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )
except ImportError:
    # Try adding parent directory to path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )


def is_hallucination(prediction: str, ground_truth: str, max_length_ratio: float = 3.0) -> bool:
    """
    Detect if a prediction is a hallucination.
    
    Criteria:
    1. Prediction is much longer than ground truth (length ratio > max_length_ratio)
    2. Prediction contains long sequences of repeated characters
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
        max_length_ratio: Maximum allowed ratio of prediction length to ground truth length
    
    Returns:
        True if prediction is a hallucination
    """
    if not prediction:
        return False
    
    gt_len = len(ground_truth) if ground_truth else 1
    pred_len = len(prediction)
    
    # Check length ratio
    if pred_len > gt_len * max_length_ratio:
        return True
    
    # Check for repeated character sequences (e.g., "000000...", "aaaaa...")
    # If more than 50% of the prediction is a single repeated character
    if pred_len > 20:
        char_counts = {}
        for c in prediction:
            char_counts[c] = char_counts.get(c, 0) + 1
        max_char_count = max(char_counts.values())
        if max_char_count > pred_len * 0.5:
            return True
    
    return False


def recompute_metrics(
    input_path: str,
    output_dir: str,
    max_length_ratio: float = 3.0,
    model_name: str = "dots.ocr",
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Recompute metrics from existing results, filtering hallucinations.
    
    Args:
        input_path: Path to detailed_results.json
        output_dir: Directory to save filtered results
        max_length_ratio: Maximum ratio for hallucination detection
        model_name: Model name for metrics summary
    
    Returns:
        Tuple of (metrics summary, filtered results)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Load original results
    print(f"Loading results from {input_path}...")
    with open(input_path, 'r', encoding='utf-8') as f:
        original_results = json.load(f)
    print(f"Loaded {len(original_results)} samples")
    
    # Process results, detecting hallucinations
    filtered_results = []
    all_predictions = []
    all_ground_truths = []
    hallucination_count = 0
    
    print(f"\nFiltering hallucinations (max_length_ratio={max_length_ratio})...")
    for result in original_results:
        gt_text = result['ground_truth']
        pred_text = result['prediction']
        
        # Check for hallucination
        is_halluc = is_hallucination(pred_text, gt_text, max_length_ratio)
        
        if is_halluc:
            hallucination_count += 1
            # Replace with empty string
            pred_text = ""
        
        # Recompute per-sample metrics
        sample_metrics = compute_sample_metrics(pred_text, gt_text)
        
        filtered_result = {
            'index': result['index'],
            'ground_truth': gt_text,
            'prediction': pred_text,
            'original_prediction': result['prediction'] if is_halluc else None,
            'metrics': sample_metrics,
            'hallucination': is_halluc,
            'error': result.get('error'),
        }
        filtered_results.append(filtered_result)
        all_predictions.append(pred_text)
        all_ground_truths.append(gt_text)
    
    print(f"Found {hallucination_count} hallucinations ({hallucination_count/len(original_results)*100:.1f}%)")
    
    # Compute aggregate metrics
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    total_samples = len(filtered_results)
    
    # Build metrics summary
    metrics_summary = {
        'model': model_name,
        'source_file': input_path,
        'total_samples': total_samples,
        'hallucinations': hallucination_count,
        'hallucination_rate': hallucination_count / total_samples if total_samples > 0 else 0,
        'max_length_ratio': max_length_ratio,
        'timestamp': datetime.now().isoformat(),
        'metrics': all_metrics,
    }
    
    # Save filtered results
    results_file = os.path.join(output_dir, 'detailed_results.json')
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(filtered_results, f, indent=2, ensure_ascii=False)
    
    # Save metrics summary
    metrics_file = os.path.join(output_dir, 'metrics_summary.json')
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_summary, f, indent=2, ensure_ascii=False)
    
    return metrics_summary, filtered_results


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Recompute metrics with hallucination filtering")
    parser.add_argument("--input", type=str, required=True,
                        help="Path to detailed_results.json")
    parser.add_argument("--output_dir", type=str, default="evaluation_results_filtered",
                        help="Output directory")
    parser.add_argument("--max_ratio", type=float, default=3.0,
                        help="Maximum prediction/ground_truth length ratio before marking as hallucination")
    parser.add_argument("--model_name", type=str, default="dots.ocr",
                        help="Model name for summary")
    
    args = parser.parse_args()
    
    # Run recomputation
    print("\n" + "=" * 60)
    print("RECOMPUTING METRICS WITH HALLUCINATION FILTERING")
    print("=" * 60)
    
    metrics, results = recompute_metrics(
        input_path=args.input,
        output_dir=args.output_dir,
        max_length_ratio=args.max_ratio,
        model_name=args.model_name,
    )
    
    # Print results
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model']}")
    print(f"Total Samples: {metrics['total_samples']}")
    print(f"Hallucinations: {metrics['hallucinations']} ({metrics['hallucination_rate']:.2%})")
    print(f"Max Length Ratio: {metrics['max_length_ratio']}")
    
    print(f"\nFiltered results saved to: {args.output_dir}/detailed_results.json")
    print(f"Metrics summary saved to: {args.output_dir}/metrics_summary.json")
    
    # Show some hallucination examples
    halluc_examples = [r for r in results if r['hallucination']][:3]
    if halluc_examples:
        print("\n" + "=" * 60)
        print("HALLUCINATION EXAMPLES (First 3)")
        print("=" * 60)
        for result in halluc_examples:
            orig_pred = result.get('original_prediction', '')
            print(f"\nSample {result['index']}:")
            print(f"  Ground Truth:  {result['ground_truth'][:80]}...")
            print(f"  Original Pred: {orig_pred[:80]}...")
            print(f"  Pred Length:   {len(orig_pred)} (GT: {len(result['ground_truth'])})")
            print("-" * 60)


if __name__ == "__main__":
    main()
