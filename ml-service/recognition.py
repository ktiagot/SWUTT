"""Identify the card under a click in a webcam frame.

Pipeline (see README):
  1. Find the card's outline under the click: FastSAM segmenter first, then
     OpenCV contours (find_card_at), then whole-frame contour detections.
  2. Perspective-correct each outline into a flat card crop.
  3. Classify each crop by artwork (CLIP + SIFT verification, classify_swu).
  4. Keep the crop whose best match is strongest.

Without the segmenter, windows of several sizes around the click are also
tried (cards whose outline cannot be found). With it, "no outline under the
click" means the click missed the card: the result is "not recognised".

Dependencies are passed in explicitly, so this module has no global state.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

from preprocess import normalize_card_crop, warp_detected_quad

logger = logging.getLogger(__name__)

Detection = dict[str, Any]
Match = dict[str, Any]
Crop = tuple[np.ndarray, Detection]

# A perspective-corrected outline is a much cleaner crop than a blind window,
# so it wins unless a window matches clearly better.
OUTLINE_BONUS = 0.03
# An outline matching this well is accepted without trying the other crops.
OUTLINE_ACCEPT = 0.85
# Card short/long side ratio used for blind windows.
CARD_ASPECT = 0.716
# At most this many outlines under the click are classified.
MAX_OUTLINES = 4


def click_inside(bbox: Sequence[float], x: float, y: float) -> bool:
    x1, y1, x2, y2 = bbox
    return x1 <= x <= x2 and y1 <= y <= y2


def click_inside_quad(quad: Sequence[Sequence[float]] | None, x: float, y: float, margin_px: float = 4.0) -> bool:
    """True when there is no outline, or the click lies inside it.

    A tilted neighbour's bounding box can cover a click that misses the card;
    its real outline does not.
    """
    if not quad or len(quad) < 3:
        return True
    poly = np.asarray(quad, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(poly, (float(x), float(y)), True) >= -margin_px


def _as_detections(found: Any) -> list[Detection]:
    return [d for d in (found if isinstance(found, list) else []) if isinstance(d, dict) and "bbox" in d]


@dataclass
class CardRecognizer:
    """Finds and identifies the clicked card.

    classifier: classify_swu.SWUCardClassifier (or anything with classify(crop, top_n))
    detector:   detect_swu.SWUCardDetector, optional (contour outlines)
    segmenter:  card_segmenter.CardSegmenter, optional (FastSAM outlines)
    """

    classifier: Any
    detector: Any = None
    segmenter: Any = None
    top_n: int = 5
    multi_scale_ratios: Sequence[float] = field(default_factory=lambda: (0.12, 0.18, 0.25, 0.35, 0.5, 0.7))
    # With SIFT verification on, a best match that SIFT did not confirm is
    # reported only when CLIP alone is at least this sure; below it the click
    # is "not recognised" (on webcam crops such guesses are almost always a
    # different card). 0 = always report CLIP's best guess.
    unverified_min_confidence: float = 0.0

    def _outlines_at(self, image: np.ndarray, x: int, y: int) -> tuple[list[Detection], bool]:
        """Card outlines around the click, and whether the segmenter found one."""
        finders: list[tuple[str, Callable[[], Any]]] = []
        if self.segmenter is not None:
            finders.append(("segmenter", lambda: self.segmenter.find_cards_at(image, x, y)))
        if self.detector is not None:
            finders.append(("contour", lambda: self.detector.find_card_at(image, x, y)))

        outlines: list[Detection] = []
        for name, finder in finders:
            try:
                found = _as_detections(finder())
            except Exception as e:  # a failing finder must not break recognition
                logger.warning("Card outline search (%s) failed: %s", name, e)
                continue
            outlines.extend(found)
            if name == "segmenter" and found:
                # The real card shape: skip the classic edge search and the
                # blind windows (a window larger than the card is what picks
                # up neighbouring cards and playmat).
                return outlines, True
        return outlines, False

    def candidate_crops(self, image: np.ndarray, detections: Sequence[Detection], x: int, y: int) -> list[Crop]:
        """Possible crops of the clicked card, most specific first.

        detections: whole-frame card detections (e.g. detector.detect(image)).
        """
        h, w = image.shape[:2]
        outlines, segmented = self._outlines_at(image, x, y)

        containing = [
            d
            for d in outlines + _as_detections(list(detections or []))
            if click_inside(d["bbox"], x, y) and click_inside_quad(d.get("quad"), x, y)
        ]
        candidates: list[Crop] = []
        for det in containing[:MAX_OUTLINES]:
            if det.get("quad"):
                crop = warp_detected_quad(image, det["quad"])
            else:
                x1, y1, x2, y2 = [int(c) for c in det["bbox"]]
                crop = normalize_card_crop(image[max(0, y1) : y2, max(0, x1) : x2])
            if crop is not None and crop.size:
                candidates.append((crop, det))

        if self.segmenter is not None or segmented or not (0 <= x < w and 0 <= y < h):
            return candidates

        # No segmenter: fall back to the nearest detection and blind windows.
        if detections and not containing:
            closest = min(
                _as_detections(list(detections)),
                key=lambda d: (
                    ((d["bbox"][0] + d["bbox"][2]) / 2 - x) ** 2 + ((d["bbox"][1] + d["bbox"][3]) / 2 - y) ** 2
                ),
                default=None,
            )
            if closest is not None:
                x1, y1, x2, y2 = [int(c) for c in closest["bbox"]]
                crop = image[max(0, y1) : y2, max(0, x1) : x2]
                if crop.size:
                    candidates.append((normalize_card_crop(crop), closest))

        for scale in self.multi_scale_ratios:
            card_long = int(h * scale)
            card_short = int(card_long * CARD_ASPECT)
            for crop_w, crop_h in ((card_short, card_long), (card_long, card_short)):
                cx1, cy1 = max(0, x - crop_w // 2), max(0, y - crop_h // 2)
                cx2, cy2 = min(w, cx1 + crop_w), min(h, cy1 + crop_h)
                crop = image[cy1:cy2, cx1:cx2]
                if crop.size == 0 or min(crop.shape[:2]) < 16:
                    continue
                det = {
                    "bbox": [float(cx1), float(cy1), float(cx2), float(cy2)],
                    "confidence": 0.0,
                    "class_name": "card_window",
                }
                candidates.append((crop, det))
        return candidates

    def identify(
        self,
        image: np.ndarray,
        x: int,
        y: int,
        detections: Sequence[Detection] = (),
        trace: list | None = None,
    ) -> tuple[list[Match], Detection] | None:
        """(matches, detection) of the best crop, or None when nothing matched.

        When ``trace`` is a list, every (crop, detection, matches) tried is appended.
        """
        best = None
        best_score = -1.0
        for crop, det in self.candidate_crops(image, detections, x, y):
            matches = self.classifier.classify(crop, top_n=self.top_n)
            if trace is not None:
                trace.append((crop, det, matches or []))
            if not matches:
                continue
            score = matches[0]["confidence"] + (OUTLINE_BONUS if det.get("quad") else 0.0)
            if score > best_score:
                best_score = score
                best = (matches, det)
            if det.get("quad") and matches[0]["confidence"] >= OUTLINE_ACCEPT:
                break
        if best is not None and self.unverified_min_confidence > 0:
            top = best[0][0]
            if not top.get("verified") and top["confidence"] < self.unverified_min_confidence:
                logger.info(
                    "Rejected unconfirmed match %s (confidence %.3f < %.2f)",
                    top.get("card_id"),
                    top["confidence"],
                    self.unverified_min_confidence,
                )
                return None
        return best


def build_classify_response(matches: list[Match], detection: Detection, processing_time_ms: float = 0.0) -> dict:
    """/classify response. ``detected_card_id`` is None when nothing was recognised."""
    bbox = detection["bbox"]
    response = {
        "detected_card_id": None,
        "detection_confidence": detection.get("confidence", 0.0),
        "classification_confidence": 0.0,
        "top_matches": [],
        "bbox": {"x1": bbox[0], "y1": bbox[1], "x2": bbox[2], "y2": bbox[3]},
        "processing_time_ms": round(processing_time_ms, 2),
        "method": "artwork",
    }
    if not matches:
        return response

    top = matches[0]
    response.update(
        {
            "detected_card_id": top["card_id"],
            "classification_confidence": top["confidence"],
            "top_matches": [
                {
                    "card_id": m["card_id"],
                    "confidence": m["confidence"],
                    "rank": m["rank"],
                    "meets_threshold": m["meets_threshold"],
                    "card_data": m.get("card_data", {}),
                    "canonical_id": m.get("canonical_id", m["card_id"]),
                    "side": m.get("side", "front"),
                }
                for m in matches
            ],
            # Side that was scanned: "back" = leader unit side.
            "detected_side": top.get("side", "front"),
            "quad": detection.get("quad"),
            # "artwork_verified": confirmed by SIFT feature matching.
            "method": "artwork_verified" if top.get("verified") else "artwork",
        }
    )
    return response


NO_DETECTION: Detection = {"bbox": [0, 0, 0, 0], "confidence": 0.0}
