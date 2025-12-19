"""
Evaluation script for DeepSeek OCR model using vLLM.
Evaluates OCR performance with CER, WER, BLEU, exact match, and edit distance metrics.
Computes both raw and normalized text metrics.
"""

import argparse
import os
import sys
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from PIL import Image
from datasets import load_dataset
from tqdm import tqdm
from vllm import LLM, SamplingParams
from vllm.model_executor.models.deepseek_ocr import NGramPerReqLogitsProcessor

# Environment variables
from dotenv import load_dotenv
load_dotenv(dotenv_path="../../../.env")

os.environ["HF_TOKEN"] = os.getenv("HF_TOKEN")
os.environ["WANDB_API_KEY"] = os.getenv("WANDB_API_KEY")
os.environ["WANDB_PROJECT"] = os.getenv("WANDB_PROJECT")

from vllm.model_executor.models.deepseek_vl2 import MlpProjectorConfig
from transformers import PretrainedConfig

# Dynamically add __getitem__ method
def _getitem(self, key):
    return getattr(self, key)
PretrainedConfig.__getitem__ = _getitem

# Import eval_metrics - expects it to be in the same directory or parent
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
    """Configuration for OCR evaluation."""
    model_name: str = "wnkh/deepseek_ocr_unsloth_finetune_latin"
    dataset_name: str = "wnkh/medieval-latin"
    dataset_config: str = "final"
    dataset_split: str = "test"
    output_dir: str = "evaluation_results"
    batch_size: int = 32
    max_tokens: int = 8192
    temperature: float = 0.0
    prompt: str = "<image>\nDo old Latin OCR. "
    ngram_size: int = 30
    window_size: int = 90
    whitelist_token_ids: set = None
    max_samples: Optional[int] = None
    
    def __post_init__(self):
        if self.whitelist_token_ids is None:
            self.whitelist_token_ids = {128821, 128822}  # <td>, </td>


def create_batched_inputs(
    samples: List[Dict[str, Any]], 
    prompt: str
) -> List[Dict[str, Any]]:
    """
    Create batched inputs for vLLM inference.
    
    Args:
        samples: List of dataset samples
        prompt: The prompt to use for OCR
    
    Returns:
        List of model inputs formatted for vLLM
    """
    model_inputs = []
    for sample in samples:
        image = sample['image']
        if not isinstance(image, Image.Image):
            image = Image.open(image).convert("RGB")
        else:
            image = image.convert("RGB")
        
        model_inputs.append({
            "prompt": prompt,
            "multi_modal_data": {"image": image}
        })
    
    return model_inputs


def evaluate_batch(
    llm: LLM,
    samples: List[Dict[str, Any]],
    sampling_params: SamplingParams,
    prompt: str,
    start_idx: int
) -> tuple[List[Dict[str, Any]], List[str], List[str]]:
    """
    Evaluate a batch of samples.
    
    Args:
        llm: The vLLM model instance
        samples: List of samples to evaluate
        sampling_params: vLLM sampling parameters
        prompt: The OCR prompt
        start_idx: Starting index for sample numbering
    
    Returns:
        Tuple of (results list, predictions list, ground_truths list)
    """
    results = []
    predictions = []
    ground_truths = []
    
    # Create batched inputs
    model_inputs = create_batched_inputs(samples, prompt)
    
    try:
        # Run batched inference
        outputs = llm.generate(model_inputs, sampling_params)
        
        for i, (sample, output) in enumerate(zip(samples, outputs)):
            ground_truth = sample['text']
            predicted_text = output.outputs[0].text if output.outputs else ""
            
            # Compute per-sample metrics (raw and normalized)
            sample_metrics = compute_sample_metrics(predicted_text, ground_truth)
            
            result = {
                'index': start_idx + i,
                'ground_truth': ground_truth,
                'prediction': predicted_text,
                'metrics': sample_metrics,
            }
            results.append(result)
            predictions.append(predicted_text)
            ground_truths.append(ground_truth)
            
    except Exception as e:
        print(f"\nError processing batch starting at {start_idx}: {str(e)}")
        # Add error results for all samples in the batch
        for i, sample in enumerate(samples):
            ground_truth = sample['text']
            results.append({
                'index': start_idx + i,
                'ground_truth': ground_truth,
                'prediction': '',
                'metrics': compute_sample_metrics('', ground_truth),
                'error': str(e)
            })
            predictions.append('')
            ground_truths.append(ground_truth)
    
    return results, predictions, ground_truths


