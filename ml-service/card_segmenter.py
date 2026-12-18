"""Find the card under a click with FastSAM (segment-anything, no training needed).

The user can click anywhere on a card lying on a busy playmat. FastSAM segments
the region around the click into objects; we keep the masks that contain the
click and look like a card (card aspect ratio in any orientation, rectangular,
plausible size), and return their 4 corners so the card can be
perspective-corrected (camera tilt) before identification.
"""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np

from swu_config import DEVICE, FASTSAM_IMGSZ, FASTSAM_WEIGHTS

logger = logging.getLogger(__name__)

# Aspect (short/long side) accepted for a segmented card. Wider than the
# detector's range because camera tilt distorts the apparent proportions.
ASPECT_MIN, ASPECT_MAX = 0.55, 0.90
# Mask area / minimum-area-rectangle area: cards are (rounded) rectangles.
MIN_FILL = 0.80
# First pass segments a window of +-ROI_HALF * frame height around the click
# (small cards keep more pixels at the model's input size). If no card is found
# there, a second pass segments the whole frame, for a camera close to the
# table where a card fills most of the image.
ROI_HALF = 0.45
# Long side (px) of the image handed to FastSAM.
SEGMENT_MAX_SIDE = 800
# A card's long side is at most this fraction of the frame height (pass 1)...
MAX_CARD_HEIGHT = 0.45
# ...or of the frame's larger side in the whole-frame pass (close camera).
MAX_CARD_HEIGHT_CLOSE = 1.0
# ...and at least this fraction of the frame area.
MIN_CARD_AREA = 0.004


def mask_to_quad(polygon: np.ndarray) -> np.ndarray:
    """4 corners of a card-shaped polygon.

    Tries to approximate the convex hull with 4 points (keeps the trapezoid of
    a tilted camera, so the warp undoes the perspective); falls back to the
    minimum-area rotated rectangle.
    """
    hull = cv2.convexHull(polygon.astype(np.float32))
    peri = cv2.arcLength(hull, True)
    for eps in (0.01, 0.02, 0.03, 0.05, 0.08):
        approx = cv2.approxPolyDP(hull, eps * peri, True)
        if len(approx) == 4:
            return approx.reshape(4, 2).astype(np.float32)
    return cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float32)


def card_candidates(polygons, x: float, y: float, frame_w: int, frame_h: int, close: bool = False) -> list[dict]:
    """Filter segmentation polygons (frame coordinates) down to card outlines at (x, y).

    ``close`` allows cards up to the whole frame (camera close to the table).
    Returns detections sorted largest first (the whole card before inner
    regions such as the artwork box), each with "bbox", "quad" and "fill".
    """
    max_side = MAX_CARD_HEIGHT_CLOSE * max(frame_h, frame_w) if close else MAX_CARD_HEIGHT * frame_h
    # Never accept (almost) the whole frame: that is the table, not a card.
    max_area = min(max_side * max_side * ASPECT_MAX, 0.85 * frame_w * frame_h)
    min_area = MIN_CARD_AREA * frame_w * frame_h

    found = []
    for poly in polygons:
        poly = np.asarray(poly, dtype=np.float32)
        if poly.ndim != 2 or len(poly) < 4:
            continue
        if cv2.pointPolygonTest(poly.reshape(-1, 1, 2), (float(x), float(y)), False) < 0:
            continue
        area = cv2.contourArea(poly)
        if not (min_area <= area <= max_area):
            continue
        (rw, rh) = cv2.minAreaRect(poly)[1]
        if rw <= 0 or rh <= 0:
            continue
        short, long_ = sorted((rw, rh))
        fill = area / (rw * rh)
        if long_ > max_side or not (ASPECT_MIN <= short / long_ <= ASPECT_MAX) or fill < MIN_FILL:
            continue
        quad = mask_to_quad(poly)
        found.append((area, fill, quad))

    found.sort(key=lambda f: -f[0])
    # A card never lies inside another card: a smaller card-shaped region inside
    # a kept one is part of it (artwork box, text box). Matching the artwork box
    # alone confuses a leader's unit side with its landscape front.
    kept = []
    for area, fill, quad in found:
        centre = (float(quad[:, 0].mean()), float(quad[:, 1].mean()))
        if any(cv2.pointPolygonTest(k.reshape(-1, 1, 2), centre, False) >= 0 for _, _, k in kept):
            continue
        kept.append((area, fill, quad))
    found = kept
    return [
        {
            "bbox": [float(q[:, 0].min()), float(q[:, 1].min()), float(q[:, 0].max()), float(q[:, 1].max())],
            "confidence": round(float(fill), 3),
            "class_name": "card_segment",
            "quad": q.tolist(),
        }
        for _, fill, q in found
    ]


