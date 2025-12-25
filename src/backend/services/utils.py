"""
Utility functions for OCR and LLM services.
"""
import logging

logger = logging.getLogger(__name__)


def get_device() -> str:
    """
    Get the best available device for PyTorch inference.
    
    Returns:
        'cuda' if NVIDIA GPU available,
        'mps' if Apple Silicon (M1/M2/M3) available,
        'cpu' otherwise
    """
    try:
        import torch
        if torch.cuda.is_available():
            logger.info("Using CUDA device for inference")
            return "cuda"
        elif torch.backends.mps.is_available():
            logger.info("Using MPS (Apple Silicon) device for inference")
            return "mps"
        else:
            logger.info("Using CPU for inference")
            return "cpu"
    except ImportError:
        return "cpu"

def get_device_for_paddlev5() -> str:
    """
    Get the best available device for PaddlePaddlev5.
    
    Returns:
        'cuda' if NVIDIA GPU available,
        'cpu' otherwise
    """
    best_device = get_device()
    if best_device == 'mps':
        return 'cpu'
    return 'cuda'