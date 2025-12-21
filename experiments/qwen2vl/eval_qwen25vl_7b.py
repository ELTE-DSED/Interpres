#!/usr/bin/env python3
"""
Evaluation script for Qwen2.5-VL-7B-CATMuS-Caroline on Medieval Latin OCR.

Model: medieval-data/qwen2.5-vl-7b-catmus-caroline
Dataset: wnkh/medieval-latin/final

Usage:
    python eval_qwen25vl_7b.py
    python eval_qwen25vl_7b.py --max_samples 50
"""

import os
import sys
import json
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional

import torch
import numpy as np
from PIL import Image
from datasets import load_dataset
from tqdm import tqdm
from transformers import Qwen2_5_VLForConditionalGeneration, AutoProcessor

try:
    from qwen_vl_utils import process_vision_info
except ImportError:
    print("Installing qwen-vl-utils...")
    os.system("pip install qwen-vl-utils")
    from qwen_vl_utils import process_vision_info

# Import shared metrics module
try:
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )


# =============================================================================
# Inference
# =============================================================================

class Qwen25VLEvaluator:
    def __init__(self, model_id: str, processor_id: str = None):
        """Initialize the evaluator with model."""
        self.model_id = model_id
        self.processor_id = processor_id or "Qwen/Qwen2.5-VL-7B-Instruct"
        
        print(f"Loading model: {model_id}")
        print(f"Loading processor: {self.processor_id}")
        
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            model_id,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto",
        )
        
        self.processor = AutoProcessor.from_pretrained(self.processor_id)
        
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Model loaded on: {self.device}")
        
        if torch.cuda.is_available():
            print(f"VRAM used: {torch.cuda.memory_allocated() / 1e9:.1f} GB")
    
    def run_inference(self, image: Image.Image, prompt: str = "Convert this image to text.") -> str:
        """Run inference on a single image."""
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        
        text = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        image_inputs, video_inputs = process_vision_info(messages)
        
        inputs = self.processor(
            text=[text],
            images=image_inputs,
            videos=video_inputs,
            padding=True,
            return_tensors="pt",
        )
        inputs = inputs.to(self.model.device)
        
        with torch.no_grad():
            generated_ids = self.model.generate(
                **inputs,
                max_new_tokens=512,
                do_sample=False,
            )
        
        # Clear cache
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        generated_ids_trimmed = [
            out_ids[len(in_ids):] 
            for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
        ]
        
        output_text = self.processor.batch_decode(
            generated_ids_trimmed,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False
        )
        
        return output_text[0] if output_text else ""


# =============================================================================
# Main
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Evaluate Qwen2.5-VL-7B-CATMuS-Caroline")
    parser.add_argument("--model", type=str, default="medieval-data/qwen2.5-vl-7b-catmus-caroline",
                        help="Model ID")
    parser.add_argument("--processor", type=str, default="Qwen/Qwen2.5-VL-7B-Instruct",
                        help="Processor ID (base model)")
    parser.add_argument("--dataset", type=str, default="wnkh/medieval-latin",
                        help="Dataset name")
    parser.add_argument("--subset", type=str, default="final",
                        help="Dataset subset")
    parser.add_argument("--split", type=str, default="test",
                        help="Dataset split")
    parser.add_argument("--max_samples", type=int, default=None,
                        help="Maximum samples to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results",
                        help="Output directory")
    parser.add_argument("--prompt", type=str, default="Convert this image to text.",
                        help="OCR prompt")
    
    args = parser.parse_args()
    
    # Setup
    os.makedirs(args.output_dir, exist_ok=True)
    
    print("=" * 60)
    print("Qwen2.5-VL-7B-CATMuS-Caroline Evaluation")
    print("=" * 60)
    print(f"Model:    {args.model}")
    print(f"Dataset:  {args.dataset}/{args.subset}")
    print(f"Split:    {args.split}")
    print(f"Output:   {args.output_dir}")
    print()
    
    # Load model
    evaluator = Qwen25VLEvaluator(args.model, args.processor)
    
    # Load dataset
    print(f"\nLoading dataset...")
    dataset = load_dataset(args.dataset, args.subset, split=args.split)
    print(f"Dataset loaded: {len(dataset)} samples")
    
    if args.max_samples:
        dataset = dataset.select(range(min(args.max_samples, len(dataset))))
        print(f"Limited to: {len(dataset)} samples")
    
    # Run evaluation
    print("\n" + "=" * 60)
    print("RUNNING EVALUATION")
    print("=" * 60)
    
    all_results = []
    all_predictions = []
    all_ground_truths = []
    
    for idx in tqdm(range(len(dataset)), desc="Evaluating"):
        sample = dataset[idx]
        image = sample['image']
        ground_truth = sample['text']
        
        try:
            prediction = evaluator.run_inference(image, args.prompt)
        except Exception as e:
            print(f"\nError at sample {idx}: {e}")
            prediction = ""
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        
        # Compute per-sample metrics using shared module
        metrics = compute_sample_metrics(prediction, ground_truth)
        
        all_results.append({
            'index': idx,
            'ground_truth': ground_truth,
            'prediction': prediction,
            'metrics': metrics,
        })
        all_predictions.append(prediction)
        all_ground_truths.append(ground_truth)
    
    # Compute aggregate metrics using shared module
    print("\nComputing aggregate metrics...")
    aggregate_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Print results using format_metrics_summary
    print("\n" + format_metrics_summary(aggregate_metrics))
    
    print(f"\nModel: {args.model}")
    print(f"Dataset: {args.dataset}/{args.subset}")
    print(f"Samples: {len(all_results)}")
    
    # Sample predictions
    print("\n" + "=" * 60)
    print("SAMPLE PREDICTIONS (First 5)")
    print("=" * 60)
    for result in all_results[:5]:
        print(f"\nSample {result['index']}:")
        print(f"  GT:   {result['ground_truth']}")
        print(f"  Pred: {result['prediction']}")
        print(f"  Raw CER:  {result['metrics']['raw']['cer']:.2%}")
        print(f"  Norm CER: {result['metrics']['normalized']['cer']:.2%}")
        print("-" * 60)
    
    # Save results
    metrics_summary = {
        'model': args.model,
        'dataset': f"{args.dataset}/{args.subset}",
        'split': args.split,
        'total_samples': len(all_results),
        'timestamp': datetime.now().isoformat(),
        'metrics': aggregate_metrics,
    }
    
    metrics_file = os.path.join(args.output_dir, 'metrics_summary.json')
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_summary, f, indent=2, ensure_ascii=False)
    
    detailed_file = os.path.join(args.output_dir, 'detailed_results.json')
    with open(detailed_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to:")
    print(f"  - {metrics_file}")
    print(f"  - {detailed_file}")
    
    print("\n" + "=" * 60)
    print("EVALUATION COMPLETE!")
    print("=" * 60)


if __name__ == "__main__":
    main()

