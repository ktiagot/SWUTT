"""
Property-based tests for detect_swu (contour-based card outlines).

Property 4: Aspect Ratio Filter Correctness
For any bounding box, the aspect ratio filter returns true if and only if
width / height falls within [CARD_ASPECT_RATIO_MIN, CARD_ASPECT_RATIO_MAX].

Property 5: Detection Count Invariant
For any image, detect() returns at most max_det detections.
"""

from unittest.mock import MagicMock

import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from detect_swu import SWUCardDetector


def _fake_outlines(n):
    return [{"bbox": [0, 0, 63, 88], "confidence": 1.0 - i / 1000, "class_name": "card_contour"} for i in range(n)]


class TestDetectionCountInvariant:
    """Property 5: detect() never returns more than max_det outlines."""

    @given(num_detections=st.integers(min_value=0, max_value=200), max_det=st.integers(min_value=1, max_value=50))
    @settings(max_examples=100, deadline=None)
    def test_detection_count_never_exceeds_max_det(self, num_detections, max_det):
        detector = SWUCardDetector()
        detector.detect_by_contour = MagicMock(return_value=_fake_outlines(num_detections))
        results = detector.detect(np.zeros((48, 64, 3), np.uint8), max_det=max_det)
        assert len(results) == min(num_detections, max_det)

    def test_default_max_is_max_cards_per_frame(self):
        from swu_config import MAX_CARDS_PER_FRAME

        detector = SWUCardDetector()
        detector.detect_by_contour = MagicMock(return_value=_fake_outlines(MAX_CARDS_PER_FRAME + 5))
        assert len(detector.detect(np.zeros((48, 64, 3), np.uint8))) == MAX_CARDS_PER_FRAME


# --- Strategies for Property 4 ---

# Generate positive float coordinates for bounding box origins
_positive_coord = st.floats(min_value=0.0, max_value=2000.0, allow_nan=False, allow_infinity=False)

# Generate positive dimensions (width and height)
_positive_dim = st.floats(min_value=0.01, max_value=2000.0, allow_nan=False, allow_infinity=False)




class TestAspectRatioFilterCorrectness:
    """
    Property 4: Aspect Ratio Filter Correctness

    For any bounding box, `passes_aspect_ratio_filter` returns true iff
    width/height is within [CARD_ASPECT_RATIO_MIN, CARD_ASPECT_RATIO_MAX].

    **Validates: Requirements 4.2**
    """

    @given(
        x1=_positive_coord,
        y1=_positive_coord,
        width=_positive_dim,
        height=_positive_dim,
        min_ratio=st.floats(min_value=0.1, max_value=0.9, allow_nan=False, allow_infinity=False),
        max_ratio=st.floats(min_value=0.1, max_value=0.9, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=200)
    def test_aspect_ratio_filter_returns_true_iff_ratio_in_range(
        self, x1, y1, width, height, min_ratio, max_ratio
    ):
        """
        For any bounding box with positive dimensions and any valid ratio range,
        the filter returns True iff width/height is within [min_ratio, max_ratio].

        **Validates: Requirements 4.2**
        """
        # Ensure min_ratio <= max_ratio
        assume(min_ratio <= max_ratio)

        bbox = [x1, y1, x1 + width, y1 + height]
        # Use the same arithmetic as the implementation (float subtraction can differ from `width`).
        ratio = (bbox[2] - bbox[0]) / (bbox[3] - bbox[1])

        result = SWUCardDetector.passes_aspect_ratio_filter(bbox, min_ratio, max_ratio)
        expected = min_ratio <= ratio <= max_ratio

        assert result == expected, (
            f"bbox={bbox}, width={width}, height={height}, ratio={ratio}, "
            f"min_ratio={min_ratio}, max_ratio={max_ratio}, "
            f"result={result}, expected={expected}"
        )

    @given(
        x1=_positive_coord,
        y1=_positive_coord,
        width=_positive_dim,
        height=_positive_dim,
    )
    @settings(max_examples=200)
    def test_aspect_ratio_filter_default_range(self, x1, y1, width, height):
        """
        With the default ratio range [0.55, 0.80], the filter returns True
        iff width/height is within [0.55, 0.80].

        **Validates: Requirements 4.2**
        """
        bbox = [x1, y1, x1 + width, y1 + height]
        ratio = width / height

        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        expected = 0.55 <= ratio <= 0.80

        assert result == expected, (
            f"bbox={bbox}, width={width}, height={height}, ratio={ratio}, "
            f"result={result}, expected={expected}"
        )

    @given(
        x1=_positive_coord,
        y1=_positive_coord,
        x2=_positive_coord,
    )
    @settings(max_examples=50)
    def test_zero_height_returns_false(self, x1, y1, x2):
        """
        When height is zero (y2 == y1), the filter SHALL return False
        regardless of width.

        **Validates: Requirements 4.2**
        """
        bbox = [x1, y1, x2, y1]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for zero height bbox={bbox}"

    @given(
        x1=_positive_coord,
        y1=_positive_coord,
        x2=_positive_coord,
        negative_height=_positive_dim,
    )
    @settings(max_examples=50)
    def test_negative_height_returns_false(self, x1, y1, x2, negative_height):
        """
        When height is negative (y2 < y1), the filter SHALL return False.

        **Validates: Requirements 4.2**
        """
        bbox = [x1, y1, x2, y1 - negative_height]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for negative height bbox={bbox}"

    def test_exact_min_boundary(self):
        """
        A bbox with ratio exactly at min boundary (0.55) SHALL pass.

        **Validates: Requirements 4.2**
        """
        # width/height = 0.55 -> width = 55, height = 100
        bbox = [0, 0, 55.0, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is True, f"Expected True for ratio at min boundary (0.55)"

    def test_exact_max_boundary(self):
        """
        A bbox with ratio exactly at max boundary (0.80) SHALL pass.

        **Validates: Requirements 4.2**
        """
        # width/height = 0.80 -> width = 80, height = 100
        bbox = [0, 0, 80.0, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is True, f"Expected True for ratio at max boundary (0.80)"

    def test_just_below_min_boundary(self):
        """
        A bbox with ratio just below min boundary SHALL fail.

        **Validates: Requirements 4.2**
        """
        # ratio = 0.549 < 0.55
        bbox = [0, 0, 54.9, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for ratio below min (0.549)"

    def test_just_above_max_boundary(self):
        """
        A bbox with ratio just above max boundary SHALL fail.

        **Validates: Requirements 4.2**
        """
        # ratio = 0.801 > 0.80
        bbox = [0, 0, 80.1, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for ratio above max (0.801)"
