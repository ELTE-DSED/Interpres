"""
OCR Evaluation Metrics Utilities

A reusable module for computing OCR evaluation metrics with support for
normalized and unnormalized text comparison.

Usage:
    from eval_metrics import compute_all_metrics
    
    predictions = ["Hello world", "Test text"]
    ground_truths = ["hello world", "test text"]
    
    metrics = compute_all_metrics(predictions, ground_truths)
    print(metrics['raw']['avg_cer'])  # CER on raw text
    print(metrics['normalized']['avg_cer'])  # CER on normalized text
"""

import re
import string
import unicodedata
from typing import List, Dict, Any, Optional, Tuple

import editdistance
import numpy as np

try:
    from sacrebleu import corpus_bleu
    HAS_SACREBLEU = True
except ImportError:
    HAS_SACREBLEU = False


# Default hallucination detection threshold
DEFAULT_MAX_LENGTH_RATIO = 3.0


# =============================================================================
# Hallucination Detection Functions
# =============================================================================

def is_hallucination(
    prediction: str,
    ground_truth: str,
    max_length_ratio: float = DEFAULT_MAX_LENGTH_RATIO,
) -> bool:
    """
    Detect if a prediction is a hallucination.
    
    Criteria:
    1. Prediction is much longer than ground truth (length ratio > max_length_ratio)
    2. Prediction contains long sequences of repeated characters (>50% same char)
    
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


def filter_hallucinations(
    predictions: List[str],
    ground_truths: List[str],
    max_length_ratio: float = DEFAULT_MAX_LENGTH_RATIO,
) -> Tuple[List[str], int]:
    """
    Filter hallucinations from predictions by replacing them with empty strings.
    
    Args:
        predictions: List of predicted texts
        ground_truths: List of ground truth texts
        max_length_ratio: Maximum allowed ratio for hallucination detection
    
    Returns:
        Tuple of (filtered_predictions, hallucination_count)
    """
    filtered = []
    hallucination_count = 0
    
    for pred, gt in zip(predictions, ground_truths):
        if is_hallucination(pred, gt, max_length_ratio):
            filtered.append("")  # Replace hallucination with empty string
            hallucination_count += 1
        else:
            filtered.append(pred)
    
    return filtered, hallucination_count


# =============================================================================
# Text Normalization Functions
# =============================================================================

def normalize_text(
    text: str,
    lowercase: bool = True,
    remove_accents: bool = True,
) -> str:
    """
    Normalize text by lowercasing and removing accents.
    
    This follows the TrOCR evaluation approach where metrics are computed
    on normalized text to separate pure OCR errors from case/accent differences.
    
    Args:
        text: Input text to normalize
        lowercase: Whether to convert to lowercase
        remove_accents: Whether to remove accents (NFKD → ASCII)
    
    Returns:
        Normalized text
    """
    result = text
    
    if lowercase:
        result = result.lower()
    
    if remove_accents:
        # Unicode NFKD normalization: decomposes characters into base + accent
        # Then encode to ASCII, ignoring characters that can't be represented
        result = unicodedata.normalize("NFKD", result).encode("ASCII", "ignore").decode("ASCII")
    
    return result


def clean_text(
    text: str,
    remove_punctuation: bool = True,
    remove_extra_spaces: bool = True,
    punctuation_chars: Optional[str] = None,
) -> str:
    """
    Clean text by removing punctuation and normalizing whitespace.
    
    Args:
        text: Input text to clean
        remove_punctuation: Whether to remove punctuation characters
        remove_extra_spaces: Whether to collapse multiple spaces to single space
        punctuation_chars: Custom punctuation characters to remove (default: ",.;")
    
    Returns:
        Cleaned text
    """
    result = text
    
    if remove_punctuation:
        chars_to_remove = punctuation_chars if punctuation_chars else ",.;"
        result = re.sub(f"[{re.escape(chars_to_remove)}]", "", result)
    
    if remove_extra_spaces:
        result = re.sub(r"\s+", " ", result).strip()
    
    return result


def normalize_and_clean(
    text: str,
    lowercase: bool = True,
    remove_accents: bool = True,
    remove_punctuation: bool = True,
    remove_extra_spaces: bool = True,
) -> str:
    """
    Apply both normalization and cleaning to text.
    
    Args:
        text: Input text
        lowercase: Whether to convert to lowercase
        remove_accents: Whether to remove accents
        remove_punctuation: Whether to remove punctuation
        remove_extra_spaces: Whether to normalize whitespace
    
    Returns:
        Normalized and cleaned text
    """
    result = normalize_text(text, lowercase=lowercase, remove_accents=remove_accents)
    result = clean_text(result, remove_punctuation=remove_punctuation, remove_extra_spaces=remove_extra_spaces)
    return result


# =============================================================================
# Single-Sample Metric Functions
# =============================================================================

def calculate_cer(prediction: str, ground_truth: str) -> float:
    """
    Calculate Character Error Rate (CER) between prediction and ground truth.
    
    CER = edit_distance(pred, gt) / max(len(pred), len(gt))
    
    Note: This uses max(pred, gt) as denominator (like TrOCR), not just len(gt).
    This prevents CER > 1.0 when prediction is much longer than ground truth.
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
    
    Returns:
        Character Error Rate (0.0 to 1.0)
    """
    if len(prediction) == 0 and len(ground_truth) == 0:
        return 0.0
    
    pred_chars = list(prediction)
    gt_chars = list(ground_truth)
    
    distance = editdistance.eval(pred_chars, gt_chars)
    max_len = max(len(pred_chars), len(gt_chars))
    
    return distance / max_len if max_len > 0 else 0.0


def calculate_cer_standard(prediction: str, ground_truth: str) -> float:
    """
    Calculate Character Error Rate using standard formula.
    
    CER = edit_distance(pred, gt) / len(gt)
    
    This is the standard formulation where CER can exceed 1.0 if the
    prediction contains many insertions.
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
    
    Returns:
        Character Error Rate (0.0+)
    """
    if len(ground_truth) == 0:
        return 0.0 if len(prediction) == 0 else 1.0
    
    distance = editdistance.eval(prediction, ground_truth)
    return distance / len(ground_truth)


def calculate_wer(prediction: str, ground_truth: str) -> float:
    """
    Calculate Word Error Rate (WER) between prediction and ground truth.
    
    WER = edit_distance(pred_words, gt_words) / max(len(pred_words), len(gt_words))
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
    
    Returns:
        Word Error Rate (0.0 to 1.0)
    """
    pred_words = prediction.split()
    gt_words = ground_truth.split()
    
    if len(pred_words) == 0 and len(gt_words) == 0:
        return 0.0
    
    distance = editdistance.eval(pred_words, gt_words)
    max_len = max(len(pred_words), len(gt_words))
    
    return distance / max_len if max_len > 0 else 0.0

def calculate_standard_wer(prediction: str, ground_truth: str) -> float:
    """
    Calculate Standard Word Error Rate (WER).
    
    WER = edit_distance(pred_words, gt_words) / len(gt_words)
    """
    # 1. basic split (see Note below regarding punctuation)
    pred_words = prediction.split()
    gt_words = ground_truth.split()
    
    # 2. Edge case: Empty Ground Truth
    if len(gt_words) == 0:
        # If GT is empty but prediction is not, it's 100% insertion error (often treated as 1.0)
        return 1.0 if len(pred_words) > 0 else 0.0
    
    # 3. Calculate Distance
    # editdistance.eval works on lists of strings (words) just as well as characters
    distance = editdistance.eval(pred_words, gt_words)
    
    # 4. Standard Denominator
    return distance / len(gt_words)


def calculate_edit_distance(prediction: str, ground_truth: str) -> int:
    """
    Calculate raw Levenshtein edit distance.
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
    
    Returns:
        Edit distance (number of character edits needed)
    """
    return editdistance.eval(prediction, ground_truth)


def calculate_exact_match(prediction: str, ground_truth: str) -> bool:
    """
    Check if prediction exactly matches ground truth (after stripping whitespace).
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
    
    Returns:
        True if texts match exactly, False otherwise
    """
    return prediction.strip() == ground_truth.strip()


# =============================================================================
# Batch Metric Functions
# =============================================================================

def calculate_bleu(predictions: List[str], ground_truths: List[str]) -> float:
    """
    Calculate corpus BLEU score.
    
    Args:
        predictions: List of predicted texts
        ground_truths: List of ground truth texts
    
    Returns:
        BLEU score (0.0 to 100.0)
    """
    if not HAS_SACREBLEU:
        return 0.0
    
    if not predictions or not ground_truths:
        return 0.0
    
    try:
        # sacrebleu expects references as list of lists
        references = [[gt] for gt in ground_truths]
        return corpus_bleu(predictions, references).score
    except Exception:
        return 0.0


def compute_batch_metrics(
    predictions: List[str],
    ground_truths: List[str],
    normalize: bool = False,
    clean: bool = False,
    max_length_ratio: float = DEFAULT_MAX_LENGTH_RATIO,
    filter_hallucinations_flag: bool = True,
) -> Dict[str, Any]:
    """
    Compute all metrics for a batch of predictions and ground truths.
    
    Args:
        predictions: List of predicted texts
        ground_truths: List of ground truth texts
        normalize: Whether to normalize text before computing metrics
        clean: Whether to clean text (remove punctuation) before computing metrics
        max_length_ratio: Maximum prediction/ground_truth length ratio before treating as hallucination
        filter_hallucinations_flag: Whether to filter hallucinations (replace with empty string)
    
    Returns:
        Dictionary with computed metrics:
        - avg_cer: Average Character Error Rate
        - avg_wer: Average Word Error Rate  
        - exact_match_rate: Percentage of exact matches
        - bleu: BLEU score
        - avg_edit_distance: Average edit distance
        - median_edit_distance: Median edit distance
        - total_samples: Number of samples
        - hallucinations: Number of hallucinations filtered
    """
    if len(predictions) != len(ground_truths):
        raise ValueError("predictions and ground_truths must have the same length")
    
    if len(predictions) == 0:
        return {
            'avg_cer': 0.0,
            'avg_wer': 0.0,
            'exact_match_rate': 0.0,
            'bleu': 0.0,
            'avg_edit_distance': 0.0,
            'median_edit_distance': 0.0,
            'total_samples': 0,
            'hallucinations': 0,
        }
    
    # Filter hallucinations if enabled
    hallucination_count = 0
    if filter_hallucinations_flag:
        predictions, hallucination_count = filter_hallucinations(
            predictions, ground_truths, max_length_ratio
        )
    
    # Apply normalization/cleaning if requested
    if normalize or clean:
        processed_preds = []
        processed_gts = []
        for pred, gt in zip(predictions, ground_truths):
            if normalize and clean:
                processed_preds.append(normalize_and_clean(pred))
                processed_gts.append(normalize_and_clean(gt))
            elif normalize:
                processed_preds.append(normalize_text(pred))
                processed_gts.append(normalize_text(gt))
            else:  # clean only
                processed_preds.append(clean_text(pred))
                processed_gts.append(clean_text(gt))
        predictions = processed_preds
        ground_truths = processed_gts
    
    # Compute per-sample metrics
    cers = []
    wers = []
    edit_distances = []
    exact_matches = []
    
    for pred, gt in zip(predictions, ground_truths):
        cers.append(calculate_cer_standard(pred, gt))
        wers.append(calculate_standard_wer(pred, gt))
        edit_distances.append(calculate_edit_distance(pred, gt))
        exact_matches.append(calculate_exact_match(pred, gt))
    
    # Compute aggregates
    total_samples = len(predictions)
    exact_match_count = sum(exact_matches)
    
    return {
        'avg_cer': float(np.mean(cers)),
        'avg_wer': float(np.mean(wers)),
        'exact_match_count': exact_match_count,
        'exact_match_rate': (exact_match_count / total_samples) * 100,
        'bleu': calculate_bleu(predictions, ground_truths),
        'avg_edit_distance': float(np.mean(edit_distances)),
        'median_edit_distance': float(np.median(edit_distances)),
        'total_samples': total_samples,
        'hallucinations': hallucination_count,
    }


def compute_all_metrics(
    predictions: List[str],
    ground_truths: List[str],
    max_length_ratio: float = DEFAULT_MAX_LENGTH_RATIO,
    filter_hallucinations_flag: bool = True,
) -> Dict[str, Dict[str, Any]]:
    """
    Compute all metrics for both raw and normalized text.
    
    This is the main entry point for evaluation, providing metrics on:
    - raw: Original text as-is
    - normalized: Lowercase + accent-normalized text
    - cleaned: Normalized + punctuation removed
    
    Hallucination filtering is applied once before computing all metric variants,
    so the same filtered predictions are used for raw, normalized, and cleaned.
    
    Args:
        predictions: List of predicted texts
        ground_truths: List of ground truth texts
        max_length_ratio: Maximum prediction/ground_truth length ratio before treating as hallucination
        filter_hallucinations_flag: Whether to filter hallucinations (replace with empty string)
    
    Returns:
        Dictionary with three keys: 'raw', 'normalized', 'cleaned'
        Each containing the full set of metrics including hallucination count.
    
    Example:
        >>> metrics = compute_all_metrics(predictions, ground_truths)
        >>> print(f"Raw CER: {metrics['raw']['avg_cer']:.2%}")
        >>> print(f"Hallucinations: {metrics['raw']['hallucinations']}")
    """
    # Filter hallucinations once, use same filtered predictions for all variants
    hallucination_count = 0
    if filter_hallucinations_flag:
        predictions, hallucination_count = filter_hallucinations(
            predictions, ground_truths, max_length_ratio
        )
    
    # Compute metrics without re-filtering (already filtered above)
    raw = compute_batch_metrics(predictions, ground_truths, normalize=False, clean=False, filter_hallucinations_flag=False)
    normalized = compute_batch_metrics(predictions, ground_truths, normalize=True, clean=False, filter_hallucinations_flag=False)
    cleaned = compute_batch_metrics(predictions, ground_truths, normalize=True, clean=True, filter_hallucinations_flag=False)
    
    # Add hallucination count to all variants
    raw['hallucinations'] = hallucination_count
    normalized['hallucinations'] = hallucination_count
    cleaned['hallucinations'] = hallucination_count
    
    return {
        'raw': raw,
        'normalized': normalized,
        'cleaned': cleaned,
    }


def compute_sample_metrics(
    prediction: str,
    ground_truth: str,
    max_length_ratio: float = DEFAULT_MAX_LENGTH_RATIO,
    filter_hallucinations_flag: bool = True,
) -> Dict[str, Any]:
    """
    Compute metrics for a single sample, returning both raw and normalized values.
    
    Useful for per-sample detailed results.
    
    Args:
        prediction: Predicted text
        ground_truth: Ground truth text
        max_length_ratio: Maximum prediction/ground_truth length ratio before treating as hallucination
        filter_hallucinations_flag: Whether to filter hallucinations (replace with empty string)
    
    Returns:
        Dictionary with raw and normalized metrics for this sample, plus hallucination flag.
    """
    # Check for hallucination
    hallucination = False
    if filter_hallucinations_flag and is_hallucination(prediction, ground_truth, max_length_ratio):
        hallucination = True
        prediction = ""  # Replace with empty string
    # Raw metrics
    raw_cer = calculate_cer_standard(prediction, ground_truth)
    raw_wer = calculate_standard_wer(prediction, ground_truth)
    raw_edit_distance = calculate_edit_distance(prediction, ground_truth)
    raw_exact_match = calculate_exact_match(prediction, ground_truth)
    
    # Normalized metrics
    norm_pred = normalize_text(prediction)
    norm_gt = normalize_text(ground_truth)
    norm_cer = calculate_cer_standard(norm_pred, norm_gt)
    norm_wer = calculate_standard_wer(norm_pred, norm_gt)
    norm_edit_distance = calculate_edit_distance(norm_pred, norm_gt)
    norm_exact_match = calculate_exact_match(norm_pred, norm_gt)
    
    return {
        'raw': {
            'cer': raw_cer,
            'wer': raw_wer,
            'edit_distance': raw_edit_distance,
            'exact_match': raw_exact_match,
        },
        'normalized': {
            'cer': norm_cer,
            'wer': norm_wer,
            'edit_distance': norm_edit_distance,
            'exact_match': norm_exact_match,
        },
        'hallucination': hallucination,
    }


# =============================================================================
# Utility Functions
# =============================================================================

def format_metrics_summary(metrics: Dict[str, Dict[str, Any]]) -> str:
    """
    Format metrics dictionary as a human-readable string.
    
    Args:
        metrics: Output from compute_all_metrics()
    
    Returns:
        Formatted string for printing
    """
    lines = []
    lines.append("=" * 60)
    lines.append("EVALUATION METRICS")
    lines.append("=" * 60)
    
    for category in ['raw', 'normalized', 'cleaned']:
        m = metrics[category]
        lines.append(f"\n{category.upper()} TEXT METRICS:")
        lines.append(f"  CER:           {m['avg_cer']:.2%}")
        lines.append(f"  WER:           {m['avg_wer']:.2%}")
        lines.append(f"  Exact Match:   {m['exact_match_rate']:.2f}% ({m['exact_match_count']}/{m['total_samples']})")
        lines.append(f"  BLEU:          {m['bleu']:.2f}")
        lines.append(f"  Avg Edit Dist: {m['avg_edit_distance']:.2f}")
        if 'hallucinations' in m:
            lines.append(f"  Hallucinations:{m['hallucinations']}")
    
    lines.append("=" * 60)
    return "\n".join(lines)
