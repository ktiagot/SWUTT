"""Card crop pre-processing for the SWU recognition pipeline.

Improves recognition quality by normalizing a raw bounding-box crop into a
canonical, deskewed card image before it is fed to CLIP and SIFT.

The main entry point is `normalize_card_crop`, which attempts to locate the
card's rectangular contour inside the crop and apply a perspective warp so the
card fills the frame upright. When no reliable quadrilateral is found it falls
back to the original crop, so the pipeline degrades gracefully.
"""

from __future__ import annotations

import logging

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# SWU cards are 63mm x 88mm -> width/height aspect ratio ~0.716.
SWU_CARD_ASPECT_RATIO = 0.716

# Canonical output height (px) for the normalized card. Width derives from the
# aspect ratio. CLIP downsamples to 224 on its own; the larger canvas keeps
# detail for SIFT feature matching.
CANONICAL_HEIGHT = 448
CANONICAL_WIDTH = int(round(CANONICAL_HEIGHT * SWU_CARD_ASPECT_RATIO))

# A detected quadrilateral must cover at least this fraction of the crop area to
# be trusted as the card outline (guards against tiny spurious contours).
MIN_CONTOUR_AREA_RATIO = 0.25


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 points as [top-left, top-right, bottom-right, bottom-left]."""
    pts = pts.reshape(4, 2).astype(np.float32)
    ordered = np.zeros((4, 2), dtype=np.float32)

    s = pts.sum(axis=1)
    ordered[0] = pts[np.argmin(s)]  # top-left has smallest x+y
    ordered[2] = pts[np.argmax(s)]  # bottom-right has largest x+y

    diff = np.diff(pts, axis=1).flatten()
    ordered[1] = pts[np.argmin(diff)]  # top-right has smallest y-x
    ordered[3] = pts[np.argmax(diff)]  # bottom-left has largest y-x

    return ordered


def find_card_quad(image: np.ndarray) -> np.ndarray | None:
    """Find the card's 4-corner contour in the image.

    Args:
        image: BGR image array (a crop expected to contain a single card).

    Returns:
        A (4, 2) float32 array of ordered corner points, or None if no
        sufficiently large quadrilateral contour is found.
    """
    if image is None or image.size == 0:
        return None

    h, w = image.shape[:2]
    if h < 20 or w < 20:
        return None

    crop_area = float(h * w)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 50, 150)
    # Dilate to close small gaps along the card border.
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    # Largest contours first; the card border is usually the biggest.
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]

    for contour in contours:
        area = cv2.contourArea(contour)
        if area < crop_area * MIN_CONTOUR_AREA_RATIO:
            continue

        peri = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.02 * peri, True)

        if len(approx) == 4 and cv2.isContourConvex(approx):
            return _order_quad_points(approx)

    return None


def warp_card(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Perspective-correct the quad into a flat card image.

    Keeps the card's orientation: a portrait quad becomes a portrait card, a
    landscape quad (leader, base, exhausted unit) a landscape one. The
    classifier handles rotation by comparing all orientations.

    Args:
        image: Source BGR image.
        quad: (4, 2) ordered corner points [TL, TR, BR, BL].

    Returns:
        The deskewed card image at canonical dimensions.
    """
    quad = np.asarray(quad, dtype=np.float32)
    tl, tr, br, bl = quad
    width = (np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)) / 2
    height = (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2

    out_w, out_h = (CANONICAL_WIDTH, CANONICAL_HEIGHT) if height >= width else (CANONICAL_HEIGHT, CANONICAL_WIDTH)
    dst = np.array(
        [[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(quad, dst)
    return cv2.warpPerspective(image, matrix, (out_w, out_h))


def warp_detected_quad(image: np.ndarray, points) -> np.ndarray:
    """Warp a detector-provided quad (any point order) to a flat card."""
    return warp_card(image, _order_quad_points(np.asarray(points, dtype=np.float32)))


def stretch_contrast(image: np.ndarray, low_pct: float = 2.0, high_pct: float = 98.0) -> np.ndarray:
    """Stretch each colour channel between its low/high percentiles to 0..255.

    Undoes washed-out webcam exposure and foil glare before CLIP: on real
    clicks of a Hyperspace Foil card it moved the right card from ~500th to
    ~20-90th in CLIP's ranking.
    """
    out = np.empty_like(image)
    for ch in range(image.shape[2]):
        channel = image[..., ch].astype(np.float32)
        lo, hi = np.percentile(channel, (low_pct, high_pct))
        out[..., ch] = np.clip((channel - lo) * 255.0 / max(hi - lo, 1.0), 0, 255).astype(np.uint8)
    return out


def normalize_card_crop(crop: np.ndarray) -> np.ndarray:
    """Normalize a raw card crop into a flat, deskewed card image.

    Detects the card's rectangular contour and applies a perspective warp.
    Falls back to the original crop when no reliable quadrilateral is found.
    Orientation is preserved; the classifier tries all rotations.

    Args:
        crop: BGR image array of the detected card region.

    Returns:
        A normalized BGR image suitable for CLIP embedding and SIFT. Never
        raises on bad input; returns the input unchanged if it cannot help.
    """
    if crop is None or not isinstance(crop, np.ndarray) or crop.size == 0:
        return crop

    try:
        quad = find_card_quad(crop)
        if quad is not None:
            return warp_card(crop, quad)
    except Exception as e:  # pragma: no cover - defensive
        logger.debug("Card normalization failed, using raw crop: %s", e)

    return crop
