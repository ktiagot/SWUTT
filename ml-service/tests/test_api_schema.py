"""
Unit tests for Classify API response schema backward compatibility.

Verifies that the /classify endpoint returns all required fields with correct
types, that confidence values use cosine similarity bounds [0.0, 1.0], and that
processing_time_ms accounts for the full endpoint logic including CLIP inference.

**Validates: Requirements 4.1, 4.2, 4.4**
"""

import sys
import time
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# Mock heavy ML dependencies before any imports that depend on them
_modules_to_mock = [
    "torch", "torch.nn", "torch.hub", "torch.utils", "torch.utils.checkpoint",
    "torch.nn.functional", "torch.jit", "torch.amp", "torch.cuda",
    "torchvision", "torchvision.models", "torchvision.transforms",
    "open_clip",
]

_mocked = {}
for mod_name in _modules_to_mock:
    if mod_name not in sys.modules:
        _mocked[mod_name] = MagicMock()
        sys.modules[mod_name] = _mocked[mod_name]

import api_swu
from fastapi.testclient import TestClient


def _create_test_image_bytes():
    """Create a small valid PNG image as bytes for testing."""
    import cv2
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    _, buffer = cv2.imencode(".png", image)
    return buffer.tobytes()


# --- Required fields from Requirement 4.1 ---
REQUIRED_TOP_LEVEL_FIELDS = {
    "detected_card_id",
    "detection_confidence",
    "classification_confidence",
    "top_matches",
    "bbox",
    "processing_time_ms",
    "method",
    "ocr_text",
    "ocr_candidates",
}

REQUIRED_MATCH_FIELDS = {
    "card_id",
    "confidence",
    "rank",
    "meets_threshold",
    "card_data",
}

REQUIRED_BBOX_FIELDS = {"x1", "y1", "x2", "y2"}


@pytest.fixture
def client():
    """Create a TestClient with mocked detector and classifier (embedding-only path)."""
    mock_detector = MagicMock()
    mock_classifier = MagicMock()
    mock_store = MagicMock()
    mock_store.is_available = True
    mock_store.num_cards = 100

    with patch.object(api_swu, "startup_event", return_value=None):
        with TestClient(api_swu.app, raise_server_exceptions=False) as test_client:
            api_swu.detector = mock_detector
            api_swu.classifier = mock_classifier
            api_swu.embedding_store = mock_store
            api_swu.ocr_pipeline = None
            yield test_client, mock_detector, mock_classifier

    api_swu.detector = None
    api_swu.classifier = None
    api_swu.embedding_store = None
    api_swu.ocr_pipeline = None


@pytest.fixture
def ocr_client():
    """Create a TestClient with mocked detector, classifier, and OCR pipeline."""
    mock_detector = MagicMock()
    mock_classifier = MagicMock()
    mock_store = MagicMock()
    mock_store.is_available = True
    mock_store.num_cards = 100
    mock_ocr_pipeline = MagicMock()

    with patch.object(api_swu, "startup_event", return_value=None):
        with TestClient(api_swu.app, raise_server_exceptions=False) as test_client:
            api_swu.detector = mock_detector
            api_swu.classifier = mock_classifier
            api_swu.embedding_store = mock_store
            api_swu.ocr_pipeline = mock_ocr_pipeline
            yield test_client, mock_detector, mock_classifier, mock_ocr_pipeline

    api_swu.detector = None
    api_swu.classifier = None
    api_swu.embedding_store = None
    api_swu.ocr_pipeline = None


