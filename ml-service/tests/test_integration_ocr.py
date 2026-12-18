"""
Integration tests for the end-to-end /classify flow with the hybrid OCR pipeline.

Tests cover:
1. OCR exact match path (title+subtitle → 1 API match → ocr_exact)
2. OCR tiebreak path (title only → multiple API matches → ocr_tiebreak)
3. Embedding fallback when OCR produces no text
4. Response time constraint (processing_time_ms < 3000)

All heavy ML dependencies (EasyOCR, torch, YOLO) are mocked at appropriate
boundaries to test the full request/response flow through the /classify endpoint.

**Validates: Requirements 6.1, 7.1, 7.2, 7.3, 7.4**
"""

import sys
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest

# Mock heavy ML dependencies before any imports that depend on them
_modules_to_mock = [
    "torch",
    "torch.nn",
    "torch.hub",
    "torchvision",
    "torchvision.models",
    "torchvision.transforms",
    "PIL",
    "PIL.Image",
]

_mocked = {}
for mod_name in _modules_to_mock:
    if mod_name not in sys.modules:
        _mocked[mod_name] = MagicMock()
        sys.modules[mod_name] = _mocked[mod_name]

import api_swu
from fastapi.testclient import TestClient
from ocr_pipeline import OCRRecognitionPipeline, RecognitionResult


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------


def _create_test_image(width: int = 200, height: int = 300) -> bytes:
    """Create a synthetic BGR image encoded as PNG bytes."""
    image = np.zeros((height, width, 3), dtype=np.uint8)
    _, buffer = cv2.imencode(".png", image)
    return buffer.tobytes()


def _make_detection(bbox=None, confidence=0.92):
    """Create a YOLO detection dict."""
    if bbox is None:
        bbox = [10.0, 20.0, 80.0, 130.0]
    return {"bbox": bbox, "confidence": confidence, "class_name": "card"}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def ocr_integration_client():
    """Create a TestClient with mocked detector, classifier, and OCR pipeline.

    Mocks are set up so the full /classify request/response flow runs through
    api_swu with the OCR pipeline active. The OCR pipeline itself is a real
    OCRRecognitionPipeline instance with mocked sub-dependencies.
    """
    mock_detector = MagicMock()
    mock_classifier = MagicMock()
    mock_store = MagicMock()
    mock_store.is_available = True
    mock_store.num_cards = 100

    mock_ocr_engine = MagicMock()
    mock_ocr_engine.is_available = True

    mock_swu_api_client = MagicMock()

    # Create a real OCRRecognitionPipeline with mocked dependencies
    pipeline = OCRRecognitionPipeline(
        ocr_engine=mock_ocr_engine,
        classifier=mock_classifier,
        swu_api_client=mock_swu_api_client,
        title_region_ratio=0.20,
    )

    with patch.object(api_swu, "startup_event", return_value=None):
        with TestClient(api_swu.app, raise_server_exceptions=False) as test_client:
            api_swu.detector = mock_detector
            api_swu.classifier = mock_classifier
            api_swu.embedding_store = mock_store
            api_swu.ocr_pipeline = pipeline
            yield (
                test_client,
                mock_detector,
                mock_classifier,
                mock_ocr_engine,
                mock_swu_api_client,
            )

    api_swu.detector = None
    api_swu.classifier = None
    api_swu.embedding_store = None
    api_swu.ocr_pipeline = None


# ===========================================================================
# Integration Tests: End-to-End Classify Flow with OCR Pipeline
# ===========================================================================


