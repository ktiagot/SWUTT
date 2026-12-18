"""
Unit tests for SWU Card Recognition API endpoints.

Tests cover:
- POST /detect response format and 503 handling
- POST /classify response format, match fields, and 503 handling
- POST /detect-and-classify-all response format and error handling
- GET /health model availability reporting

**Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5**
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# Mock heavy ML dependencies before any imports that depend on them
_modules_to_mock = [
    "torch", "torch.nn", "torch.nn.functional", "torch.hub",
    "torch.utils", "torch.utils.checkpoint",
    "torchvision", "torchvision.models", "torchvision.transforms",
    "open_clip",
]

_mocked = {}
for mod_name in _modules_to_mock:
    if mod_name not in sys.modules:
        _mocked[mod_name] = MagicMock()
        sys.modules[mod_name] = _mocked[mod_name]

# Now we can safely import api_swu (its dependencies are mocked)
import api_swu
from fastapi.testclient import TestClient


def _create_test_image_bytes():
    """Create a small valid PNG image as bytes for testing."""
    import cv2
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    _, buffer = cv2.imencode(".png", image)
    return buffer.tobytes()


@pytest.fixture
def client():
    """Create a TestClient with mocked detector and classifier.

    Patches the startup event to avoid loading real models.
    """
    mock_detector = MagicMock()
    mock_classifier = MagicMock()
    mock_classifier.is_available = True
    mock_store = MagicMock()
    mock_store.is_available = True
    mock_store.num_cards = 100

    # Patch startup to be a no-op so real models aren't loaded
    with patch.object(api_swu, "startup_event", return_value=None):
        with TestClient(api_swu.app, raise_server_exceptions=False) as test_client:
            # Set mocked globals after client is created
            api_swu.detector = mock_detector
            api_swu.classifier = mock_classifier
            api_swu.embedding_store = mock_store
            yield test_client, mock_detector, mock_classifier

    # Clean up globals
    api_swu.detector = None
    api_swu.classifier = None
    api_swu.embedding_store = None


class TestDetectAndClassifyAll:
    """Tests for POST /detect-and-classify-all endpoint."""

    def test_successful_detect_and_classify(self, client):
        """Should return combined detection + classification results."""
        test_client, mock_detector, mock_classifier = client

        # Mock detector to return two detections with valid crops
        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
            {"bbox": [5.0, 5.0, 50.0, 60.0], "confidence": 0.85, "class_name": "card"},
        ]

        # Mock classifier to return matches for each crop
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.95, "rank": 1, "meets_threshold": True, "card_data": {}},
            {"card_id": "SOR_002", "confidence": 0.80, "rank": 2, "meets_threshold": True, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 2
        assert len(data["results"]) == 2
        assert "processing_time_ms" in data
        assert isinstance(data["processing_time_ms"], float)

        # Check result structure
        first_result = data["results"][0]
        assert "detection" in first_result
        assert "matches" in first_result
        assert first_result["detection"]["confidence"] == 0.9
        assert first_result["matches"][0]["card_id"] == "SOR_001"

    def test_detector_unavailable_returns_503(self, client):
        """Should return 503 when detector is not loaded."""
        test_client, _, _ = client
        api_swu.detector = None

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 503
        assert "Detector unavailable" in response.json()["detail"]

    def test_classifier_unavailable_returns_503(self, client):
        """Should return 503 when classifier is not loaded."""
        test_client, _, _ = client
        api_swu.classifier = None

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 503
        assert "Classifier unavailable" in response.json()["detail"]

    def test_invalid_image_returns_400(self, client):
        """Should return 400 when image cannot be decoded."""
        test_client, _, _ = client

        response = test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", b"not-an-image", "image/png")},
        )

        assert response.status_code == 400
        assert "Invalid image file" in response.json()["detail"]

    def test_no_detections_returns_empty_results(self, client):
        """Should return num_detected=0 when no cards are found."""
        test_client, mock_detector, _ = client
        mock_detector.detect.return_value = []

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 0
        assert data["results"] == []
        assert "processing_time_ms" in data

    def test_skips_empty_crops(self, client):
        """Should skip detections that result in empty crops (zero-area bbox)."""
        test_client, mock_detector, _ = client

        # A bbox where y1 == y2 produces an empty crop
        mock_detector.detect.return_value = [
            {"bbox": [10.0, 50.0, 80.0, 50.0], "confidence": 0.9, "class_name": "card"},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 0
        assert data["results"] == []

    def test_uses_configured_max_cards_per_frame(self, client):
        """Should pass MAX_CARDS_PER_FRAME to detector.detect()."""
        test_client, mock_detector, _ = client
        mock_detector.detect.return_value = []

        image_bytes = _create_test_image_bytes()
        test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        from swu_config import MAX_CARDS_PER_FRAME
        mock_detector.detect.assert_called_once()
        call_kwargs = mock_detector.detect.call_args
        assert call_kwargs[1]["max_det"] == MAX_CARDS_PER_FRAME

    def test_uses_configured_top_n_matches(self, client):
        """Should pass TOP_N_MATCHES to classifier.classify()."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = []

        image_bytes = _create_test_image_bytes()
        test_client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        from swu_config import TOP_N_MATCHES
        mock_classifier.classify.assert_called_once()
        call_kwargs = mock_classifier.classify.call_args
        assert call_kwargs[1]["top_n"] == TOP_N_MATCHES


