"""
Evaluation script for TrOCR model (magistermilitum/tridis_v2_HTR_historical_manuscripts)
adapted for medieval Latin manuscript evaluation.

This script evaluates the TrOCR model on the wnkh/medieval-latin dataset,
computing metrics on both raw and normalized text.

Usage:
    python eval_trocr.py --output_dir evaluation_results_trocr
    python eval_trocr.py --max_samples 100 --batch_size 8
"""

import argparse
import os
import sys
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

import torch
import torch.nn as nn
from PIL import Image
from datasets import load_dataset
from tqdm import tqdm

from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from safetensors.torch import load_file
from huggingface_hub import hf_hub_download

# Import eval_metrics - expects it to be in the same directory or in PYTHONPATH
# If running from a different location, copy eval_metrics.py to the same directory
try:
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )
except ImportError:
    # Try adding current script directory to path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )

@dataclass
class EvaluationConfig:
    """Configuration for TrOCR evaluation."""
    # Model settings
    model_id: str = "magistermilitum/tridis_v2_HTR_historical_manuscripts"
    base_model: str = "microsoft/trocr-large-handwritten"
    
    # Dataset settings
    dataset_name: str = "wnkh/medieval-latin"
    dataset_config: str = "final"
    dataset_split: str = "test"
    
    # Inference settings
    batch_size: int = 16
    max_length: int = 160
    num_beams: int = 3
    
    # Output settings
    output_dir: str = "evaluation_results"
    
    # Limit samples (for testing)
    max_samples: Optional[int] = None


def load_trocr_model(config: EvaluationConfig, device: torch.device):
    """
    Load the TrOCR model with custom weights from HuggingFace Hub.
    
    The model requires special handling:
    1. Load processor from the custom repo
    2. Load base TrOCR model
    3. Modify embeddings to match custom vocabulary
    4. Load custom weights
    
    Args:
        config: Evaluation configuration
        device: Torch device to load model on
    
    Returns:
        Tuple of (model, processor)
    """
    print(f"Loading processor from {config.model_id}...")
    processor = TrOCRProcessor.from_pretrained(config.model_id)
    
    print(f"Loading base model from {config.base_model}...")
    model = VisionEncoderDecoderModel.from_pretrained(config.base_model)
    
    # Download and load custom weights
    print(f"Downloading custom weights from {config.model_id}...")
    safetensors_path = hf_hub_download(
        repo_id=config.model_id,
        filename="model.safetensors"
    )
    state_dict = load_file(safetensors_path)
    
    # Configure the model to match custom vocabulary size
    print("Configuring model for custom vocabulary...")
    vocab_size = processor.tokenizer.vocab_size
    
    # Update config
    model.config.decoder.vocab_size = vocab_size
    model.config.vocab_size = vocab_size
    
    # Resize output projection layer
    model.decoder.output_projection = nn.Linear(1024, vocab_size)
    
    # Resize embedding layer
    model.decoder.embed_tokens = nn.Embedding(vocab_size, 1024, padding_idx=1)
    
    # Set special token IDs
    model.config.decoder_start_token_id = processor.tokenizer.cls_token_id
    model.config.pad_token_id = processor.tokenizer.pad_token_id
    model.config.eos_token_id = processor.tokenizer.sep_token_id
    
    # Set beam search parameters
    model.config.max_length = config.max_length
    model.config.early_stopping = True
    model.config.no_repeat_ngram_size = 3
    model.config.length_penalty = 2.0
    model.config.num_beams = config.num_beams
    
    # Optional decoder hyperparameters (from original repo)
    model.config.decoder.activation_function = "gelu"
    model.config.decoder.layernorm_embedding = True
    model.config.decoder.max_position_embeddings = 514
    model.config.decoder.scale_embedding = False
    model.config.decoder.use_learned_position_embeddings = True
    
    # Load the custom weights
    print("Loading custom weights into model...")
    model.load_state_dict(state_dict)
    
    model.to(device)
    model.eval()
    
    return model, processor


def inference_batch(
    model: VisionEncoderDecoderModel,
    processor: TrOCRProcessor,
    images: List[Image.Image],
    device: torch.device,
) -> List[str]:
    """
    Run inference on a batch of images.
    
    Args:
        model: TrOCR model
        processor: TrOCR processor
        images: List of PIL images
        device: Torch device
    
    Returns:
        List of predicted texts
    """
    # Process images
    pixel_values = processor(images=images, return_tensors="pt").pixel_values
    pixel_values = pixel_values.to(device)
    
    # Generate predictions
    with torch.no_grad():
        generated_ids = model.generate(pixel_values)
    
    # Decode predictions
    predictions = processor.batch_decode(generated_ids, skip_special_tokens=True)
    
    return predictions


