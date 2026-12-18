"""
Property-based tests for detect_swu module.

**Validates: Requirements 4.2, 4.4**

Property 4: Aspect Ratio Filter Correctness
For any bounding box, the detector's aspect ratio filter SHALL return true if and only if
width / height falls within the configured range [CARD_ASPECT_RATIO_MIN, CARD_ASPECT_RATIO_MAX].

Property 5: Detection Count Invariant
For any image, the number of returned detections SHALL be less than or equal to
MAX_CARDS_PER_FRAME.
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st


# --- Strategies ---

# Strategy for max_det values (positive integers representing MAX_CARDS_PER_FRAME)
max_det_strategy = st.integers(min_value=1, max_value=50)

# Strategy for number of raw detections YOLO might produce (can exceed max_det)
num_raw_detections = st.integers(min_value=0, max_value=200)


def _build_mock_detections_df(num_detections):
    """
    Build a pandas DataFrame mimicking YOLOv5 results.pandas().xyxy[0].

    All detections use 'book' class (a CANDIDATE_CLASS) and bounding boxes
    with aspect ratio ~0.65 (within 0.55-0.80 range) so they pass filtering.
    """
    if num_detections == 0:
        return pd.DataFrame(columns=["xmin", "ymin", "xmax", "ymax", "confidence", "name"])

    confidence_values = np.linspace(0.9, 0.1, num_detections).tolist()

    rows = []
    for i in range(num_detections):
        # Create bounding boxes with aspect ratio = 65/100 = 0.65 (within 0.55-0.80)
        x1 = float(i * 80)
        y1 = 0.0
        x2 = x1 + 65.0  # width = 65
        y2 = 100.0       # height = 100, ratio = 0.65
        rows.append({
            "xmin": x1, "ymin": y1, "xmax": x2, "ymax": y2,
            "confidence": confidence_values[i], "name": "book",
        })

    return pd.DataFrame(rows)


def _create_detector_with_mock(mock_df):
    """
    Create an SWUCardDetector instance with a mocked YOLO model.

    Patches torch.hub.load to avoid downloading actual weights.
    """
    # Ensure torch is mocked if not available
    torch_mock = MagicMock()
    torch_available = "torch" in sys.modules

    if not torch_available:
        sys.modules["torch"] = torch_mock
        torch_mock.hub = MagicMock()

    try:
        with patch("torch.hub.load") as mock_hub_load:
            # Mock the model object
            mock_model = MagicMock()
            mock_hub_load.return_value = mock_model

            # Force reimport of detect_swu to use our mock
            if "detect_swu" in sys.modules:
                del sys.modules["detect_swu"]
            from detect_swu import SWUCardDetector
            detector = SWUCardDetector(conf_thres=0.25, iou_thres=0.45, device="cpu")
    finally:
        if not torch_available:
            # Keep the mock in place for the detector to work
            pass

    # Now set up the model's inference result
    mock_results = MagicMock()
    mock_pandas = MagicMock()
    mock_pandas.xyxy = [mock_df]
    mock_results.pandas.return_value = mock_pandas
    detector.model = MagicMock(return_value=mock_results)

    return detector


class TestDetectionCountInvariant:
    """
    Property 5: Detection Count Invariant

    For any image submitted for detection, the number of returned detections
    SHALL be less than or equal to MAX_CARDS_PER_FRAME.

    **Validates: Requirements 4.4**
    """

    @given(
        num_detections=num_raw_detections,
        max_det=max_det_strategy,
    )
    @settings(max_examples=100)
    def test_detection_count_never_exceeds_max_det(self, num_detections, max_det):
        """
        For any number of raw YOLO detections and any max_det value,
        the detect() method always returns at most max_det results.

        **Validates: Requirements 4.4**
        """
        # Build mock detections that all pass the aspect ratio filter
        mock_df = _build_mock_detections_df(num_detections)

        # Create detector with mocked model
        detector = _create_detector_with_mock(mock_df)

        # Run detection with a dummy image
        dummy_image = np.zeros((480, 640, 3), dtype=np.uint8)
        results = detector.detect(image=dummy_image, max_det=max_det)

        # PROPERTY: detection count never exceeds max_det
        assert len(results) <= max_det

    @given(
        num_detections=st.integers(min_value=11, max_value=200),
    )
    @settings(max_examples=50)
    def test_detection_count_truncated_to_default_max(self, num_detections):
        """
        When more detections than MAX_CARDS_PER_FRAME (default 10) pass filters,
        the result is truncated to the default max.

        **Validates: Requirements 4.4**
        """
        from swu_config import MAX_CARDS_PER_FRAME

        mock_df = _build_mock_detections_df(num_detections)
        detector = _create_detector_with_mock(mock_df)

        dummy_image = np.zeros((480, 640, 3), dtype=np.uint8)
        results = detector.detect(image=dummy_image, max_det=MAX_CARDS_PER_FRAME)

        # PROPERTY: count is exactly MAX_CARDS_PER_FRAME when more detections exist
        assert len(results) <= MAX_CARDS_PER_FRAME
        assert len(results) == MAX_CARDS_PER_FRAME  # since all pass filters

    @given(
        num_detections=st.integers(min_value=0, max_value=9),
    )
    @settings(max_examples=50)
    def test_detection_count_preserves_fewer_than_max(self, num_detections):
        """
        When fewer detections than max_det pass filters, all are returned
        (no artificial inflation).

        **Validates: Requirements 4.4**
        """
        max_det = 10

        mock_df = _build_mock_detections_df(num_detections)
        detector = _create_detector_with_mock(mock_df)

        dummy_image = np.zeros((480, 640, 3), dtype=np.uint8)
        results = detector.detect(image=dummy_image, max_det=max_det)

        # PROPERTY: when fewer than max_det, count equals actual detections
        assert len(results) == num_detections
        assert len(results) <= max_det


# --- Strategies for Property 4 ---

# Generate positive float coordinates for bounding box origins
_positive_coord = st.floats(min_value=0.0, max_value=2000.0, allow_nan=False, allow_infinity=False)

# Generate positive dimensions (width and height)
_positive_dim = st.floats(min_value=0.01, max_value=2000.0, allow_nan=False, allow_infinity=False)


def _get_detector_class():
    """Import SWUCardDetector with torch mocked if needed."""
    torch_available = "torch" in sys.modules and not isinstance(sys.modules.get("torch"), MagicMock)
    if not torch_available:
        sys.modules.setdefault("torch", MagicMock())
    if "detect_swu" not in sys.modules:
        import detect_swu
    from detect_swu import SWUCardDetector
    return SWUCardDetector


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

        SWUCardDetector = _get_detector_class()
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
        SWUCardDetector = _get_detector_class()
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
        SWUCardDetector = _get_detector_class()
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
        SWUCardDetector = _get_detector_class()
        bbox = [x1, y1, x2, y1 - negative_height]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for negative height bbox={bbox}"

    def test_exact_min_boundary(self):
        """
        A bbox with ratio exactly at min boundary (0.55) SHALL pass.

        **Validates: Requirements 4.2**
        """
        SWUCardDetector = _get_detector_class()
        # width/height = 0.55 -> width = 55, height = 100
        bbox = [0, 0, 55.0, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is True, f"Expected True for ratio at min boundary (0.55)"

    def test_exact_max_boundary(self):
        """
        A bbox with ratio exactly at max boundary (0.80) SHALL pass.

        **Validates: Requirements 4.2**
        """
        SWUCardDetector = _get_detector_class()
        # width/height = 0.80 -> width = 80, height = 100
        bbox = [0, 0, 80.0, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is True, f"Expected True for ratio at max boundary (0.80)"

    def test_just_below_min_boundary(self):
        """
        A bbox with ratio just below min boundary SHALL fail.

        **Validates: Requirements 4.2**
        """
        SWUCardDetector = _get_detector_class()
        # ratio = 0.549 < 0.55
        bbox = [0, 0, 54.9, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for ratio below min (0.549)"

    def test_just_above_max_boundary(self):
        """
        A bbox with ratio just above max boundary SHALL fail.

        **Validates: Requirements 4.2**
        """
        SWUCardDetector = _get_detector_class()
        # ratio = 0.801 > 0.80
        bbox = [0, 0, 80.1, 100.0]
        result = SWUCardDetector.passes_aspect_ratio_filter(bbox)
        assert result is False, f"Expected False for ratio above max (0.801)"
