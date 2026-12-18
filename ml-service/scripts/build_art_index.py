"""
Build the artwork-region companion index (data/embeddings_art.npy).

Each reference card image is cropped to its artwork window (card_regions.py)
and embedded with the same CLIP model as the classifier. Rows are aligned with
card_index.json. Restart the ml-service afterwards.

Usage:
    python scripts/build_art_index.py [--batch-size 32]
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from card_regions import art_region  # noqa: E402
from swu_config import ART_EMBEDDINGS_PATH, CARD_INDEX_PATH, CLIP_MODEL_NAME, CLIP_PRETRAINED, DEVICE, IMAGES_DIR  # noqa: E402

logger = logging.getLogger("build_art_index")


def build(card_ids, images_dir: Path, model, preprocess, device="cpu", batch_size=32) -> np.ndarray:
    import torch
    from PIL import Image

    rows, start = [], time.time()
    for b in range(0, len(card_ids), batch_size):
        tensors = []
        for cid in card_ids[b : b + batch_size]:
            img = cv2.imread(str(images_dir / f"{cid}.jpg"), cv2.IMREAD_COLOR)
            if img is None:
                img = np.zeros((1000, 716, 3), np.uint8)  # keep rows aligned; scores ~0
            crop = art_region(img)
            tensors.append(preprocess(Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))))
        with torch.no_grad():
            feats = model.encode_image(torch.stack(tensors).to(device)).cpu().numpy().astype(np.float32)
        feats /= np.maximum(np.linalg.norm(feats, axis=1, keepdims=True), 1e-8)
        rows.append(feats)
        done = min(b + batch_size, len(card_ids))
        if done % 640 < batch_size or done == len(card_ids):
            eta = (time.time() - start) / done * (len(card_ids) - done) / 60
            logger.info("%d/%d (ETA %.1f min)", done, len(card_ids), eta)
    return np.concatenate(rows, axis=0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default=DEVICE)
    ap.add_argument("--batch-size", type=int, default=32)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    import open_clip

    with open(CARD_INDEX_PATH, encoding="utf-8") as f:
        card_ids = json.load(f)
    model, _, preprocess = open_clip.create_model_and_transforms(
        CLIP_MODEL_NAME, pretrained=CLIP_PRETRAINED, device=args.device
    )
    model.eval()
    matrix = build(card_ids, Path(IMAGES_DIR), model, preprocess, args.device, args.batch_size)
    np.save(ART_EMBEDDINGS_PATH, matrix)
    logger.info("Saved %s %s", ART_EMBEDDINGS_PATH, matrix.shape)
    return 0


if __name__ == "__main__":
    sys.exit(main())
