"""
SWU Card Detection using YOLOv5s COCO + Aspect Ratio Heuristics.

This module detects card-shaped regions in images using pre-trained YOLOv5s COCO
weights. Since COCO doesn't have a "card" class, we filter generic rectangular
object detections by aspect ratio to identify card-like regions.
"""

from typing import Dict, List

import cv2
import numpy as np
import torch

from swu_config import (
    CARD_ASPECT_RATIO_MAX,
    CARD_ASPECT_RATIO_MIN,
    DEVICE,
    IOU_THRESHOLD,
    MAX_CARDS_PER_FRAME,
    MIN_CARD_FRAME_AREA_RATIO,
    YOLO_CONFIDENCE,
)


class SWUCardDetector:
    """Detect card-shaped regions using YOLOv5s COCO + aspect ratio filtering."""

    # COCO classes likely to overlap with card shapes
    CANDIDATE_CLASSES = [
        "book", "cell phone", "laptop", "tv", "remote",
        "mouse", "keyboard", "clock"
    ]

    def __init__(
        self,
        conf_thres: float = YOLO_CONFIDENCE,
        iou_thres: float = IOU_THRESHOLD,
        device: str = DEVICE,
    ):
        """
        Initialize the SWU card detector with YOLOv5s COCO weights.

        Args:
            conf_thres: Confidence threshold for YOLO detections.
            iou_thres: IOU threshold for non-maximum suppression.
            device: Device to run inference on ('cpu' or 'cuda').
        """
        self.device = device
        self.conf_thres = conf_thres
        self.iou_thres = iou_thres

        self.model = torch.hub.load(
            "ultralytics/yolov5", "yolov5s", pretrained=True
        )
        self.model.conf = conf_thres
        self.model.iou = iou_thres
        self.model.to(device)

    def detect(
        self,
        image: np.ndarray,
        max_det: int = MAX_CARDS_PER_FRAME,
    ) -> List[Dict]:
        """
        Run detection and filter by card aspect ratio heuristics.

        Steps:
        1. Run YOLOv5s inference on full image
        2. Filter detections to CANDIDATE_CLASSES (rectangular objects)
        3. Apply aspect ratio filter: 0.55 <= width/height <= 0.80
        4. Sort by confidence descending
        5. Truncate to max_det

        Args:
            image: Input image as a numpy array (HxWxC, BGR or RGB).
            max_det: Maximum number of detections to return.

        Returns:
            List of detection dicts with bbox, confidence, and class_name fields.
        """
        # Step 1: Run YOLOv5s inference
        results = self.model(image)

        # Parse results into a pandas DataFrame
        detections_df = results.pandas().xyxy[0]

        # Step 2: Filter detections to CANDIDATE_CLASSES
        candidate_detections = detections_df[
            detections_df["name"].isin(self.CANDIDATE_CLASSES)
        ]

        # Step 3: Apply aspect ratio filter
        filtered = []
        for _, row in candidate_detections.iterrows():
            bbox = [row["xmin"], row["ymin"], row["xmax"], row["ymax"]]
            if self.is_card_shaped(bbox):
                filtered.append({
                    "bbox": bbox,
                    "confidence": float(row["confidence"]),
                    "class_name": "card",
                })

        # Step 4: Sort by confidence descending
        filtered.sort(key=lambda d: d["confidence"], reverse=True)

        # Step 5: If YOLO found nothing, fall back to contour-based detection.
        # YOLOv5s is trained on COCO (no "card" class), so it often misses
        # cards entirely; contour analysis recovers clearly-bordered cards.
        if not filtered:
            filtered = self.detect_by_contour(image)

        # Step 6: Truncate to max_det
        return filtered[:max_det]

    def detect_by_contour(self, image: np.ndarray) -> List[Dict]:
        """Detect card-shaped regions via rectangular contour analysis.

        A model-free fallback: finds large convex quadrilateral contours whose
        aspect ratio matches a card. Used when the YOLO detector returns no
        candidates.

        Args:
            image: Input image as a numpy array (HxWxC, BGR).

        Returns:
            List of detection dicts with bbox, confidence, and class_name,
            sorted by area (largest first).
        """
        if image is None or image.size == 0:
            return []

        h, w = image.shape[:2]
        frame_area = float(h * w)
        if frame_area <= 0:
            return []

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(gray, 50, 150)
        edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)

        contours, _ = cv2.findContours(
            edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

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

            detections.append({
                "bbox": bbox,
                # Area-normalized pseudo-confidence so larger cards rank higher.
                "confidence": round(min(area / frame_area, 1.0), 4),
                "class_name": "card_contour",
                # Corner points (x, y) for perspective correction.
                "quad": approx.reshape(4, 2).astype(float).tolist(),
            })

        detections.sort(key=lambda d: d["confidence"], reverse=True)
        return detections

    def find_card_at(self, image: np.ndarray, x: int, y: int, max_results: int = 3) -> List[Dict]:
        """Find card outlines that contain the point (x, y).

        Searches a window around the click for contours of any nesting level
        (cards lie *inside* the playmat, so only looking at outermost contours
        misses them). A contour qualifies if its minimum-area rotated rectangle
        contains the click, has a card aspect ratio in either orientation, is
        a plausible card size and is filled well by the contour (rectangular).

        Returns detections (largest plausible first) with a 4-point "quad" in
        frame coordinates, ready for perspective correction.
        """
        if image is None or image.size == 0:
            return []
        h, w = image.shape[:2]
        if not (0 <= x < w and 0 <= y < h):
            return []

        # A card can be at most ~45% of the frame height (camera close to the mat).
        half = int(h * 0.45)
        rx1, ry1 = max(0, x - half), max(0, y - half)
        rx2, ry2 = min(w, x + half), min(h, y + half)
        roi = image[ry1:ry2, rx1:rx2]
        px, py = float(x - rx1), float(y - ry1)

        min_area = MIN_CARD_FRAME_AREA_RATIO * w * h
        max_area = (h * 0.45) * (h * 0.45 * 0.8)

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        edge_maps = []
        for lo, hi in ((50, 150), (20, 70)):
            e = cv2.Canny(gray, lo, hi)
            edge_maps.append(cv2.dilate(e, np.ones((3, 3), np.uint8), iterations=1))

        found = []
        for edges in edge_maps:
            contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                area = cv2.contourArea(contour)
                if area < min_area or area > max_area:
                    continue
                rect = cv2.minAreaRect(contour)
                (rw, rh) = rect[1]
                if rw <= 0 or rh <= 0:
                    continue
                short, long_ = sorted((rw, rh))
                if not (CARD_ASPECT_RATIO_MIN <= short / long_ <= CARD_ASPECT_RATIO_MAX):
                    continue
                if area / (rw * rh) < 0.80:  # not rectangular enough
                    continue
                box = cv2.boxPoints(rect)
                if cv2.pointPolygonTest(box.reshape(-1, 1, 2).astype(np.float32), (px, py), False) < 0:
                    continue
                box[:, 0] += rx1
                box[:, 1] += ry1
                found.append((rw * rh, box))

        # Deduplicate near-identical rectangles (several edge maps / contour levels).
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
    def is_card_shaped(cls, bbox: List[float]) -> bool:
        """Card-like aspect ratio in either orientation.

        Regular cards are portrait, leaders and bases are landscape, and units
        are turned sideways when exhausted.
        """
        x1, y1, x2, y2 = bbox
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0:
            return False
        return cls.passes_aspect_ratio_filter([0, 0, min(w, h), max(w, h)])

    @staticmethod
    def passes_aspect_ratio_filter(
        bbox: List[float],
        min_ratio: float = CARD_ASPECT_RATIO_MIN,
        max_ratio: float = CARD_ASPECT_RATIO_MAX,
    ) -> bool:
        """
        Check if bounding box has card-like aspect ratio.

        Args:
            bbox: Bounding box as [x1, y1, x2, y2].
            min_ratio: Minimum acceptable width/height ratio.
            max_ratio: Maximum acceptable width/height ratio.

        Returns:
            True if the bounding box aspect ratio is within the acceptable range.
        """
        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1
        if height <= 0:
            return False
        ratio = width / height
        return min_ratio <= ratio <= max_ratio
