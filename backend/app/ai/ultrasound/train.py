"""Patient-level training and evaluation pipeline for PyTorch 2D Ultrasound U-Net."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import torch
import torch.nn as nn

from app.ai.mri.metrics import compute_segmentation_metrics
from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.model import UltrasoundUNet2D
from app.ai.ultrasound.preprocessing import (
    augment_ultrasound_pair,
    preprocess_ultrasound_frame,
    preprocess_ultrasound_mask,
)


def split_us_patients(
    patient_ids: List[str],
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> Dict[str, List[str]]:
    """Deterministic patient-level train / validation / test split."""
    rng = np.random.default_rng(seed)
    ids = list(patient_ids)
    rng.shuffle(ids)
    n = len(ids)
    n_train = max(1, int(n * train_ratio)) if n >= 3 else n
    n_val = max(1, int(n * val_ratio)) if n >= 3 else 0
    return {
        "train": ids[:n_train],
        "val": ids[n_train : n_train + n_val],
        "test": ids[n_train + n_val :],
    }


def _soft_dice_loss(logits: torch.Tensor, targets: torch.Tensor, eps: float = 1e-6) -> torch.Tensor:
    probs = torch.sigmoid(logits)
    num = 2.0 * torch.sum(probs * targets) + eps
    den = torch.sum(probs) + torch.sum(targets) + eps
    return 1.0 - num / den


def train_ultrasound_unet(
    train_pairs: List[Tuple[Path, Path]],
    val_pairs: Optional[List[Tuple[Path, Path]]] = None,
    checkpoint_out: Optional[Path] = None,
    epochs: int = 3,
    lr: float = 1e-3,
    cfg: Optional[UltrasoundSegmentationConfig] = None,
) -> Dict[str, Any]:
    """Train PyTorch 2D U-Net and track loss + Dice/IoU/Sensitivity/Precision/HD95."""
    if not train_pairs:
        raise ValueError("No ultrasound training pairs provided.")

    cfg = cfg or UltrasoundSegmentationConfig()
    val_pairs = val_pairs or train_pairs[-1:]
    model = UltrasoundUNet2D(
        in_channels=cfg.in_channels,
        out_channels=cfg.out_channels,
        base=cfg.base_features,
        dropout_p=cfg.dropout_p,
    ).to(cfg.device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    bce = nn.BCEWithLogitsLoss()
    rng = np.random.default_rng(42)

    history = []
    final_val_metrics: Dict[str, Optional[float]] = {}

    for epoch in range(1, epochs + 1):
        model.train()
        train_losses = []
        for img_path, mask_path in train_pairs:
            prep = preprocess_ultrasound_frame(img_path, target_size=cfg.target_size)
            mask_arr = preprocess_ultrasound_mask(mask_path, target_size=cfg.target_size)
            x = prep["tensor"].to(cfg.device)
            y = torch.from_numpy(mask_arr.astype(np.float32)).unsqueeze(0).unsqueeze(0).to(cfg.device)
            x, y = augment_ultrasound_pair(x, y, rng=rng)

            optimizer.zero_grad()
            logits = model(x)
            loss = 0.5 * bce(logits, y) + 0.5 * _soft_dice_loss(logits, y)
            loss.backward()
            optimizer.step()
            train_losses.append(float(loss.item()))

        model.eval()
        val_losses = []
        agg_metrics = []
        with torch.no_grad():
            for img_path, mask_path in val_pairs:
                prep = preprocess_ultrasound_frame(img_path, target_size=cfg.target_size)
                mask_arr = preprocess_ultrasound_mask(mask_path, target_size=cfg.target_size)
                x = prep["tensor"].to(cfg.device)
                y = torch.from_numpy(mask_arr.astype(np.float32)).unsqueeze(0).unsqueeze(0).to(cfg.device)
                logits = model(x)
                vloss = 0.5 * bce(logits, y) + 0.5 * _soft_dice_loss(logits, y)
                val_losses.append(float(vloss.item()))
                pred_bin = (torch.sigmoid(logits).squeeze().cpu().numpy() >= 0.5).astype(np.uint8)
                agg_metrics.append(compute_segmentation_metrics(pred_bin, mask_arr))

        final_val_metrics = agg_metrics[-1]
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(float(np.mean(train_losses)), 4),
                "val_loss": round(float(np.mean(val_losses)), 4),
                **final_val_metrics,
            }
        )

    if checkpoint_out is not None:
        checkpoint_out.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"model_state_dict": model.state_dict()}, str(checkpoint_out))
        cfg_path = checkpoint_out.with_suffix(".json")
        cfg_path.write_text(
            json.dumps(
                {
                    "model_name": cfg.model_name,
                    "model_version": cfg.model_version,
                    "target_size": list(cfg.target_size),
                    "epochs": epochs,
                    "final_metrics": final_val_metrics,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    return {
        "checkpoint_path": str(checkpoint_out) if checkpoint_out else None,
        "epochs": epochs,
        "history": history,
        "final_val_metrics": final_val_metrics,
    }