def evaluate_model(
    llm: LLM,
    dataset,
    config: EvaluationConfig
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate the OCR model on the test dataset using batched inference.
    
    Args:
        llm: The vLLM model instance
        dataset: The test dataset
        config: Evaluation configuration
    
    Returns:
        Tuple of (metrics dict, results list)
    """
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Limit samples if specified
    if config.max_samples:
        dataset = dataset.select(range(min(config.max_samples, len(dataset))))
    
    total_samples = len(dataset)
    all_results = []
    all_predictions = []
    all_ground_truths = []
    
    # Create sampling parameters
    sampling_params = SamplingParams(
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        extra_args=dict(
            ngram_size=config.ngram_size,
            window_size=config.window_size,
            whitelist_token_ids=config.whitelist_token_ids,
        ),
        skip_special_tokens=False,
    )
    
    print(f"Evaluating on {total_samples} samples with batch size {config.batch_size}...")
    
    # Process in batches
    dataset_list = list(dataset)
    num_batches = (total_samples + config.batch_size - 1) // config.batch_size
    
    for batch_idx in tqdm(range(num_batches), desc="Evaluating batches"):
        start_idx = batch_idx * config.batch_size
        end_idx = min(start_idx + config.batch_size, total_samples)
        batch_samples = dataset_list[start_idx:end_idx]
        
        batch_results, batch_preds, batch_gts = evaluate_batch(
            llm=llm,
            samples=batch_samples,
            sampling_params=sampling_params,
            prompt=config.prompt,
            start_idx=start_idx
        )
        all_results.extend(batch_results)
        all_predictions.extend(batch_preds)
        all_ground_truths.extend(batch_gts)
    
    # Compute aggregate metrics (raw, normalized, cleaned)
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Build metrics summary
    metrics_summary = {
        'model_name': config.model_name,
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
    """Main evaluation function using vLLM."""
    
    parser = argparse.ArgumentParser(description="Evaluate DeepSeek OCR model")
    parser.add_argument("--model_name", type=str, default="unsloth/DeepSeek-OCR",
                        help="Model name or path")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin",
                        help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final",
                        help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results",
                        help="Output directory")
    parser.add_argument("--batch_size", type=int, default=8,
                        help="Batch size for inference")
    parser.add_argument("--max_samples", type=int, default=None,
                        help="Maximum number of samples to evaluate")
    
    args = parser.parse_args()
    
    # Configuration
    config = EvaluationConfig(
        model_name=args.model_name,
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        output_dir=args.output_dir,
        batch_size=args.batch_size,
        max_samples=args.max_samples,
    )
    
    print("Loading model with vLLM...")
    llm = LLM(
        model=config.model_name,
        enable_prefix_caching=False,
        mm_processor_cache_gb=0,
        logits_processors=[NGramPerReqLogitsProcessor],
        trust_remote_code=True,
    )
    
    print("Loading test dataset...")
    dataset = load_dataset(
        config.dataset_name, 
        config.dataset_config, 
        split=config.dataset_split
    )
    print(f"Dataset loaded: {len(dataset)} samples")
    
    # Run evaluation
    metrics, results = evaluate_model(llm, dataset, config)
    
    # Print results using formatted summary
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model_name']}")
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
    
    # Show error statistics if any
    errors = [r for r in results if 'error' in r]
    if errors:
        print(f"\nTotal errors encountered: {len(errors)}")
        print("First error:", errors[0].get('error', 'Unknown'))


if __name__ == "__main__":
    main()
