"""Model-free card outline detection (OpenCV contours).

Used as a fallback when the FastSAM segmenter is unavailable or finds nothing,
and by the /detect endpoints. Cards are found as rectangular contours with a
card aspect ratio in either orientation (portrait units, landscape leaders and
bases, exhausted units turned sideways).
"""

import cv2
import numpy as np

from swu_config import (
    CARD_ASPECT_RATIO_MAX,
    CARD_ASPECT_RATIO_MIN,
    MAX_CARDS_PER_FRAME,
    MIN_CARD_FRAME_AREA_RATIO,
)

# A card's long side is at most this fraction of the frame height.
MAX_CARD_HEIGHT = 0.45
# Contour area / rotated-rectangle area: cards are (rounded) rectangles.
MIN_FILL = 0.80


class SWUCardDetector:
    """Find card-shaped outlines in a frame."""

    def detect(self, image: np.ndarray, max_det: int = MAX_CARDS_PER_FRAME) -> list[dict]:
        """Card outlines in the whole frame, largest first, at most max_det."""
        return self.detect_by_contour(image)[:max_det]

    def detect_by_contour(self, image: np.ndarray) -> list[dict]:
        """Large convex quadrilateral contours with a card aspect ratio.

        Returns detections (largest first) with "bbox", an area-based
        "confidence", "class_name" and the 4 "quad" corners for perspective
        correction.
        """
        if image is None or image.size == 0:
            return []

        h, w = image.shape[:2]
        frame_area = float(h * w)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(gray, 50, 150)
        edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        detections = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < frame_area * MIN_CARD_FRAME_AREA_RATIO:
                continue
            peri = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
            if len(approx) != 4 or not cv2.isContourConvex(approx):
                continue
            x, y, bw, bh = cv2.boundingRect(approx)
            bbox = [float(x), float(y), float(x + bw), float(y + bh)]
            if not self.is_card_shaped(bbox):
                continue
            detections.append(
                {
                    "bbox": bbox,
                    # Area-normalised pseudo-confidence so larger cards rank higher.
                    "confidence": round(min(area / frame_area, 1.0), 4),
                    "class_name": "card_contour",
                    "quad": approx.reshape(4, 2).astype(float).tolist(),
                }
            )

        detections.sort(key=lambda d: d["confidence"], reverse=True)
        return detections

    def find_card_at(self, image: np.ndarray, x: int, y: int, max_results: int = 3) -> list[dict]:
        """Card outlines that contain the point (x, y).

        Searches a window around the click for contours at any nesting level
        (cards lie *inside* the playmat, so outermost contours alone miss
        them). A contour qualifies if its minimum-area rotated rectangle
        contains the click, has a card aspect ratio, a plausible size and is
        filled well by the contour.

        Returns detections (largest first) with a 4-point "quad" in frame
        coordinates.
        """
        if image is None or image.size == 0:
            return []
        h, w = image.shape[:2]
        if not (0 <= x < w and 0 <= y < h):
            return []

        half = int(h * MAX_CARD_HEIGHT)
        rx1, ry1 = max(0, x - half), max(0, y - half)
        rx2, ry2 = min(w, x + half), min(h, y + half)
        roi = image[ry1:ry2, rx1:rx2]
        px, py = float(x - rx1), float(y - ry1)

        min_area = MIN_CARD_FRAME_AREA_RATIO * w * h
        max_area = (h * MAX_CARD_HEIGHT) * (h * MAX_CARD_HEIGHT * 0.8)

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        edge_maps = [
            cv2.dilate(cv2.Canny(gray, lo, hi), np.ones((3, 3), np.uint8), iterations=1)
            for lo, hi in ((50, 150), (20, 70))
        ]

        found = []
        for edges in edge_maps:
            contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                area = cv2.contourArea(contour)
                if area < min_area or area > max_area:
                    continue
                rect = cv2.minAreaRect(contour)
                rw, rh = rect[1]
                if rw <= 0 or rh <= 0:
                    continue
                short, long_ = sorted((rw, rh))
                if not (CARD_ASPECT_RATIO_MIN <= short / long_ <= CARD_ASPECT_RATIO_MAX):
                    continue
                if area / (rw * rh) < MIN_FILL:
                    continue
                box = cv2.boxPoints(rect)
                if cv2.pointPolygonTest(box.reshape(-1, 1, 2).astype(np.float32), (px, py), False) < 0:
                    continue
                box[:, 0] += rx1
                box[:, 1] += ry1
                found.append((rw * rh, box))

        # Drop near-identical rectangles (several edge maps / contour levels).
        found.sort(key=lambda f: -f[0])
        results = []
        for area, box in found:
            centre = box.mean(axis=0)
            if any(abs(area - a) / a < 0.15 and np.linalg.norm(centre - c) < 0.1 * np.sqrt(a) for a, c, _ in results):
                continue
            results.append((area, centre, box))
            if len(results) >= max_results:
                break

        return [
            {
                "bbox": [float(b[:, 0].min()), float(b[:, 1].min()), float(b[:, 0].max()), float(b[:, 1].max())],
                "confidence": 1.0,
                "class_name": "card_outline",
                "quad": b.tolist(),
            }
            for _, _, b in results
        ]

    @classmethod
    def is_card_shaped(cls, bbox: list[float]) -> bool:
        """Card-like aspect ratio in either orientation."""
        x1, y1, x2, y2 = bbox
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0:
            return False
        return cls.passes_aspect_ratio_filter([0, 0, min(w, h), max(w, h)])

    @staticmethod
    def passes_aspect_ratio_filter(
        bbox: list[float],
        min_ratio: float = CARD_ASPECT_RATIO_MIN,
        max_ratio: float = CARD_ASPECT_RATIO_MAX,
    ) -> bool:
        """True if width/height of [x1, y1, x2, y2] is within [min_ratio, max_ratio]."""
        x1, y1, x2, y2 = bbox
        width, height = x2 - x1, y2 - y1
        if height <= 0:
            return False
        return min_ratio <= width / height <= max_ratio