class TestClassifyResponseSchemaBackwardCompat:
    """Verify the /classify endpoint response contains ALL required fields per Req 4.1.

    **Validates: Requirements 4.1**
    """

    def test_embedding_path_has_all_required_fields(self, client):
        """Embedding-only response must include every field from Req 4.1."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.92, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.88, "rank": 1, "meets_threshold": True, "card_data": {"name": "Vader"}},
            {"card_id": "SOR_002", "confidence": 0.65, "rank": 2, "meets_threshold": False, "card_data": {"name": "Luke"}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        # All top-level fields present
        missing = REQUIRED_TOP_LEVEL_FIELDS - set(data.keys())
        assert not missing, f"Missing top-level fields: {missing}"

        # bbox has x1, y1, x2, y2
        bbox_missing = REQUIRED_BBOX_FIELDS - set(data["bbox"].keys())
        assert not bbox_missing, f"Missing bbox fields: {bbox_missing}"

        # Each match has all required sub-fields
        for i, match in enumerate(data["top_matches"]):
            match_missing = REQUIRED_MATCH_FIELDS - set(match.keys())
            assert not match_missing, f"Match[{i}] missing fields: {match_missing}"

    def test_ocr_path_has_all_required_fields(self, ocr_client):
        """OCR pipeline response must include every field from Req 4.1."""
        test_client, mock_detector, _, mock_ocr_pipeline = ocr_client

        mock_detector.detect.return_value = [
            {"bbox": [5.0, 10.0, 75.0, 85.0], "confidence": 0.91, "class_name": "card"},
        ]

        mock_result = MagicMock()
        mock_result.card_id = "uuid-abc"
        mock_result.card_data = {"id": "uuid-abc", "name": "Darth Vader"}
        mock_result.confidence = 0.95
        mock_result.method = "ocr_tiebreak"
        mock_result.ocr_text = "Darth Vader"
        mock_result.candidates = [
            {"card": {"id": "uuid-abc", "name": "Darth Vader", "subtitle": "Dark Lord"}, "similarity": 0.95},
            {"card": {"id": "uuid-def", "name": "Darth Vader", "subtitle": "Sith Lord"}, "similarity": 0.82},
        ]
        mock_ocr_pipeline.recognize.return_value = mock_result

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        # All top-level fields present
        missing = REQUIRED_TOP_LEVEL_FIELDS - set(data.keys())
        assert not missing, f"Missing top-level fields: {missing}"

        # bbox has x1, y1, x2, y2
        bbox_missing = REQUIRED_BBOX_FIELDS - set(data["bbox"].keys())
        assert not bbox_missing, f"Missing bbox fields: {bbox_missing}"

        # top_matches has required sub-fields
        for i, match in enumerate(data["top_matches"]):
            match_missing = REQUIRED_MATCH_FIELDS - set(match.keys())
            assert not match_missing, f"Match[{i}] missing fields: {match_missing}"

    def test_no_detection_response_has_all_required_fields(self, client):
        """Even with no detections, all required fields must still be present."""
        test_client, mock_detector, mock_classifier = client
        mock_detector.detect.return_value = []
        # Multi-scale fallback returns matches
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_010", "confidence": 0.55, "rank": 1, "meets_threshold": False, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        missing = REQUIRED_TOP_LEVEL_FIELDS - set(data.keys())
        assert not missing, f"Missing top-level fields: {missing}"

    def test_empty_matches_response_has_all_required_fields(self, client):
        """Response with no matches still contains all fields with correct null/empty values."""
        test_client, mock_detector, mock_classifier = client
        mock_detector.detect.return_value = []
        mock_classifier.classify.return_value = []

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        missing = REQUIRED_TOP_LEVEL_FIELDS - set(data.keys())
        assert not missing, f"Missing top-level fields: {missing}"

        # When no matches: detected_card_id is None, top_matches is empty
        assert data["detected_card_id"] is None
        assert data["top_matches"] == []
        assert data["classification_confidence"] == 0.0


class TestClassifyResponseTypes:
    """Verify all fields have correct types per Req 4.1 schema.

    **Validates: Requirements 4.1**
    """

    def test_field_types_with_matches(self, client):
        """Verify all fields have correct Python types when matches exist."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.88, "rank": 1, "meets_threshold": True, "card_data": {"name": "Card"}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()

        # Top-level types
        assert isinstance(data["detected_card_id"], (str, type(None)))
        assert isinstance(data["detection_confidence"], (int, float))
        assert isinstance(data["classification_confidence"], (int, float))
        assert isinstance(data["top_matches"], list)
        assert isinstance(data["bbox"], dict)
        assert isinstance(data["processing_time_ms"], (int, float))
        assert isinstance(data["method"], str)
        assert isinstance(data["ocr_text"], (str, type(None)))
        assert isinstance(data["ocr_candidates"], (list, type(None)))

        # bbox sub-field types
        for key in ("x1", "y1", "x2", "y2"):
            assert isinstance(data["bbox"][key], (int, float)), f"bbox.{key} should be numeric"

        # Match sub-field types
        match = data["top_matches"][0]
        assert isinstance(match["card_id"], str)
        assert isinstance(match["confidence"], (int, float))
        assert isinstance(match["rank"], int)
        assert isinstance(match["meets_threshold"], bool)
        assert isinstance(match["card_data"], dict)

    def test_field_types_when_no_matches(self, client):
        """Verify correct types for null/empty response."""
        test_client, mock_detector, mock_classifier = client
        mock_detector.detect.return_value = []
        mock_classifier.classify.return_value = []

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()

        assert data["detected_card_id"] is None
        assert isinstance(data["detection_confidence"], (int, float))
        assert isinstance(data["classification_confidence"], (int, float))
        assert isinstance(data["top_matches"], list)
        assert isinstance(data["bbox"], dict)
        assert isinstance(data["processing_time_ms"], (int, float))
        assert isinstance(data["method"], str)
        assert data["ocr_text"] is None
        assert data["ocr_candidates"] is None


