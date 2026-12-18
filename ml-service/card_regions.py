"""Card regions used for matching.

The artwork tells cards apart; the frame (cost, power/HP, aspect icons, text
box) is shared by many cards and, blurred by a webcam, dominates a whole-card
embedding. Windows are fractions of the card image (x1, y1, x2, y2).
"""

import numpy as np

# Portrait cards (units, events, upgrades, leader unit sides).
ART_PORTRAIT = (0.10, 0.13, 0.90, 0.62)
# Landscape cards (leader fronts, bases): art covers the upper part.
ART_LANDSCAPE = (0.05, 0.05, 0.95, 0.62)


def art_region(image: np.ndarray) -> np.ndarray:
    """The artwork window of an upright card image (portrait or landscape)."""
    h, w = image.shape[:2]
    x1, y1, x2, y2 = ART_LANDSCAPE if w > h else ART_PORTRAIT
    return np.ascontiguousarray(image[int(y1 * h) : int(y2 * h), int(x1 * w) : int(x2 * w)])