def evaluate_model(
    model: VisionEncoderDecoderModel,
    processor: TrOCRProcessor,
    dataset,
    config: EvaluationConfig,
    device: torch.device,
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate the TrOCR model on the dataset.
    
    Args:
        model: TrOCR model
        processor: TrOCR processor
        dataset: HuggingFace dataset
        config: Evaluation configuration
        device: Torch device
    
    Returns:
        Tuple of (metrics dict, detailed results list)
    """
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Limit samples if specified
    if config.max_samples:
        dataset = dataset.select(range(min(config.max_samples, len(dataset))))
    
    total_samples = len(dataset)
    all_predictions = []
    all_ground_truths = []
    all_results = []
    
    print(f"Evaluating on {total_samples} samples with batch size {config.batch_size}...")
    
    # Process in batches
    for batch_start in tqdm(range(0, total_samples, config.batch_size), desc="Evaluating"):
        batch_end = min(batch_start + config.batch_size, total_samples)
        batch_indices = list(range(batch_start, batch_end))
        
        # Collect batch data
        images = []
        ground_truths = []
        for idx in batch_indices:
            sample = dataset[idx]
            
            # Get image
            image = sample['image']
            if not isinstance(image, Image.Image):
                image = Image.open(image).convert("RGB")
            else:
                image = image.convert("RGB")
            images.append(image)
            
            # Get ground truth
            ground_truths.append(sample['text'])
        
        # Run inference
        try:
            predictions = inference_batch(model, processor, images, device)
        except Exception as e:
            print(f"\nError processing batch at index {batch_start}: {e}")
            predictions = [""] * len(images)
        
        # Store results
        for i, (pred, gt) in enumerate(zip(predictions, ground_truths)):
            idx = batch_start + i
            sample_metrics = compute_sample_metrics(pred, gt)
            
            result = {
                'index': idx,
                'ground_truth': gt,
                'prediction': pred,
                'metrics': sample_metrics,
            }
            all_results.append(result)
            all_predictions.append(pred)
            all_ground_truths.append(gt)
    
    # Compute aggregate metrics
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Add metadata
    metrics_summary = {
        'model_id': config.model_id,
        'dataset': f"{config.dataset_name}/{config.dataset_config}",
        'split': config.dataset_split,
        'total_samples': total_samples,
        'batch_size': config.batch_size,
        'timestamp': datetime.now().isoformat(),
        'metrics': all_metrics,
    }
    
    # Save detailed results
    results_file = os.path.join(config.output_dir, 'detailed_results.json')
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    # Save metrics summary
    metrics_file = os.path.join(config.output_dir, 'metrics_summary.json')
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_summary, f, indent=2, ensure_ascii=False)
    
    return metrics_summary, all_results


def main():
    """Main evaluation function."""
    parser = argparse.ArgumentParser(description="Evaluate TrOCR model on medieval Latin dataset")
    parser.add_argument("--model_id", type=str, 
                        default="magistermilitum/tridis_v2_HTR_historical_manuscripts",
                        help="HuggingFace model ID")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin",
                        help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final",
                        help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results_trocr",
                        help="Output directory")
    parser.add_argument("--batch_size", type=int, default=16,
                        help="Batch size for inference")
    parser.add_argument("--max_samples", type=int, default=None,
                        help="Maximum number of samples to evaluate (for testing)")
    parser.add_argument("--num_beams", type=int, default=3,
                        help="Number of beams for beam search")
    
    args = parser.parse_args()
    
    # Configuration
    config = EvaluationConfig(
        model_id=args.model_id,
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        output_dir=args.output_dir,
        batch_size=args.batch_size,
        max_samples=args.max_samples,
        num_beams=args.num_beams,
    )
    
    # Device
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    
    # Load model
    print("\n" + "=" * 60)
    print("LOADING MODEL")
    print("=" * 60)
    model, processor = load_trocr_model(config, device)
    
    # Load dataset
    print("\nLoading dataset...")
    dataset = load_dataset(
        config.dataset_name,
        config.dataset_config,
        split=config.dataset_split
    )
    print(f"Dataset loaded: {len(dataset)} samples")
    
    # Run evaluation
    print("\n" + "=" * 60)
    print("RUNNING EVALUATION")
    print("=" * 60)
    metrics, results = evaluate_model(model, processor, dataset, config, device)
    
    # Print results
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model_id']}")
    print(f"Dataset: {metrics['dataset']} ({metrics['split']})")
    print(f"Total Samples: {metrics['total_samples']}")
    
    print(f"\nDetailed results saved to: {config.output_dir}/detailed_results.json")
    print(f"Metrics summary saved to: {config.output_dir}/metrics_summary.json")
    
    # Show sample predictions
    print("\n" + "=" * 60)
    print("SAMPLE PREDICTIONS (First 5)")
    print("=" * 60)
    for result in results[:5]:
        print(f"\nSample {result['index']}:")
        print(f"  Ground Truth: {result['ground_truth']}")
        print(f"  Prediction:   {result['prediction']}")
        print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
        print(f"  Norm CER:     {result['metrics']['normalized']['cer']:.2%}")
        print("-" * 60)


if __name__ == "__main__":
    main()
