import json
from dataclasses import dataclass
from pathlib import Path

try:
    from datasets import Dataset, DatasetDict

    HAS_DATASETS = True
except ImportError:
    HAS_DATASETS = False

# ==========================================
# CONFIGURATION
# ==========================================

# List of (source_name, data_path) to process.
# The data path should be a folder containing a detailed_results.json file.
BASE_DATA_DIR = "/Volumes/HP_P900/BSc Thesis/Interpres/experiments"
DATA_SOURCES = [
    # ("model_name", "path/to/data"),
    (
        "tridis_v2_HTR_historical_manuscripts",
        f"{BASE_DATA_DIR}/byt5/tridis_v2_HTR_historical_manuscripts/test/detailed_results.json",
    ),
    (
        "tridis_v2_HTR_historical_manuscripts",
        f"{BASE_DATA_DIR}/byt5/tridis_v2_HTR_historical_manuscripts/validation/detailed_results.json",
    ),
    ("trocr_medieval_base", f"{BASE_DATA_DIR}/byt5/trocr_medieval_base/test/detailed_results.json"),
    ("trocr_medieval_base", f"{BASE_DATA_DIR}/byt5/trocr_medieval_base/train/detailed_results.json"),
    ("trocr_medieval_base", f"{BASE_DATA_DIR}/byt5/trocr_medieval_base/validation/detailed_results.json"),
    (
        "deepseek_ocr_unsloth_finetune_latin_mix",
        f"{BASE_DATA_DIR}/deepseek_ocr/evaluation_results/3-ep-catmus-eval/detailed_results.json",
    ),
    ("dotsocr", f"{BASE_DATA_DIR}/dots.ocr/evaluation_results/CATMuS/filtered/detailed_results.json"),
    ("olmocr", f"{BASE_DATA_DIR}/olmocr/evaluation_results/CATMuS/1-ep/detailed_results.json"),
    ("paddleocr", f"{BASE_DATA_DIR}/paddleocr/evaluation_results/detailed_results.json"),
    ("qwen2vl", f"{BASE_DATA_DIR}/qwen2vl/evaluation_results/detailed_results.json"),
    (
        "trocr_medieval_castilian_hybrida",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_castilian_hybrida/detailed_results.json",
    ),
    (
        "trocr_medieval_cursiva",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_cursiva/detailed_results.json",
    ),
    (
        "trocr_medieval_humanistica",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_humanistica/detailed_results.json",
    ),
    (
        "trocr_medieval_latin_caroline",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_latin_caroline/detailed_results.json",
    ),
    (
        "trocr_medieval_latin_praegothica",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_praegothica/detailed_results.json",
    ),
    (
        "trocr_medieval_latin_print",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_print/detailed_results.json",
    ),
    (
        "trocr_medieval_latin_semihybrida",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_semihybrida/detailed_results.json",
    ),
    (
        "trocr_medieval_latin_semitextualis",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_semitextualis/detailed_results.json",
    ),
    (
        "trocr_medieval_latin_textualis",
        f"{BASE_DATA_DIR}/trocr_medieval/evaluation_results/CATMuS/trocr_medieval_textualis/detailed_results.json",
    ),
]

PUSH_TO_HUB_REPO = "wnkh/medieval-latin-ocr-correction"  # e.g. "wnkh/byt5-finetune-data"

# ==========================================


@dataclass
class Sample:
    """A single training sample."""

    synthetic_wrong_text: str  # OCR prediction (corrupted)
    text: str  # Ground truth (correct)
    # source_model: str
    cer: float


def load_results(file_path: Path) -> list[dict]:
    if file_path.exists():
        with open(file_path, encoding="utf-8") as f:
            return json.load(f)

    print(f"Warning: No results file found at {file_path}")
    return []


def filter_sample(result: dict) -> tuple[bool, str]:
    """Check if a sample should be included."""
    if result.get("hallucination", False):
        return False, "hallucination"
    if result.get("error"):
        return False, "error"

    prediction = result.get("prediction", "")
    ground_truth = result.get("ground_truth", "")

    if not prediction or not prediction.strip():
        return False, "empty_prediction"
    if not ground_truth or not ground_truth.strip():
        return False, "empty_ground_truth"

    # Check length
    if len(ground_truth.strip()) < 5:
        return False, "text_too_short"

    # Check CER
    metrics = result.get("metrics", {})
    normalized = metrics.get("normalized", metrics.get("raw", {}))
    cer = normalized.get("cer", 1.0)

    if cer >= 0.75:
        return False, "cer_too_high"

    if cer < 0.1:
        return False, "cer_too_low"

    return True, ""


def extract_sample(result: dict, source_model: str) -> Sample | None:
    """Extract a Sample from a result dict."""
    should_include, _ = filter_sample(result)
    if not should_include:
        return None

    metrics = result.get("metrics", {})
    normalized = metrics.get("normalized", metrics.get("raw", {}))
    cer = normalized.get("cer", 0.0)

    return Sample(
        synthetic_wrong_text=result["prediction"].strip(),
        text=result["ground_truth"].strip(),
        # source_model=source_model,
        cer=cer,
    )


def load_samples(data_dir: Path, source_name: str) -> tuple[list[Sample], int]:
    """Load samples from a data directory."""
    results = load_results(data_dir)

    samples = []
    total = len(results)

    for result in results:
        sample = extract_sample(result, source_name)
        if sample:
            samples.append(sample)

    return samples, total


def push_to_hub(samples):
    if not PUSH_TO_HUB_REPO:
        print("\nError: Please set PUSH_TO_HUB_REPO in the script to push data.")
        return

    if not HAS_DATASETS:
        print("\nError: 'datasets' library needed for Hub push. Run: pip install datasets")
        return

    print(f"Pushing to {PUSH_TO_HUB_REPO}...")

    def samples_to_dict(samples):
        return {
            "synthetic_wrong_text": [s.synthetic_wrong_text for s in samples],
            "text": [s.text for s in samples],
            # "source_model": [s.source_model for s in samples],
            "cer": [s.cer for s in samples],
        }

    # Create a single 'train' split
    ds = DatasetDict({"train": Dataset.from_dict(samples_to_dict(samples))})
    ds.push_to_hub(PUSH_TO_HUB_REPO)
    print("Pushed successfully.")


def main():
    print(f"Generating synthetic data from {len(DATA_SOURCES)} sources...")

    all_samples = []

    for name, path_str in DATA_SOURCES:
        path = Path(path_str)
        print(f"\nProcessing: {name} ({path})")

        samples, total = load_samples(path, name)
        all_samples.extend(samples)
        print(f"  Loaded: {len(samples)}/{total} included")

    # Push
    push_to_hub(all_samples)
    print("\nDone.")


if __name__ == "__main__":
    main()