class TestDetectEndpoint:
    """Tests for POST /detect endpoint response format.

    **Validates: Requirements 6.1**
    """

    def test_detect_returns_correct_json_structure(self, client):
        """Response must contain num_detected (int), detections (list), processing_time_ms (float)."""
        test_client, mock_detector, _ = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.92, "class_name": "card"},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert "num_detected" in data
        assert "detections" in data
        assert "processing_time_ms" in data
        assert isinstance(data["num_detected"], int)
        assert isinstance(data["detections"], list)
        assert isinstance(data["processing_time_ms"], float)

    def test_detect_detection_fields(self, client):
        """Each detection must have bbox (list), confidence (float), class_name (str)."""
        test_client, mock_detector, _ = client

        mock_detector.detect.return_value = [
            {"bbox": [5.0, 10.0, 60.0, 85.0], "confidence": 0.88, "class_name": "card"},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        data = response.json()
        assert data["num_detected"] == 1
        det = data["detections"][0]
        assert "bbox" in det
        assert "confidence" in det
        assert "class_name" in det
        assert isinstance(det["bbox"], list)
        assert len(det["bbox"]) == 4
        assert isinstance(det["confidence"], float)
        assert isinstance(det["class_name"], str)

    def test_detect_empty_detections(self, client):
        """Should return num_detected=0 and empty detections list when no cards found."""
        test_client, mock_detector, _ = client
        mock_detector.detect.return_value = []

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 0
        assert data["detections"] == []
        assert isinstance(data["processing_time_ms"], float)

    def test_detect_returns_503_when_detector_unavailable(self, client):
        """Should return 503 with descriptive error when detector is None."""
        test_client, _, _ = client
        api_swu.detector = None

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 503
        detail = response.json()["detail"]
        assert "Detector unavailable" in detail


class TestClassifyEndpoint:
    """Tests for POST /classify endpoint response format.

    **Validates: Requirements 6.2, 6.5**
    """

    def test_classify_returns_correct_json_structure(self, client):
        """Response must contain detection (dict or None) and matches (list)."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.95, "rank": 1, "meets_threshold": True, "card_data": {"name": "Vader"}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "detected_card_id" in data
        assert "top_matches" in data
        assert "bbox" in data
        assert isinstance(data["bbox"], dict)
        assert isinstance(data["top_matches"], list)

    def test_classify_match_fields(self, client):
        """Each match must have card_id (str), confidence (float), rank (int), meets_threshold (bool), card_data (dict)."""
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_042", "confidence": 0.91, "rank": 1, "meets_threshold": True, "card_data": {"name": "Luke"}},
            {"card_id": "SOR_007", "confidence": 0.72, "rank": 2, "meets_threshold": False, "card_data": {"name": "Leia"}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "45.0", "y": "55.0"},
        )

        data = response.json()
        assert len(data["top_matches"]) == 2

        for match in data["top_matches"]:
            assert "card_id" in match
            assert "confidence" in match
            assert "rank" in match
            assert "meets_threshold" in match
            assert "card_data" in match
            assert isinstance(match["card_id"], str)
            assert isinstance(match["confidence"], float)
            assert isinstance(match["rank"], int)
            assert isinstance(match["meets_threshold"], bool)
            assert isinstance(match["card_data"], dict)

    def test_classify_no_detections_returns_none_detection(self, client):
        """When no cards detected, detected_card_id should be None and top_matches empty."""
        test_client, mock_detector, _ = client
        mock_detector.detect.return_value = []

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["detected_card_id"] is None
        assert data["top_matches"] == []

    def test_classify_returns_503_when_classifier_unavailable(self, client):
        """Should return 503 with descriptive error when classifier is None."""
        test_client, _, _ = client
        api_swu.classifier = None

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 503
        detail = response.json()["detail"]
        assert "Classifier unavailable" in detail

    def test_classify_returns_503_when_detector_unavailable(self, client):
        """Should return 503 when detector is None (needed for detection step)."""
        test_client, _, _ = client
        api_swu.detector = None

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 503
        detail = response.json()["detail"]
        assert "Detector unavailable" in detail

    def test_classify_embedding_fallback_includes_method_field(self, client):
        """Embedding-only path must set method='embedding_fallback'.

        **Validates: Requirements 7.1, 7.4**
        """
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.85, "rank": 1, "meets_threshold": True, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "embedding_fallback"
        assert data["ocr_text"] is None
        assert data["ocr_candidates"] is None

    def test_classify_embedding_fallback_preserves_legacy_fields(self, client):
        """Embedding-only path must preserve all legacy response fields.

        **Validates: Requirements 7.4**
        """
        test_client, mock_detector, mock_classifier = client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.85, "rank": 1, "meets_threshold": True, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        # All legacy fields must be present
        assert "detected_card_id" in data
        assert "detection_confidence" in data
        assert "classification_confidence" in data
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data
        # New fields must also be present
        assert "method" in data
        assert "ocr_text" in data
        assert "ocr_candidates" in data

    def test_classify_no_detections_includes_new_fields(self, client):
        """When no detections and no OCR pipeline, response still has method/ocr fields.

        **Validates: Requirements 7.1, 7.4**
        """
        test_client, mock_detector, mock_classifier = client
        mock_detector.detect.return_value = []
        mock_classifier.classify.return_value = [
            {"card_id": "SOR_001", "confidence": 0.60, "rank": 1, "meets_threshold": False, "card_data": {}},
        ]

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "embedding_fallback"
        assert data["ocr_text"] is None
        assert data["ocr_candidates"] is None


class TestClassifyOCRResponse:
    """Tests for POST /classify response when OCR pipeline is used.

    **Validates: Requirements 7.1, 7.2, 7.3, 7.4**
    """

    @pytest.fixture
    def ocr_client(self):
        """Create a TestClient with mocked detector, classifier, and OCR pipeline."""
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_classifier.is_available = True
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

    def test_ocr_exact_match_sets_method_and_ocr_text(self, ocr_client):
        """OCR exact match should set method='ocr_exact' and include ocr_text.

        **Validates: Requirements 7.1, 7.2**
        """
        test_client, mock_detector, _, mock_ocr_pipeline = ocr_client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]

        # Create a mock RecognitionResult for ocr_exact
        mock_result = MagicMock()
        mock_result.card_id = "uuid-123"
        mock_result.card_data = {"id": "uuid-123", "name": "Darth Vader", "subtitle": "Dark Lord of the Sith"}
        mock_result.confidence = 1.0
        mock_result.method = "ocr_exact"
        mock_result.ocr_text = "Darth Vader"
        mock_result.candidates = None
        mock_ocr_pipeline.recognize.return_value = mock_result

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "ocr_exact"
        assert data["ocr_text"] == "Darth Vader"
        assert data["ocr_candidates"] is None
        # Legacy fields preserved
        assert data["detected_card_id"] == "uuid-123"
        assert data["detection_confidence"] == 0.9
        assert data["classification_confidence"] == 1.0
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data

    def test_ocr_tiebreak_includes_candidates(self, ocr_client):
        """OCR tiebreak should set method='ocr_tiebreak' with non-empty ocr_candidates.

        **Validates: Requirements 7.1, 7.2, 7.3**
        """
        test_client, mock_detector, _, mock_ocr_pipeline = ocr_client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]

        # Create a mock RecognitionResult for ocr_tiebreak
        mock_result = MagicMock()
        mock_result.card_id = "uuid-123"
        mock_result.card_data = {"id": "uuid-123", "name": "Luke Skywalker", "subtitle": "Faithful Friend"}
        mock_result.confidence = 0.92
        mock_result.method = "ocr_tiebreak"
        mock_result.ocr_text = "Luke Skywalker"
        mock_result.candidates = [
            {"card": {"id": "uuid-123", "name": "Luke Skywalker", "subtitle": "Faithful Friend"}, "similarity": 0.92},
            {"card": {"id": "uuid-456", "name": "Luke Skywalker", "subtitle": "Jedi Knight"}, "similarity": 0.78},
        ]
        mock_ocr_pipeline.recognize.return_value = mock_result

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "ocr_tiebreak"
        assert data["ocr_text"] == "Luke Skywalker"
        # ocr_candidates must be non-empty list with correct fields
        assert data["ocr_candidates"] is not None
        assert len(data["ocr_candidates"]) == 2
        for candidate in data["ocr_candidates"]:
            assert "card_id" in candidate
            assert "name" in candidate
            assert "subtitle" in candidate
            assert "similarity" in candidate
        assert data["ocr_candidates"][0]["card_id"] == "uuid-123"
        assert data["ocr_candidates"][0]["similarity"] == 0.92
        assert data["ocr_candidates"][1]["card_id"] == "uuid-456"
        assert data["ocr_candidates"][1]["similarity"] == 0.78
        # Legacy fields preserved
        assert data["detected_card_id"] == "uuid-123"
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data

    def test_ocr_embedding_fallback_sets_null_ocr_fields(self, ocr_client):
        """OCR pipeline's embedding fallback should have ocr_text from result but null candidates.

        **Validates: Requirements 7.1, 7.2**
        """
        test_client, mock_detector, _, mock_ocr_pipeline = ocr_client

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 90.0], "confidence": 0.9, "class_name": "card"},
        ]

        mock_result = MagicMock()
        mock_result.card_id = "SOR_001"
        mock_result.card_data = {"id": "SOR_001", "name": "Some Card"}
        mock_result.confidence = 0.60
        mock_result.method = "embedding_fallback"
        mock_result.ocr_text = None
        mock_result.candidates = None
        mock_ocr_pipeline.recognize.return_value = mock_result

        image_bytes = _create_test_image_bytes()
        response = test_client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "embedding_fallback"
        assert data["ocr_text"] is None
        assert data["ocr_candidates"] is None
        # Legacy fields still present
        assert "detected_card_id" in data
        assert "detection_confidence" in data
        assert "classification_confidence" in data
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data


class TestHealthEndpoint:
    """Tests for GET /health endpoint response format.

    **Validates: Requirements 6.4**
    """

    def test_health_returns_correct_json_structure(self, client):
        """Response must contain status (str), models (dict), num_embeddings (int), config (dict)."""
        test_client, _, _ = client

        response = test_client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "models" in data
        assert "num_embeddings" in data
        assert "config" in data
        assert isinstance(data["status"], str)
        assert isinstance(data["models"], dict)
        assert isinstance(data["num_embeddings"], int)
        assert isinstance(data["config"], dict)

    def test_health_models_has_detector_and_classifier_flags(self, client):
        """models dict must have detector (bool) and classifier (bool) fields."""
        test_client, _, _ = client

        response = test_client.get("/health")

        data = response.json()
        models = data["models"]
        assert "detector" in models
        assert "classifier" in models
        assert isinstance(models["detector"], bool)
        assert isinstance(models["classifier"], bool)

    def test_health_reports_all_models_available(self, client):
        """When all models loaded, detector=true and classifier=true."""
        test_client, _, _ = client

        response = test_client.get("/health")

        data = response.json()
        assert data["models"]["detector"] is True
        assert data["models"]["classifier"] is True
        assert data["status"] == "ok"

    def test_health_reports_detector_unavailable(self, client):
        """When detector is None, models.detector should be false."""
        test_client, _, _ = client
        api_swu.detector = None

        response = test_client.get("/health")

        data = response.json()
        assert data["models"]["detector"] is False

    def test_health_reports_classifier_unavailable_when_store_missing(self, client):
        """When embedding_store is None, models.classifier should be false."""
        test_client, _, mock_classifier = client
        api_swu.embedding_store = None
        mock_classifier.is_available = False

        response = test_client.get("/health")

        data = response.json()
        assert data["models"]["classifier"] is False

    def test_health_reports_classifier_unavailable_when_store_not_available(self, client):
        """When embedding_store.is_available is False, classifier should be false."""
        test_client, _, mock_classifier = client
        api_swu.embedding_store.is_available = False
        mock_classifier.is_available = False

        response = test_client.get("/health")

        data = response.json()
        assert data["models"]["classifier"] is False

    def test_health_reports_zero_embeddings_when_store_missing(self, client):
        """When embedding_store is None, num_embeddings should be 0."""
        test_client, _, _ = client
        api_swu.embedding_store = None

        response = test_client.get("/health")

        data = response.json()
        assert data["num_embeddings"] == 0

    def test_health_includes_embedding_model_field(self, client):
        """Health response must include embedding_model field with clip model identifier.

        **Validates: Requirements 4.3**
        """
        test_client, _, _ = client

        response = test_client.get("/health")

        data = response.json()
        assert "embedding_model" in data
        assert isinstance(data["embedding_model"], str)
        # Default CLIP_MODEL_NAME is "ViT-B-32" → "clip-vit-b-32"
        assert data["embedding_model"].startswith("clip-")

    def test_health_embedding_model_format(self, client):
        """embedding_model field should be formatted as clip-{model_name_lowercase}.

        **Validates: Requirements 4.3**
        """
        test_client, _, _ = client

        response = test_client.get("/health")

        data = response.json()
        # With default config "ViT-B-32", expect "clip-vit-b-32"
        assert data["embedding_model"] == "clip-vit-b-32"

    def test_health_reports_classifier_unavailable_on_dimension_mismatch(self, client):
        """When classifier.is_available is False (e.g. dimension mismatch), health reports classifier=false.

        **Validates: Requirements 4.5**
        """
        test_client, _, mock_classifier = client
        mock_classifier.is_available = False

        response = test_client.get("/health")

        data = response.json()
        assert data["models"]["classifier"] is False
        assert data["operational_mode"] == "degraded"


class TestClassifyDimensionMismatch:
    """Tests for 503 behavior when classifier is_available is False (dimension mismatch).

    **Validates: Requirements 4.5**
    """

    def test_classify_returns_503_when_classifier_is_not_available(self):
        """Should return 503 when classifier exists but is_available is False."""
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_classifier.is_available = False
        mock_store = MagicMock()
        mock_store.is_available = False
        mock_store.num_cards = 0

        with patch.object(api_swu, "startup_event", return_value=None):
            with TestClient(api_swu.app, raise_server_exceptions=False) as test_client:
                api_swu.detector = mock_detector
                api_swu.classifier = mock_classifier
                api_swu.embedding_store = mock_store

                image_bytes = _create_test_image_bytes()
                response = test_client.post(
                    "/classify",
                    files={"file": ("test.png", image_bytes, "image/png")},
                    data={"x": "50.0", "y": "50.0"},
                )

                assert response.status_code == 503
                assert "Classifier unavailable" in response.json()["detail"]

        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None

    def test_detect_and_classify_all_returns_503_when_classifier_not_available(self):
        """Should return 503 on /detect-and-classify-all when classifier.is_available is False."""
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_classifier.is_available = False
        mock_store = MagicMock()
        mock_store.is_available = False
        mock_store.num_cards = 0

        with patch.object(api_swu, "startup_event", return_value=None):
            with TestClient(api_swu.app, raise_server_exceptions=False) as test_client:
                api_swu.detector = mock_detector
                api_swu.classifier = mock_classifier
                api_swu.embedding_store = mock_store

                image_bytes = _create_test_image_bytes()
                response = test_client.post(
                    "/detect-and-classify-all",
                    files={"file": ("test.png", image_bytes, "image/png")},
                )

                assert response.status_code == 503
                assert "Classifier unavailable" in response.json()["detail"]

        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None
