"""
Build a "camera-like" companion embedding index.

Each reference card image is degraded the way a webcam sees a card on the
table (downscaled to ~200 px, blurred, JPEG-compressed) and embedded with the
same CLIP model. The result is saved row-aligned with card_index.json so the
classifier can compare a crop against both the clean and the low-res
reference and keep the better score.

Usage:
    python scripts/build_lowres_index.py [--long-side 200] [--device cpu]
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

from swu_config import (  # noqa: E402
    CARD_INDEX_PATH,
    CLIP_MODEL_NAME,
    CLIP_PRETRAINED,
    DEVICE,
    IMAGES_DIR,
    LOWRES_EMBEDDINGS_PATH,
)

logger = logging.getLogger("build_lowres_index")


def degrade(image_bgr: np.ndarray, long_side: int = 200) -> np.ndarray:
    """Simulate a card seen by a webcam from above the table."""
    h, w = image_bgr.shape[:2]
    scale = long_side / max(h, w)
    small = cv2.resize(image_bgr, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 0.8)
    ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 75])
    small = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--long-side", type=int, default=200)
    ap.add_argument("--device", default=DEVICE)
    ap.add_argument("--batch-size", type=int, default=32)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    import open_clip
    import torch
    from PIL import Image

    with open(CARD_INDEX_PATH, "r", encoding="utf-8") as f:
        card_ids = json.load(f)

    model, _, preprocess = open_clip.create_model_and_transforms(
        CLIP_MODEL_NAME, pretrained=CLIP_PRETRAINED, device=args.device
    )
    model.eval()

    images_dir = Path(IMAGES_DIR)
    rows = []
    start = time.time()
    for b in range(0, len(card_ids), args.batch_size):
        batch_ids = card_ids[b:b + args.batch_size]
        tensors = []
        for cid in batch_ids:
            img = cv2.imread(str(images_dir / f"{cid}.jpg"), cv2.IMREAD_COLOR)
            if img is None:
                img = np.zeros((1000, 716, 3), np.uint8)  # keep rows aligned; scores ~0
            low = degrade(img, args.long_side)
            tensors.append(preprocess(Image.fromarray(cv2.cvtColor(low, cv2.COLOR_BGR2RGB))))
        with torch.no_grad():
            feats = model.encode_image(torch.stack(tensors).to(args.device)).cpu().numpy().astype(np.float32)
        feats /= np.maximum(np.linalg.norm(feats, axis=1, keepdims=True), 1e-8)
        rows.append(feats)
        done = b + len(batch_ids)
        if done % 640 < args.batch_size or done == len(card_ids):
            eta = (time.time() - start) / done * (len(card_ids) - done) / 60
            logger.info("%d/%d (ETA %.1f min)", done, len(card_ids), eta)

    matrix = np.concatenate(rows, axis=0)
    np.save(LOWRES_EMBEDDINGS_PATH, matrix)
    logger.info("Saved %s %s", LOWRES_EMBEDDINGS_PATH, matrix.shape)
    return 0


if __name__ == "__main__":
    sys.exit(main())