class TestOCRExactMatchPath:
    """Integration tests for the OCR exact match path.

    When OCR extracts a title+subtitle and the SWU API returns exactly 1 match,
    the response should have method="ocr_exact" and ocr_text present.

    **Validates: Requirements 6.1, 7.1, 7.2**
    """

    def test_ocr_exact_match_with_known_title(self, ocr_integration_client):
        """Full flow: OCR reads 'Luke Skywalker Faithful Friend' → 1 API match → ocr_exact."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        # Detector returns a valid card detection
        mock_detector.detect.return_value = [_make_detection()]

        # OCR extracts title and subtitle
        mock_ocr_engine.extract_text.return_value = [
            "Luke Skywalker",
            "Faithful Friend",
        ]

        # SWU API returns exactly one match for the combined query
        mock_swu_api_client.search_by_name.return_value = [
            {
                "id": "SOR_005",
                "name": "Luke Skywalker",
                "subtitle": "Faithful Friend",
                "set": "SOR",
                "type": "Unit",
                "rarity": "Rare",
                "front_image_url": "https://example.com/luke.jpg",
            }
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        # OCR exact match assertions
        assert data["method"] == "ocr_exact"
        assert data["ocr_text"] == "Luke Skywalker Faithful Friend"
        assert data["ocr_candidates"] is None
        assert data["detected_card_id"] == "SOR_005"
        assert data["classification_confidence"] == 1.0

        # Backward-compatible fields present
        assert "detection_confidence" in data
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data
        assert isinstance(data["top_matches"], list)
        assert len(data["top_matches"]) >= 1
        assert data["top_matches"][0]["card_id"] == "SOR_005"

        # Classifier should NOT have been called for tiebreaking
        mock_classifier.classify_among.assert_not_called()

    def test_ocr_exact_match_query_construction(self, ocr_integration_client):
        """Verify the SWU API is queried with the correct combined title+subtitle string."""
        (
            test_client,
            mock_detector,
            _,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = ["Darth Vader", "Dark Lord of the Sith"]
        mock_swu_api_client.search_by_name.return_value = [
            {"id": "SOR_010", "name": "Darth Vader", "subtitle": "Dark Lord of the Sith"}
        ]

        image_bytes = _create_test_image()
        test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        # Verify API was called with combined title + subtitle
        mock_swu_api_client.search_by_name.assert_called_once_with(
            "Darth Vader Dark Lord of the Sith"
        )


class TestOCRTiebreakPath:
    """Integration tests for the OCR tiebreak path.

    When OCR extracts only a title and the SWU API returns multiple matches,
    the embedding classifier is used to tiebreak among the candidates.

    **Validates: Requirements 6.1, 7.1, 7.2, 7.3**
    """

    def test_tiebreak_with_ambiguous_title(self, ocr_integration_client):
        """Full flow: OCR reads 'Luke Skywalker' only → 2 API matches → tiebreak."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]

        # OCR extracts only title (no subtitle)
        mock_ocr_engine.extract_text.return_value = ["Luke Skywalker"]

        # SWU API returns multiple candidates sharing the title
        candidates = [
            {
                "id": "SOR_005",
                "name": "Luke Skywalker",
                "subtitle": "Faithful Friend",
                "set": "SOR",
            },
            {
                "id": "SOR_120",
                "name": "Luke Skywalker",
                "subtitle": "Jedi Knight",
                "set": "SOR",
            },
        ]
        mock_swu_api_client.search_by_name.return_value = candidates

        # Classifier tiebreaks and returns scored candidates
        mock_classifier.classify_among.return_value = [
            {"card": candidates[0], "similarity": 0.92},
            {"card": candidates[1], "similarity": 0.78},
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        # Tiebreak assertions
        assert data["method"] == "ocr_tiebreak"
        assert data["ocr_text"] == "Luke Skywalker"
        assert data["detected_card_id"] == "SOR_005"
        assert data["classification_confidence"] == 0.92

        # ocr_candidates must be non-empty
        assert data["ocr_candidates"] is not None
        assert len(data["ocr_candidates"]) == 2
        assert data["ocr_candidates"][0]["card_id"] == "SOR_005"
        assert data["ocr_candidates"][0]["similarity"] == 0.92
        assert data["ocr_candidates"][1]["card_id"] == "SOR_120"
        assert data["ocr_candidates"][1]["similarity"] == 0.78

        # Each candidate has required fields
        for candidate in data["ocr_candidates"]:
            assert "card_id" in candidate
            assert "name" in candidate
            assert "subtitle" in candidate
            assert "similarity" in candidate

        # Backward-compatible fields preserved
        assert "detection_confidence" in data
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data

        # Classifier tiebreak was called with the crop and candidates
        mock_classifier.classify_among.assert_called_once()

    def test_tiebreak_selects_highest_similarity(self, ocr_integration_client):
        """Tiebreak should return the candidate with the highest similarity score."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = ["Boba Fett"]

        candidates = [
            {"id": "TWI_001", "name": "Boba Fett", "subtitle": "Collecting the Bounty"},
            {"id": "SOR_080", "name": "Boba Fett", "subtitle": "Disintegrator"},
            {"id": "TWI_045", "name": "Boba Fett", "subtitle": "Daimyo"},
        ]
        mock_swu_api_client.search_by_name.return_value = candidates

        # Classifier scores: the second candidate wins
        mock_classifier.classify_among.return_value = [
            {"card": candidates[1], "similarity": 0.95},
            {"card": candidates[2], "similarity": 0.82},
            {"card": candidates[0], "similarity": 0.71},
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "ocr_tiebreak"
        assert data["detected_card_id"] == "SOR_080"
        assert data["classification_confidence"] == 0.95


class TestEmbeddingFallbackPath:
    """Integration tests for the embedding fallback path.

    When OCR produces no text, the pipeline falls back to the full embedding
    classifier and the response has method="embedding_fallback".

    **Validates: Requirements 6.1, 7.1, 7.4**
    """

    def test_fallback_when_ocr_returns_no_text(self, ocr_integration_client):
        """Full flow: OCR returns [] → embedding fallback."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]

        # OCR returns empty - no text detected
        mock_ocr_engine.extract_text.return_value = []

        # Classifier fallback returns a match
        mock_classifier.classify.return_value = [{
            "card_id": "SOR_042",
            "card_data": {"id": "SOR_042", "name": "Millennium Falcon"},
            "confidence": 0.63,
        }]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        # Fallback assertions
        assert data["method"] == "embedding_fallback"
        assert data["ocr_text"] is None
        assert data["ocr_candidates"] is None
        assert data["detected_card_id"] == "SOR_042"
        assert data["classification_confidence"] == 0.63

        # Backward-compatible fields preserved
        assert "detection_confidence" in data
        assert "top_matches" in data
        assert "bbox" in data
        assert "processing_time_ms" in data

        # SWU API should NOT have been called (no OCR text to query with)
        mock_swu_api_client.search_by_name.assert_not_called()

    def test_fallback_when_api_returns_zero_matches(self, ocr_integration_client):
        """Fallback triggered when OCR finds text but SWU API returns no results."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]

        # OCR returns some garbled text
        mock_ocr_engine.extract_text.return_value = ["Xyzzy Garbled"]

        # SWU API returns zero matches for the garbled text
        mock_swu_api_client.search_by_name.return_value = []

        # Classifier fallback
        mock_classifier.classify.return_value = [{
            "card_id": "SOR_099",
            "card_data": {"id": "SOR_099", "name": "Some Card"},
            "confidence": 0.55,
        }]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        assert data["method"] == "embedding_fallback"
        assert data["ocr_text"] is None
        assert data["ocr_candidates"] is None
        assert data["detected_card_id"] == "SOR_099"


class TestResponseTimeConstraint:
    """Integration tests for the 3-second response time constraint.

    With mocked dependencies, the pipeline should complete well within 3 seconds.
    The processing_time_ms field must be present and below the threshold.

    **Validates: Requirements 6.1**
    """

    def test_ocr_exact_processing_time_within_constraint(self, ocr_integration_client):
        """OCR exact match path must report processing_time_ms < 3000."""
        (
            test_client,
            mock_detector,
            _,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = ["Darth Vader", "Dark Lord"]
        mock_swu_api_client.search_by_name.return_value = [
            {"id": "SOR_010", "name": "Darth Vader", "subtitle": "Dark Lord"}
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "processing_time_ms" in data
        assert isinstance(data["processing_time_ms"], float)
        assert data["processing_time_ms"] < 3000

    def test_tiebreak_processing_time_within_constraint(self, ocr_integration_client):
        """OCR tiebreak path must report processing_time_ms < 3000."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = ["Han Solo"]

        candidates = [
            {"id": "SOR_030", "name": "Han Solo", "subtitle": "Audacious Smuggler"},
            {"id": "TWI_015", "name": "Han Solo", "subtitle": "Worth the Risk"},
        ]
        mock_swu_api_client.search_by_name.return_value = candidates
        mock_classifier.classify_among.return_value = [
            {"card": candidates[0], "similarity": 0.88},
            {"card": candidates[1], "similarity": 0.72},
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "processing_time_ms" in data
        assert isinstance(data["processing_time_ms"], float)
        assert data["processing_time_ms"] < 3000

    def test_fallback_processing_time_within_constraint(self, ocr_integration_client):
        """Embedding fallback path must report processing_time_ms < 3000."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = []
        mock_classifier.classify.return_value = [{
            "card_id": "SOR_001",
            "card_data": {"id": "SOR_001", "name": "Card"},
            "confidence": 0.70,
        }]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "processing_time_ms" in data
        assert isinstance(data["processing_time_ms"], float)
        assert data["processing_time_ms"] < 3000


class TestBackwardCompatibility:
    """Integration tests for backward compatibility of the classify response.

    All legacy fields must be present regardless of the recognition path used.

    **Validates: Requirements 7.4**
    """

    LEGACY_FIELDS = [
        "detected_card_id",
        "detection_confidence",
        "classification_confidence",
        "top_matches",
        "bbox",
        "processing_time_ms",
    ]

    NEW_FIELDS = ["method", "ocr_text", "ocr_candidates"]

    def test_ocr_exact_preserves_all_legacy_fields(self, ocr_integration_client):
        """OCR exact match path preserves all legacy response fields."""
        (
            test_client,
            mock_detector,
            _,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = ["Card Title", "Subtitle"]
        mock_swu_api_client.search_by_name.return_value = [
            {"id": "SOR_001", "name": "Card Title", "subtitle": "Subtitle"}
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        for field in self.LEGACY_FIELDS + self.NEW_FIELDS:
            assert field in data, f"Missing field: {field}"

        # bbox must be a dict with x1, y1, x2, y2
        assert isinstance(data["bbox"], dict)
        assert all(k in data["bbox"] for k in ["x1", "y1", "x2", "y2"])

    def test_tiebreak_preserves_all_legacy_fields(self, ocr_integration_client):
        """OCR tiebreak path preserves all legacy response fields."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = ["Title Only"]

        candidates = [
            {"id": "A", "name": "Title Only", "subtitle": "Sub A"},
            {"id": "B", "name": "Title Only", "subtitle": "Sub B"},
        ]
        mock_swu_api_client.search_by_name.return_value = candidates
        mock_classifier.classify_among.return_value = [
            {"card": candidates[0], "similarity": 0.9},
            {"card": candidates[1], "similarity": 0.7},
        ]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        for field in self.LEGACY_FIELDS + self.NEW_FIELDS:
            assert field in data, f"Missing field: {field}"

        assert isinstance(data["bbox"], dict)
        assert all(k in data["bbox"] for k in ["x1", "y1", "x2", "y2"])

    def test_fallback_preserves_all_legacy_fields(self, ocr_integration_client):
        """Embedding fallback path preserves all legacy response fields."""
        (
            test_client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            _,
        ) = ocr_integration_client

        mock_detector.detect.return_value = [_make_detection()]
        mock_ocr_engine.extract_text.return_value = []
        mock_classifier.classify.return_value = [{
            "card_id": "SOR_001",
            "card_data": {"id": "SOR_001", "name": "Card"},
            "confidence": 0.55,
        }]

        image_bytes = _create_test_image()
        response = test_client.post(
            "/classify",
            files={"file": ("card.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        data = response.json()

        for field in self.LEGACY_FIELDS + self.NEW_FIELDS:
            assert field in data, f"Missing field: {field}"

        assert isinstance(data["bbox"], dict)
        assert all(k in data["bbox"] for k in ["x1", "y1", "x2", "y2"])


# ===========================================================================
# Integration Tests: Multi-Scale Fallback (Task 9.2)
# ===========================================================================


class TestMultiScaleFallback:
    """Integration tests for multi-scale OCR fallback when no YOLO detection is available.

    When the detector returns no detections and the OCR pipeline is present,
    the /classify endpoint should invoke ocr_pipeline.recognize with
    yolo_detected=False, passing frame and click coordinates for internal
    multi-scale crop generation.

    **Validates: Requirements 5.1, 5.2**
    """

    @pytest.fixture
    def multiscale_client(self):
        """Create a TestClient with mocked models and OCR pipeline for multi-scale tests."""
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_store = MagicMock()
        mock_store.is_available = True
        mock_store.num_cards = 50

        mock_ocr_engine = MagicMock()
        mock_ocr_engine.is_available = True

        mock_swu_api_client = MagicMock()

        # Create a real OCRRecognitionPipeline with mocked sub-dependencies
        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_swu_api_client,
            title_region_ratio=0.20,
        )

        with patch.object(api_swu, "startup_event", return_value=None):
            with TestClient(api_swu.app, raise_server_exceptions=False) as client:
                api_swu.detector = mock_detector
                api_swu.classifier = mock_classifier
                api_swu.embedding_store = mock_store
                api_swu.ocr_pipeline = pipeline
                yield (
                    client,
                    mock_detector,
                    mock_classifier,
                    mock_ocr_engine,
                    mock_swu_api_client,
                    pipeline,
                )

        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None
        api_swu.ocr_pipeline = None

    def test_multiscale_fallback_calls_recognize_with_yolo_detected_false(
        self, multiscale_client
    ):
        """When no YOLO detection, OCR pipeline's recognize is called with yolo_detected=False.

        **Validates: Requirements 5.1, 5.2**
        """
        (
            client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
            pipeline,
        ) = multiscale_client

        # No YOLO detections
        mock_detector.detect.return_value = []

        # OCR returns text at some scale
        mock_ocr_engine.extract_text.return_value = ["Sabine Wren"]
        mock_swu_api_client.search_by_name.return_value = [
            {"id": "SOR_077", "name": "Sabine Wren", "subtitle": "Explosives Artist"}
        ]

        # Mock classifier.classify for embedding confidence during multi-scale
        mock_classifier.classify.return_value = [{"confidence": 0.65}]

        image_bytes = _create_test_image(400, 600)
        with patch.object(pipeline, "recognize", wraps=pipeline.recognize) as spy:
            response = client.post(
                "/classify",
                files={"file": ("frame.png", image_bytes, "image/png")},
                data={"x": "0.5", "y": "0.5"},
            )

            assert response.status_code == 200

            # Verify recognize was called with yolo_detected=False
            spy.assert_called_once()
            call_kwargs = spy.call_args[1]
            assert call_kwargs["yolo_detected"] is False

    def test_multiscale_fallback_passes_frame_and_click_coordinates(
        self, multiscale_client
    ):
        """When no YOLO detection, recognize receives the full frame and click coords.

        **Validates: Requirements 5.1, 5.2**
        """
        (
            client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
            pipeline,
        ) = multiscale_client

        mock_detector.detect.return_value = []
        mock_ocr_engine.extract_text.return_value = ["Card Title"]
        mock_swu_api_client.search_by_name.return_value = [
            {"id": "SOR_001", "name": "Card Title"}
        ]
        mock_classifier.classify.return_value = [{"confidence": 0.60}]

        image_bytes = _create_test_image(400, 600)
        with patch.object(pipeline, "recognize", wraps=pipeline.recognize) as spy:
            response = client.post(
                "/classify",
                files={"file": ("frame.png", image_bytes, "image/png")},
                data={"x": "0.5", "y": "0.5"},
            )

            assert response.status_code == 200

            call_kwargs = spy.call_args[1]
            # Frame should be passed as a numpy array
            assert call_kwargs["frame"] is not None
            assert isinstance(call_kwargs["frame"], np.ndarray)
            # Click coordinates should be absolute pixel values
            # For a 400x600 image with x=0.5, y=0.5: abs_x=200, abs_y=300
            assert call_kwargs["click_x"] == 200
            assert call_kwargs["click_y"] == 300

    def test_multiscale_generates_three_scale_crops(self, multiscale_client):
        """Multi-scale path generates crops at 25%, 35%, 50% scales.

        The OCR engine should be called multiple times (once per scale for
        multi-scale processing).

        **Validates: Requirements 5.1, 5.2**
        """
        (
            client,
            mock_detector,
            mock_classifier,
            mock_ocr_engine,
            mock_swu_api_client,
            _,
        ) = multiscale_client

        mock_detector.detect.return_value = []

        # OCR returns text for all scales
        mock_ocr_engine.extract_text.return_value = ["Some Card"]
        mock_swu_api_client.search_by_name.return_value = [
            {"id": "SOR_001", "name": "Some Card"}
        ]
        mock_classifier.classify.return_value = [{"confidence": 0.55}]

        image_bytes = _create_test_image(400, 600)
        response = client.post(
            "/classify",
            files={"file": ("frame.png", image_bytes, "image/png")},
            data={"x": "0.5", "y": "0.5"},
        )

        assert response.status_code == 200
        # OCR engine's extract_text should be called 3 times (once per scale)
        assert mock_ocr_engine.extract_text.call_count == 3

    def test_multiscale_without_ocr_pipeline_uses_embedding_only(self):
        """When OCR pipeline is None and no YOLO detection, falls back to embedding multi-scale.

        **Validates: Requirements 5.1, 5.2**
        """
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_store = MagicMock()
        mock_store.is_available = True
        mock_store.num_cards = 50

        mock_detector.detect.return_value = []
        mock_classifier.classify.return_value = [
            {
                "card_id": "SOR_001",
                "confidence": 0.70,
                "rank": 1,
                "meets_threshold": False,
                "card_data": {},
            },
        ]

        with patch.object(api_swu, "startup_event", return_value=None):
            with TestClient(api_swu.app, raise_server_exceptions=False) as client:
                api_swu.detector = mock_detector
                api_swu.classifier = mock_classifier
                api_swu.embedding_store = mock_store
                api_swu.ocr_pipeline = None

                image_bytes = _create_test_image(400, 600)
                response = client.post(
                    "/classify",
                    files={"file": ("frame.png", image_bytes, "image/png")},
                    data={"x": "0.5", "y": "0.5"},
                )

                assert response.status_code == 200
                data = response.json()
                # Without OCR pipeline, should use embedding fallback
                assert data["method"] == "embedding_fallback"
                # Classifier called at multiple scales
                assert mock_classifier.classify.call_count >= 1

        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None
        api_swu.ocr_pipeline = None


# ===========================================================================
# Integration Tests: Health Endpoint OCR Status (Task 9.2)
# ===========================================================================


class TestHealthEndpointOCRStatus:
    """Integration tests for /health endpoint reporting OCR status correctly.

    The /health endpoint must report:
    - ocr_available=True + operational_mode="full_hybrid" when OCR pipeline is set
    - ocr_available=False + operational_mode="embedding_only" when OCR pipeline is None

    **Validates: Requirements 8.2**
    """

    @pytest.fixture
    def health_client(self):
        """Create a TestClient with mocked models for health endpoint tests."""
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_store = MagicMock()
        mock_store.is_available = True
        mock_store.num_cards = 50

        with patch.object(api_swu, "startup_event", return_value=None):
            with TestClient(api_swu.app, raise_server_exceptions=False) as client:
                api_swu.detector = mock_detector
                api_swu.classifier = mock_classifier
                api_swu.embedding_store = mock_store
                yield client

        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None
        api_swu.ocr_pipeline = None

    def test_health_reports_full_hybrid_mode(self, health_client):
        """Health endpoint reports full_hybrid when OCR pipeline is available.

        **Validates: Requirements 8.2**
        """
        client = health_client
        # Set ocr_pipeline to a mock (simulating available OCR)
        api_swu.ocr_pipeline = MagicMock()

        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["ocr_available"] is True
        assert data["operational_mode"] == "full_hybrid"
        assert data["models"]["ocr_pipeline"] is True

    def test_health_reports_embedding_only_mode(self, health_client):
        """Health endpoint reports embedding_only when OCR is unavailable.

        **Validates: Requirements 8.2**
        """
        client = health_client
        api_swu.ocr_pipeline = None

        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["ocr_available"] is False
        assert data["operational_mode"] == "embedding_only"
        assert data["models"]["ocr_pipeline"] is False

    def test_health_reports_degraded_mode_when_classifier_unavailable(self, health_client):
        """Health endpoint reports degraded mode when classifier is unavailable.

        **Validates: Requirements 8.2**
        """
        client = health_client
        api_swu.ocr_pipeline = None
        api_swu.classifier = None
        api_swu.embedding_store = None

        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["ocr_available"] is False
        assert data["operational_mode"] == "degraded"

    def test_health_ocr_fields_are_always_present(self, health_client):
        """The ocr_available and operational_mode fields are always in the response.

        **Validates: Requirements 8.2**
        """
        client = health_client

        # Test with OCR available
        api_swu.ocr_pipeline = MagicMock()
        response = client.get("/health")
        data = response.json()
        assert "ocr_available" in data
        assert "operational_mode" in data
        assert isinstance(data["ocr_available"], bool)
        assert isinstance(data["operational_mode"], str)

        # Test without OCR
        api_swu.ocr_pipeline = None
        response = client.get("/health")
        data = response.json()
        assert "ocr_available" in data
        assert "operational_mode" in data
        assert isinstance(data["ocr_available"], bool)
        assert isinstance(data["operational_mode"], str)


# ===========================================================================
# Integration Tests: Concurrent Requests (Task 9.2)
# ===========================================================================


from concurrent.futures import ThreadPoolExecutor, as_completed


class TestConcurrentRequests:
    """Integration tests verifying concurrent requests do not block each other.

    Multiple classify requests sent simultaneously should all complete
    successfully without errors or deadlocks.

    **Validates: Requirements 6.3**
    """

    @pytest.fixture
    def concurrent_client(self):
        """Create a TestClient with mocked models for concurrency tests."""
        mock_detector = MagicMock()
        mock_classifier = MagicMock()
        mock_store = MagicMock()
        mock_store.is_available = True
        mock_store.num_cards = 50

        mock_ocr_pipeline = MagicMock()
        mock_result = MagicMock()
        mock_result.card_id = "SOR_001"
        mock_result.card_data = {"id": "SOR_001", "name": "Test Card"}
        mock_result.confidence = 0.85
        mock_result.method = "ocr_exact"
        mock_result.ocr_text = "Test Card"
        mock_result.candidates = None
        mock_ocr_pipeline.recognize.return_value = mock_result

        mock_detector.detect.return_value = [
            {"bbox": [10.0, 20.0, 80.0, 130.0], "confidence": 0.92, "class_name": "card"},
        ]

        with patch.object(api_swu, "startup_event", return_value=None):
            with TestClient(api_swu.app, raise_server_exceptions=False) as client:
                api_swu.detector = mock_detector
                api_swu.classifier = mock_classifier
                api_swu.embedding_store = mock_store
                api_swu.ocr_pipeline = mock_ocr_pipeline
                yield client

        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None
        api_swu.ocr_pipeline = None

    def test_concurrent_classify_requests_all_complete(self, concurrent_client):
        """Multiple simultaneous classify requests all complete without errors.

        **Validates: Requirements 6.3**
        """
        client = concurrent_client
        num_requests = 5

        image_bytes = _create_test_image(400, 600)

        def send_classify():
            return client.post(
                "/classify",
                files={"file": ("frame.png", image_bytes, "image/png")},
                data={"x": "0.5", "y": "0.5"},
            )

        with ThreadPoolExecutor(max_workers=num_requests) as executor:
            futures = [executor.submit(send_classify) for _ in range(num_requests)]
            results = [f.result() for f in as_completed(futures)]

        # All requests should complete successfully
        assert len(results) == num_requests
        for response in results:
            assert response.status_code == 200
            data = response.json()
            assert "detected_card_id" in data
            assert "method" in data

    def test_concurrent_health_requests_all_complete(self, concurrent_client):
        """Multiple simultaneous health requests all complete without errors.

        **Validates: Requirements 6.3**
        """
        client = concurrent_client
        num_requests = 10

        def send_health():
            return client.get("/health")

        with ThreadPoolExecutor(max_workers=num_requests) as executor:
            futures = [executor.submit(send_health) for _ in range(num_requests)]
            results = [f.result() for f in as_completed(futures)]

        assert len(results) == num_requests
        for response in results:
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"

    def test_concurrent_mixed_endpoints_do_not_block(self, concurrent_client):
        """Mixed classify and health requests run concurrently without blocking.

        **Validates: Requirements 6.3**
        """
        client = concurrent_client
        image_bytes = _create_test_image(400, 600)

        def send_classify():
            return client.post(
                "/classify",
                files={"file": ("frame.png", image_bytes, "image/png")},
                data={"x": "0.5", "y": "0.5"},
            )

        def send_health():
            return client.get("/health")

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = []
            for i in range(6):
                if i % 2 == 0:
                    futures.append(executor.submit(send_classify))
                else:
                    futures.append(executor.submit(send_health))

            results = [f.result() for f in as_completed(futures)]

        # All requests complete successfully
        assert len(results) == 6
        for response in results:
            assert response.status_code == 200
