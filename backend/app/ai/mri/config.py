"""Configuration for the dedicated MRI MONAI 3D U-Net pipeline."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Tuple
import torch


@dataclass
class MRISegmentationConfig:
    model_name: str = "MONAI-3D-UNet-BraTS"
    model_version: str = "0.2.0-monai-3dunet"
    spatial_dims: int = 3
    in_channels: int = 1
    out_channels: int = 4  # 0: BG, 1: NCR/NET, 2: ED, 3 -> BraTS 4: ET
    channels: Tuple[int, ...] = (16, 32, 64, 128)
    strides: Tuple[int, ...] = (2, 2, 2)
    num_res_units: int = 2
    target_spacing_mm: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    roi_size: Tuple[int, int, int] = (64, 64, 48)
    device: str = field(default_factory=lambda: "cuda" if torch.cuda.is_available() else "cpu")
    label_map: Dict[int, str] = field(
        default_factory=lambda: {
            0: "Background",
            1: "NCR/NET (Necrotic/Non-Enhancing Core)",
            2: "ED (Peritumoral Edema)",
            4: "ET (GD-Enhancing Tumour)",
        }
    )

    @staticmethod
    def default_checkpoint_path(data_dir: Path) -> Path:
        return data_dir / "models" / "mri" / "monai_3d_unet.pt"
