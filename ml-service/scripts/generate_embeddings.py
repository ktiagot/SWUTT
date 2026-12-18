"""
Generate CLIP embeddings for all card images in a directory.

Loads a CLIP model via open_clip_torch, processes card images in batches,
L2-normalizes each embedding, and saves results as embeddings.npy and card_index.json.

Usage:
    python scripts/generate_embeddings.py \
        --images-dir data/card_images \
        --output-dir data \
        --model ViT-B-32 \
        --pretrained openai \
        --batch-size 32 \
        --device cuda
"""

import json
import logging
import sys
import time
from pathlib import Path

import numpy as np
import open_clip
import torch
from PIL import Image

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

VALID_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def _collect_image_paths(images_dir: Path) -> list[Path]:
    """Collect all valid image file paths from the directory.

    Returns a sorted list of paths with .jpg, .jpeg, or .png extensions.
    """
    paths = sorted(
        p
        for p in images_dir.iterdir()
        if p.is_file() and p.suffix.lower() in VALID_EXTENSIONS
    )
    return paths


def generate_embeddings(
    images_dir: Path,
    output_dir: Path,
    model_name: str = "ViT-B-32",
    pretrained: str = "openai",
    batch_size: int = 32,
    device: str = "cpu",
) -> None:
    """Generate CLIP embeddings for all card images.

    Args:
        images_dir: Path to card_images directory.
        output_dir: Path where embeddings.npy and card_index.json are saved.
        model_name: CLIP variant name (e.g., "ViT-B-32", "ViT-L-14").
        pretrained: Pretrained weights source (e.g., "openai").
        batch_size: Batch size for processing (1-256).
        device: Inference device ('cpu' or 'cuda').

    Raises:
        SystemExit: If images_dir is missing or no valid images are found.
    """
    # --- Validate images directory ---
    if not images_dir.exists():
        logger.error(
            "Images directory does not exist: %s", images_dir
        )
        sys.exit(1)

    if not images_dir.is_dir():
        logger.error(
            "Images path is not a directory: %s", images_dir
        )
        sys.exit(1)

    # --- Collect image paths ---
    image_paths = _collect_image_paths(images_dir)
    if not image_paths:
        logger.error(
            "No valid image files (.jpg, .jpeg, .png) found in: %s", images_dir
        )
        sys.exit(1)

    total_images = len(image_paths)
    logger.info("Found %d images to process in %s", total_images, images_dir)

    # --- Clamp batch size to valid range ---
    if batch_size < 1 or batch_size > 256:
        clamped = max(1, min(256, batch_size))
        logger.warning(
            "Batch size %d out of range [1, 256], clamping to %d",
            batch_size,
            clamped,
        )
        batch_size = clamped

    # --- Load CLIP model ---
    logger.info(
        "Loading CLIP model: %s (pretrained=%s) on device=%s",
        model_name,
        pretrained,
        device,
    )
    model, _, preprocess = open_clip.create_model_and_transforms(
        model_name, pretrained=pretrained, device=device
    )
    model.eval()

    # --- Process images in batches ---
    embeddings_list: list[np.ndarray] = []
    card_index: list[str] = []
    processed_count = 0
    skipped_count = 0
    start_time = time.time()

    for batch_start in range(0, total_images, batch_size):
        batch_end = min(batch_start + batch_size, total_images)
        batch_paths = image_paths[batch_start:batch_end]

        batch_tensors = []
        batch_names = []

        for img_path in batch_paths:
            try:
                img = Image.open(img_path).convert("RGB")
                tensor = preprocess(img).unsqueeze(0)
                batch_tensors.append(tensor)
                batch_names.append(img_path.stem)
            except Exception as e:
                logger.warning("Skipping corrupt/unreadable image %s: %s", img_path.name, e)
                skipped_count += 1
                continue

        if not batch_tensors:
            processed_count += len(batch_paths)
            _report_progress(processed_count, total_images, start_time)
            continue

        # Stack batch and compute embeddings
        batch_input = torch.cat(batch_tensors, dim=0).to(device)

        with torch.no_grad():
            features = model.encode_image(batch_input)

        # Convert to numpy and L2-normalize
        features_np = features.cpu().numpy().astype(np.float32)
        norms = np.linalg.norm(features_np, axis=1, keepdims=True)
        # Avoid division by zero
        norms = np.maximum(norms, 1e-8)
        features_np = features_np / norms

        embeddings_list.append(features_np)
        card_index.extend(batch_names)

        processed_count += len(batch_paths)
        _report_progress(processed_count, total_images, start_time)

    # --- Check if any valid images were processed ---
    if not embeddings_list:
        logger.error(
            "No valid images could be processed (all %d images were corrupt/unreadable)",
            total_images,
        )
        sys.exit(1)

    # --- Save outputs ---
    output_dir.mkdir(parents=True, exist_ok=True)

    embeddings_matrix = np.concatenate(embeddings_list, axis=0)
    embeddings_path = output_dir / "embeddings.npy"
    card_index_path = output_dir / "card_index.json"

    np.save(str(embeddings_path), embeddings_matrix)
    with open(card_index_path, "w", encoding="utf-8") as f:
        json.dump(card_index, f)

    elapsed = time.time() - start_time
    logger.info(
        "Done! Generated %d embeddings (shape: %s) in %.1fs. Skipped %d corrupt files.",
        len(card_index),
        embeddings_matrix.shape,
        elapsed,
        skipped_count,
    )
    logger.info("Saved: %s", embeddings_path)
    logger.info("Saved: %s", card_index_path)


def _report_progress(processed: int, total: int, start_time: float) -> None:
    """Report progress after each batch with ETA."""
    elapsed = time.time() - start_time
    if processed > 0 and elapsed > 0:
        rate = processed / elapsed
        remaining = total - processed
        eta_seconds = remaining / rate if rate > 0 else 0
        eta_min = eta_seconds / 60
        logger.info(
            "Progress: %d/%d images (%.1f%%) - ETA: %.1f min",
            processed,
            total,
            (processed / total) * 100,
            eta_min,
        )
    else:
        logger.info("Progress: %d/%d images", processed, total)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate CLIP embeddings for card images."
    )
    parser.add_argument(
        "--images-dir",
        type=Path,
        required=True,
        help="Path to the card images directory.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Path where embeddings.npy and card_index.json are saved.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="ViT-B-32",
        help="CLIP model variant name (default: ViT-B-32).",
    )
    parser.add_argument(
        "--pretrained",
        type=str,
        default="openai",
        help="Pretrained weights source (default: openai).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Batch size for processing (1-256, default: 32).",
    )
    parser.add_argument(
        "--device",
        type=str,
        default="cpu",
        help="Device for inference: 'cpu' or 'cuda' (default: cpu).",
    )

    args = parser.parse_args()

    generate_embeddings(
        images_dir=args.images_dir,
        output_dir=args.output_dir,
        model_name=args.model,
        pretrained=args.pretrained,
        batch_size=args.batch_size,
        device=args.device,
    )
