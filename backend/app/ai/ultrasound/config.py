"""Configuration for the dedicated Ultrasound PyTorch 2D U-Net pipeline."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Tuple
import torch


@dataclass
class UltrasoundSegmentationConfig:
    model_name: str = "PyTorch-2D-UNet-iUS"
    model_version: str = "0.2.0-pytorch-2dunet"
    in_channels: int = 1
    out_channels: int = 1  # Binary tumour-region logit
    base_features: int = 16
    dropout_p: float = 0.2
    target_size: Tuple[int, int] = (128, 128)
    mc_samples: int = 5
    uncertainty_threshold: float = 0.08
    device: str = field(default_factory=lambda: "cuda" if torch.cuda.is_available() else "cpu")

    @staticmethod
    def default_checkpoint_path(data_dir: Path) -> Path:
        return data_dir / "models" / "ultrasound" / "pytorch_2d_unet.pt"
