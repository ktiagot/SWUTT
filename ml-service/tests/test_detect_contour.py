"""Tests for the contour-based detection fallback in SWUCardDetector."""

from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

from detect_swu import SWUCardDetector

YOLO_COLUMNS = ["xmin", "ymin", "xmax", "ymax", "confidence", "name"]


@pytest.fixture
def detector():
    """Detector without loading YOLO weights."""
    det = object.__new__(SWUCardDetector)
    det.model = MagicMock()
    return det


def _frame_with_rect(x1, y1, x2, y2, h=400, w=320):
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[y1:y2, x1:x2] = 200
    return img


def _yolo_returns(detector, rows):
    results = MagicMock()
    results.pandas.return_value.xyxy = [pd.DataFrame(rows, columns=YOLO_COLUMNS)]
    detector.model.return_value = results


class TestDetectByContour:
    def test_finds_card_shaped_rectangle(self, detector):
        dets = detector.detect_by_contour(_frame_with_rect(40, 40, 270, 360))
        assert len(dets) == 1
        x1, y1, x2, y2 = dets[0]["bbox"]
        assert abs(x1 - 40) <= 3 and abs(y1 - 40) <= 3
        assert abs(x2 - 270) <= 3 and abs(y2 - 360) <= 3
        assert dets[0]["class_name"] == "card_contour"

    def test_ignores_wrong_aspect_ratio(self, detector):
        wide = _frame_with_rect(10, 150, 310, 200)  # 6:1 strip, not a card in any orientation
        assert detector.detect_by_contour(wide) == []

    def test_ignores_tiny_rectangles(self, detector):
        tiny = _frame_with_rect(10, 10, 18, 21)  # well below MIN_CARD_FRAME_AREA_RATIO
        assert detector.detect_by_contour(tiny) == []

    def test_small_card_seen_from_far_is_detected(self, detector):
        # A card ~1% of the frame (camera looking at the whole playmat).
        dets = detector.detect_by_contour(_frame_with_rect(10, 10, 40, 52))
        assert len(dets) == 1

    def test_landscape_card_is_detected(self, detector):
        # Leaders, bases and exhausted units lie sideways.
        dets = detector.detect_by_contour(_frame_with_rect(40, 100, 280, 270))
        assert len(dets) == 1

    def test_returns_quad_corners(self, detector):
        dets = detector.detect_by_contour(_frame_with_rect(40, 40, 270, 360))
        assert len(dets[0]["quad"]) == 4

    @pytest.mark.parametrize("image", [None, np.zeros((0, 0, 3), dtype=np.uint8)])
    def test_empty_input(self, detector, image):
        assert detector.detect_by_contour(image) == []


class TestDetectFallback:
    def test_falls_back_to_contour_when_yolo_finds_nothing(self, detector):
        _yolo_returns(detector, [])
        dets = detector.detect(_frame_with_rect(40, 40, 270, 360))
        assert [d["class_name"] for d in dets] == ["card_contour"]

    def test_yolo_result_takes_precedence(self, detector):
        _yolo_returns(detector, [[50, 50, 150, 190, 0.8, "book"]])
        detector.detect_by_contour = MagicMock()
        dets = detector.detect(_frame_with_rect(40, 40, 270, 360))
        assert [d["class_name"] for d in dets] == ["card"]
        detector.detect_by_contour.assert_not_called()

    def test_max_det_is_respected(self, detector):
        _yolo_returns(detector, [])
        detector.detect_by_contour = MagicMock(
            return_value=[{"bbox": [0, 0, 1, 1], "confidence": 0.1, "class_name": "card_contour"}] * 5
        )
        assert len(detector.detect(np.zeros((10, 10, 3), dtype=np.uint8), max_det=2)) == 2


class TestIsCardShaped:
    @pytest.mark.parametrize("bbox", [[0, 0, 63, 88], [0, 0, 88, 63], [10, 10, 82, 110]])
    def test_card_in_any_orientation(self, bbox):
        assert SWUCardDetector.is_card_shaped(bbox)

    @pytest.mark.parametrize("bbox", [[0, 0, 100, 100], [0, 0, 300, 50], [0, 0, 0, 10]])
    def test_not_card_shaped(self, bbox):
        assert not SWUCardDetector.is_card_shaped(bbox)