class TestCosineSimilarityBounds:
    """Verify confidence values from cosine similarity are in [0.0, 1.0].

    **Validates: Requirements 4.4**
    """

    def test_classification_confidence_in_range(self, client):
        """classification_confidence must be in [0.0, 1.0] range."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        # Provide confidence values at various points within the valid range
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.95, "rank": 1, "meets_threshold": True, "card_data": {}},
            {"card_id": "SOR_002", "confidence": 0.72, "rank": 2, "meets_threshold": False, "card_data": {}},
            {"card_id": "SOR_003", "confidence": 0.45, "rank": 3, "meets_threshold": False, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()

        # classification_confidence is top match confidence
        assert 0.0 <= data["classification_confidence"] <= 1.0, (
            f"classification_confidence {data['classification_confidence']} not in [0.0, 1.0]"
        )

        # All top_matches confidence values in [0.0, 1.0]
        for i, match in enumerate(data["top_matches"]):
            assert 0.0 <= match["confidence"] <= 1.0, (
                f"top_matches[{i}].confidence {match['confidence']} not in [0.0, 1.0]"
            )

    def test_zero_confidence_when_no_matches(self, client):
        """classification_confidence should be 0.0 when there are no matches."""
        test_client, mock_detector, mock_classifier = client
        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = []

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()
        assert data["classification_confidence"] == 0.0

    def test_ocr_path_confidence_in_range(self, ocr_client):
        """OCR pipeline path also produces confidence in [0.0, 1.0]."""
        test_client, mock_detector, _, mock_ocr_pipeline = ocr_client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]

        mock_result = MagicMock()
        mock_result.card_id = "uuid-123"
        mock_result.card_data = {"id": "uuid-123", "name": "Test Card"}
        mock_result.confidence = 0.87
        mock_result.method = "ocr_tiebreak"
        mock_result.ocr_text = "Test Card"
        mock_result.candidates = [
            {"card": {"id": "uuid-123", "name": "Test Card", "subtitle": "A"}, "similarity": 0.87},
            {"card": {"id": "uuid-456", "name": "Test Card", "subtitle": "B"}, "similarity": 0.63},
        ]
        mock_ocr_pipeline.recognize.return_value = mock_result

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()

        assert 0.0 <= data["classification_confidence"] <= 1.0
        for i, match in enumerate(data["top_matches"]):
            assert 0.0 <= match["confidence"] <= 1.0, (
                f"top_matches[{i}].confidence {match['confidence']} not in [0.0, 1.0]"
            )


class TestProcessingTimeMs:
    """Verify processing_time_ms accounts for full endpoint logic including classification.

    **Validates: Requirements 4.2**
    """

    def test_processing_time_is_positive(self, client):
        """processing_time_ms must be a positive float (work was done)."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.9, "rank": 1, "meets_threshold": True, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()
        assert data["processing_time_ms"] > 0.0, "processing_time_ms should be positive"

    def test_processing_time_includes_classification(self, client):
        """processing_time_ms should reflect time spent in classification (mocked with delay)."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]

        def slow_classify(*args, **kwargs):
            time.sleep(0.05)  # 50ms artificial delay
            return [{"card_id": "SOR_001", "confidence": 0.9, "rank": 1, "meets_threshold": True, "card_data": {}}]

        mock_classifier.classify.side_effect = slow_classify

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()
        # Should be at least 50ms since classifier took that long
        assert data["processing_time_ms"] >= 45.0, (
            f"processing_time_ms ({data['processing_time_ms']}) should include "
            "classification time (at least ~50ms)"
        )

    def test_processing_time_includes_detection(self, client):
        """processing_time_ms should include detection time as well."""
        test_client, mock_detector, mock_classifier = client

        def slow_detect(*args, **kwargs):
            time.sleep(0.03)  # 30ms artificial delay
            return [{"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"}]

        mock_detector.detect.side_effect = slow_detect
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.9, "rank": 1, "meets_threshold": True, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()
        # Should be at least 30ms since detection took that long
        assert data["processing_time_ms"] >= 25.0, (
            f"processing_time_ms ({data['processing_time_ms']}) should include "
            "detection time (at least ~30ms)"
        )

    def test_processing_time_is_rounded(self, client):
        """processing_time_ms should be rounded to 2 decimal places."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.9, "rank": 1, "meets_threshold": True, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        data = response.json()
        # Verify it's rounded to at most 2 decimal places
        time_str = str(data["processing_time_ms"])
        if "." in time_str:
            decimals = len(time_str.split(".")[1])
            assert decimals <= 2, f"processing_time_ms has {decimals} decimals, expected ≤ 2"
