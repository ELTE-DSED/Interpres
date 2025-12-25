#!/usr/bin/env python3
"""
TrOCR Fine-tuning Script for Latin Medieval Manuscripts

Fine-tunes TrOCR on the wnkh/latin-mix dataset for medieval Latin OCR.

Usage:
    python train_latin_mix.py
    python train_latin_mix.py --epochs 5 --batch_size 8
    python train_latin_mix.py --base_model microsoft/trocr-base-handwritten
"""

import argparse
import os
from typing import Optional

import evaluate
import numpy as np
import torch
from datasets import load_dataset
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from transformers import (
    TrOCRProcessor,
    VisionEncoderDecoderModel,
    Seq2SeqTrainingArguments,
    Seq2SeqTrainer,
    default_data_collator,
)


class LatinMixDataset(Dataset):
    """Dataset class for wnkh/latin-mix HuggingFace dataset."""
    
    def __init__(self, hf_dataset, processor, max_target_length: int = 128):
        """
        Args:
            hf_dataset: HuggingFace dataset with 'image' and 'text' columns
            processor: TrOCR processor
            max_target_length: Maximum length for tokenized text
        """
        self.dataset = hf_dataset
        self.processor = processor
        self.max_target_length = max_target_length

    def __len__(self):
        return len(self.dataset)

    def __getitem__(self, idx):
        sample = self.dataset[idx]
        
        # Get image - it's already a PIL Image from the HF dataset
        image = sample['image']
        if not isinstance(image, Image.Image):
            image = Image.fromarray(np.array(image))
        
        # Convert to RGB if needed
        image = image.convert("RGB")
        
        # Get text
        text = sample.get('text', '')
        
        # Process image
        pixel_values = self.processor(
            images=image, 
            return_tensors="pt"
        ).pixel_values.squeeze()
        
        # Tokenize text
        labels = self.processor.tokenizer(
            text,
            padding="max_length",
            max_length=self.max_target_length,
            truncation=True
        ).input_ids
        
        # Replace pad tokens with -100 so they're ignored by loss
        labels = [
            label if label != self.processor.tokenizer.pad_token_id else -100 
            for label in labels
        ]
        
        return {
            "pixel_values": pixel_values,
            "labels": torch.tensor(labels)
        }


def compute_metrics(pred, processor, cer_metric):
    """Compute CER metric for evaluation."""
    labels_ids = pred.label_ids
    pred_ids = pred.predictions
    
    # Replace -100 with pad token id
    labels_ids[labels_ids == -100] = processor.tokenizer.pad_token_id
    
    # Decode predictions and labels
    pred_str = processor.batch_decode(pred_ids, skip_special_tokens=True)
    label_str = processor.batch_decode(labels_ids, skip_special_tokens=True)
    
    # Compute CER
    cer = cer_metric.compute(predictions=pred_str, references=label_str)
    
    return {"cer": cer}