def _touches_window(bbox, window, frame_w: int, frame_h: int, margin: float = 3.0) -> bool:
    """True if bbox reaches a window edge that is not also the frame edge."""
    x1, y1, x2, y2 = bbox
    wx1, wy1, wx2, wy2 = window
    return (
        (wx1 > 0 and x1 <= wx1 + margin)
        or (wy1 > 0 and y1 <= wy1 + margin)
        or (wx2 < frame_w and x2 >= wx2 - margin)
        or (wy2 < frame_h and y2 >= wy2 - margin)
    )


class CardSegmenter:
    """FastSAM wrapper that returns card outlines under a click."""

    def __init__(self, weights: str = FASTSAM_WEIGHTS, imgsz: int = FASTSAM_IMGSZ, device: str = DEVICE):
        if not Path(weights).exists():
            raise FileNotFoundError(
                f"FastSAM weights not found at {weights}. Download with: "
                "python -c \"from ultralytics import FastSAM; FastSAM('FastSAM-s.pt')\" "
                "and move FastSAM-s.pt to ml-service/models/."
            )
        from ultralytics import FastSAM

        self.model = FastSAM(weights)
        self.imgsz = imgsz
        self.device = device
        logger.info("FastSAM card segmenter loaded (%s, imgsz=%d)", weights, imgsz)

    def find_cards_at(self, image: np.ndarray, x: int, y: int, max_results: int = 3) -> list[dict]:
        """Card outlines containing (x, y), largest first, in frame coordinates."""
        if image is None or image.size == 0:
            return []
        h, w = image.shape[:2]
        if not (0 <= x < w and 0 <= y < h):
            return []

        # Pass 1: a window around the click (faster, small cards keep detail).
        half = int(h * ROI_HALF)
        rx1, ry1 = max(0, x - half), max(0, y - half)
        rx2, ry2 = min(w, x + half), min(h, y + half)
        found = self._segment(image, (rx1, ry1, rx2, ry2), x, y)
        # Only trust pass 1 if the card does not touch the window edge (a card
        # bigger than the window gets clipped into a wrong shape).
        found = [d for d in found if not _touches_window(d["bbox"], (rx1, ry1, rx2, ry2), w, h)]
        if not found:
            # Pass 2: whole frame, big cards allowed (camera close to the table).
            found = self._segment(image, (0, 0, w, h), x, y, close=True)
        return found[:max_results]

    def _segment(self, image: np.ndarray, window, x: int, y: int, close: bool = False) -> list[dict]:
        rx1, ry1, rx2, ry2 = window
        roi = image[ry1:ry2, rx1:rx2]
        # The model sees imgsz px anyway; full-res masks (retina_masks) on a
        # 2560px frame only cost time. Segment a smaller copy, scale back.
        scale = min(1.0, SEGMENT_MAX_SIDE / max(roi.shape[:2]))
        if scale < 1.0:
            roi = cv2.resize(
                roi,
                (max(1, int(roi.shape[1] * scale)), max(1, int(roi.shape[0] * scale))),
                interpolation=cv2.INTER_AREA,
            )
        try:
            result = self.model(
                roi,
                imgsz=self.imgsz,
                conf=0.25,
                iou=0.7,
                retina_masks=True,
                verbose=False,
                device=self.device,
            )[0]
        except Exception as e:
            logger.warning("FastSAM segmentation failed: %s", e)
            return []
        if result.masks is None:
            return []
        h, w = image.shape[:2]
        polygons = [np.asarray(p, dtype=np.float32) / scale + [rx1, ry1] for p in result.masks.xy if len(p) >= 4]
        return card_candidates(polygons, x, y, w, h, close=close)


def load_segmenter() -> CardSegmenter | None:
    """CardSegmenter, or None if FastSAM/weights are unavailable."""
    try:
        return CardSegmenter()
    except Exception as e:
        logger.warning("Card segmenter unavailable (%s); using classic outline search.", e)
        return None
