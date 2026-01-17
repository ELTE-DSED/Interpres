import torch
import logging

logger = logging.getLogger(__name__)

def get_device() -> torch.device:
    """
    Detects and returns the best available device for PyTorch operations.
    Priority: CUDA > MPS (Apple Silicon) > CPU
    """
    if torch.cuda.is_available():
        device = torch.device("cuda")
        device_name = torch.cuda.get_device_name(0)
        logger.info(f"Using NVIDIA CUDA device: {device_name}")
        return device
        
    if torch.backends.mps.is_available():
        device = torch.device("mps")
        logger.info("Using Apple MPS (Metal Performance Shaders) acceleration")
        return device
        
    device = torch.device("cpu")
    logger.info("No GPU acceleration found. Falling back to CPU.")
    return device

def get_device_str() -> str:
    """Returns the device string (cuda, mps, or cpu)."""
    return str(get_device())

if __name__ == "__main__":
    # Simple verification script
    logging.basicConfig(level=logging.INFO)
    print(f"Detected Device: {get_device()}")