def train(
    base_model: str = "medieval-data/trocr-medieval-base",
    dataset_name: str = "wnkh/latin-mix",
    output_dir: str = "./trocr_latin_finetuned",
    epochs: int = 10,
    batch_size: int = 4,
    learning_rate: float = 5e-5,
    max_target_length: int = 128,
    logging_steps: int = 100,
    save_steps: int = 500,
    eval_steps: int = 500,
    fp16: bool = False,
    use_mps: bool = False,
):
    """
    Fine-tune TrOCR on latin-mix dataset.
    
    Args:
        base_model: Pre-trained TrOCR model to fine-tune
        dataset_name: HuggingFace dataset name
        output_dir: Directory to save model checkpoints
        epochs: Number of training epochs
        batch_size: Training batch size
        learning_rate: Learning rate
        max_target_length: Maximum target sequence length
        logging_steps: Log every N steps
        save_steps: Save checkpoint every N steps
        eval_steps: Evaluate every N steps
        fp16: Use mixed precision training (GPU only)
        use_mps: Use Apple MPS acceleration
    """
    print("=" * 60)
    print("TrOCR Fine-tuning for Latin Medieval Manuscripts")
    print("=" * 60)
    print(f"Base model:     {base_model}")
    print(f"Dataset:        {dataset_name}")
    print(f"Output dir:     {output_dir}")
    print(f"Epochs:         {epochs}")
    print(f"Batch size:     {batch_size}")
    print(f"Learning rate:  {learning_rate}")
    print()
    
    # Determine device
    if use_mps and torch.backends.mps.is_available():
        device = torch.device("mps")
        print("Using Apple MPS acceleration")
    elif torch.cuda.is_available():
        device = torch.device("cuda")
        print(f"Using CUDA: {torch.cuda.get_device_name(0)}")
    else:
        device = torch.device("cpu")
        print("Using CPU")
    
    # Load processor
    print(f"\nLoading processor from {base_model}...")
    processor = TrOCRProcessor.from_pretrained(base_model)
    
    # Load datasets
    print(f"\nLoading dataset {dataset_name}...")
    
    try:
        train_hf = load_dataset(dataset_name, split="train")
        print(f"  Train samples:      {len(train_hf)}")
    except Exception as e:
        print(f"Error loading train split: {e}")
        return
    
    # Load validation split for evaluation during training
    try:
        val_hf = load_dataset(dataset_name, split="validation")
        print(f"  Validation samples: {len(val_hf)}")
    except Exception as e:
        print(f"Warning: Could not load validation split: {e}")
        # Use 10% of train as validation
        split_idx = int(len(train_hf) * 0.9)
        val_hf = train_hf.select(range(split_idx, len(train_hf)))
        train_hf = train_hf.select(range(split_idx))
        print(f"  Created validation from train: {len(val_hf)}")
    
    # Load test split (for final evaluation, not used during training)
    try:
        test_hf = load_dataset(dataset_name, split="test")
        print(f"  Test samples:       {len(test_hf)}")
    except Exception as e:
        print(f"  No test split available: {e}")
        test_hf = None
    
    # Create dataset objects
    train_dataset = LatinMixDataset(train_hf, processor, max_target_length)
    eval_dataset = LatinMixDataset(val_hf, processor, max_target_length)
    
    # Load model
    print(f"\nLoading model from {base_model}...")
    model = VisionEncoderDecoderModel.from_pretrained(base_model)
    
    # Configure model
    model.config.decoder_start_token_id = processor.tokenizer.cls_token_id
    model.config.pad_token_id = processor.tokenizer.pad_token_id
    model.config.vocab_size = model.config.decoder.vocab_size
    model.config.eos_token_id = processor.tokenizer.sep_token_id
    model.config.max_length = max_target_length
    model.config.early_stopping = True
    model.config.no_repeat_ngram_size = 3
    model.config.length_penalty = 2.0
    model.config.num_beams = 4
    
    # Move to device
    model.to(device)
    
    # Load CER metric
    cer_metric = evaluate.load("cer")
    
    # Training arguments
    training_args = Seq2SeqTrainingArguments(
        output_dir=output_dir,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        num_train_epochs=epochs,
        learning_rate=learning_rate,
        logging_steps=logging_steps,
        save_steps=save_steps,
        eval_steps=eval_steps,
        save_strategy="steps",
        eval_strategy="steps",
        save_total_limit=3,
        predict_with_generate=True,
        generation_max_length=max_target_length,  # Required for recent transformers
        fp16=fp16 and torch.cuda.is_available(),
        bf16=not fp16 and torch.cuda.is_available(),  # Use bf16 if not fp16
        # dataloader_num_workers=4,  # Parallel data loading
        report_to="wandb",
        load_best_model_at_end=True,
        metric_for_best_model="cer",
        greater_is_better=False,  # Lower CER is better
        # === Critical stabilization parameters ===
        max_grad_norm=1.0,        # Gradient clipping - prevents exploding gradients!
        warmup_ratio=0.1,         # 10% warmup steps - smoother start
        weight_decay=0.01,        # Regularization to prevent overfitting
    )
    
    # Trainer
    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        compute_metrics=lambda pred: compute_metrics(pred, processor, cer_metric),
    )
    
    # Train
    print("\nStarting training...")
    print("=" * 60)
    trainer.train()
    
    # Save final model
    print(f"\nSaving final model to {output_dir}...")
    model.save_pretrained(output_dir)
    processor.save_pretrained(output_dir)
    
    print("\n" + "=" * 60)
    print("Training complete!")
    print("=" * 60)
    print(f"Model saved to: {output_dir}")
    
    # Final evaluation
    print("\nRunning final evaluation...")
    eval_results = trainer.evaluate()
    print(f"Final CER: {eval_results.get('eval_cer', 'N/A'):.4f}")
    
    return model, processor


def main():
    parser = argparse.ArgumentParser(
        description="Fine-tune TrOCR on latin-mix dataset"
    )
    parser.add_argument(
        "--base_model",
        type=str,
        default="medieval-data/trocr-medieval-base",
        help="Base TrOCR model to fine-tune (default: medieval-data/trocr-medieval-base)"
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default="wnkh/latin-mix",
        help="HuggingFace dataset name"
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="./trocr_latin_finetuned",
        help="Output directory for checkpoints"
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=10,
        help="Number of training epochs"
    )
    parser.add_argument(
        "--batch_size",
        type=int,
        default=4,
        help="Training batch size"
    )
    parser.add_argument(
        "--lr",
        type=float,
        default=2e-5,  # Lower LR for fine-tuning pre-trained models
        help="Learning rate"
    )
    parser.add_argument(
        "--max_length",
        type=int,
        default=128,
        help="Maximum target sequence length"
    )
    parser.add_argument(
        "--fp16",
        action="store_true",
        help="Use mixed precision training"
    )
    parser.add_argument(
        "--mps",
        action="store_true",
        help="Use Apple MPS acceleration"
    )
    
    args = parser.parse_args()
    
    train(
        base_model=args.base_model,
        dataset_name=args.dataset,
        output_dir=args.output_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        max_target_length=args.max_length,
        fp16=args.fp16,
        use_mps=args.mps,
    )


if __name__ == "__main__":
    main()
