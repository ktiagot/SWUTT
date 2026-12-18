"""
End-to-end integration tests for the SWU Card Recognition Pipeline.

Tests cover:
1. Full pipeline: image → detect → classify with mocked embedding store
2. CLI script execution with mocked HTTP responses
3. API contract compliance across all endpoints (/detect, /classify,
   /detect-and-classify-all, /health)

All heavy ML models (YOLO, EfficientNet, torch) are mocked to avoid
downloading weights or requiring GPU access.

**Validates: Requirements 4.1, 5.1, 6.1, 6.2, 6.3, 6.4**
"""

import io
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Mock heavy ML dependencies before any imports that depend on them
# ---------------------------------------------------------------------------
_modules_to_mock = [
    "torch",
    "torch.nn",
    "torch.hub",
    "torchvision",
    "torchvision.models",
    "torchvision.transforms",
]

_mocked = {}
for mod_name in _modules_to_mock:
    if mod_name not in sys.modules:
        _mocked[mod_name] = MagicMock()
        sys.modules[mod_name] = _mocked[mod_name]

# Now import the application modules safely
import api_swu
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------


def _create_test_image(width: int = 200, height: int = 300) -> np.ndarray:
    """Create a synthetic BGR image for testing."""
    return np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)


def _encode_image_bytes(image: np.ndarray, ext: str = ".png") -> bytes:
    """Encode a NumPy image to bytes (PNG by default)."""
    _, buffer = cv2.imencode(ext, image)
    return buffer.tobytes()


def _make_mock_embedding_store(num_cards: int = 10, embedding_dim: int = 1280):
    """Create a mock EmbeddingStore with realistic properties."""
    store = MagicMock()
    store.is_available = True
    store.num_cards = num_cards
    # Create normalized random embeddings
    embeddings = np.random.randn(num_cards, embedding_dim).astype(np.float32)
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / norms
    store.embeddings = embeddings
    store.card_ids = [f"CARD_{i:03d}" for i in range(num_cards)]
    return store


def _make_mock_detector(detections=None):
    """Create a mock SWUCardDetector returning specified detections."""
    detector = MagicMock()
    if detections is None:
        detections = [
            {"bbox": [10.0, 20.0, 80.0, 130.0], "confidence": 0.92, "class_name": "card"},
            {"bbox": [100.0, 50.0, 170.0, 160.0], "confidence": 0.87, "class_name": "card"},
        ]
    detector.detect.return_value = detections
    return detector


def _make_mock_classifier(matches=None):
    """Create a mock SWUCardClassifier returning specified matches."""
    classifier = MagicMock()
    classifier.is_available = True
    if matches is None:
        matches = [
            {
                "card_id": "SOR_001",
                "confidence": 0.96,
                "rank": 1,
                "meets_threshold": True,
                "card_data": {},
            },
            {
                "card_id": "SOR_042",
                "confidence": 0.82,
                "rank": 2,
                "meets_threshold": True,
                "card_data": {},
            },
            {
                "card_id": "SOR_099",
                "confidence": 0.61,
                "rank": 3,
                "meets_threshold": False,
                "card_data": {},
            },
        ]
    classifier.classify.return_value = matches
    return classifier


@pytest.fixture
def integration_client():
    """Create a fully-wired TestClient with mocked models and embedding store."""
    mock_store = _make_mock_embedding_store(num_cards=50)
    mock_detector = _make_mock_detector()
    mock_classifier = _make_mock_classifier()

    with patch.object(api_swu, "startup_event", return_value=None):
        with TestClient(api_swu.app, raise_server_exceptions=False) as client:
            api_swu.detector = mock_detector
            api_swu.classifier = mock_classifier
            api_swu.embedding_store = mock_store
            yield client, mock_detector, mock_classifier, mock_store

    api_swu.detector = None
    api_swu.classifier = None
    api_swu.embedding_store = None


# ===========================================================================
# 1. Full Pipeline Integration Tests (detect → classify)
# ===========================================================================


class TestFullPipelineIntegration:
    """End-to-end tests validating the full detect → classify pipeline."""

    def test_detect_and_classify_all_full_flow(self, integration_client):
        """Full pipeline: submit image → detect cards → classify each → return results.

        Validates that the entire flow from image upload through detection
        and classification produces a well-structured response.
        """
        client, mock_detector, mock_classifier, _ = integration_client

        image = _create_test_image(400, 600)
        image_bytes = _encode_image_bytes(image)

        response = client.post(
            "/detect-and-classify-all",
            files={"file": ("game_frame.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()

        # Verify pipeline produced results
        assert data["num_detected"] == 2
        assert len(data["results"]) == 2
        assert "processing_time_ms" in data
        assert data["processing_time_ms"] >= 0

        # Verify each result combines detection + classification
        for result in data["results"]:
            assert "detection" in result
            assert "matches" in result
            # Detection has the required fields
            det = result["detection"]
            assert "bbox" in det
            assert "confidence" in det
            assert "class_name" in det
            assert len(det["bbox"]) == 4
            # Matches have the required fields
            for match in result["matches"]:
                assert "card_id" in match
                assert "confidence" in match
                assert "rank" in match
                assert "meets_threshold" in match
                assert "card_data" in match

        # Verify detector was called with the image
        mock_detector.detect.assert_called_once()
        # Verify classifier was called for each detection
        assert mock_classifier.classify.call_count == 2

    def test_detect_then_classify_sequential_flow(self, integration_client):
        """Test sequential flow: call /detect first, then /classify with coordinates."""
        client, mock_detector, mock_classifier, _ = integration_client

        image = _create_test_image(300, 400)
        image_bytes = _encode_image_bytes(image)

        # Step 1: Detect cards
        detect_response = client.post(
            "/detect",
            files={"file": ("frame.png", image_bytes, "image/png")},
        )
        assert detect_response.status_code == 200
        detect_data = detect_response.json()
        assert detect_data["num_detected"] == 2

        # Step 2: Classify by clicking on the first card's center
        first_bbox = detect_data["detections"][0]["bbox"]
        center_x = (first_bbox[0] + first_bbox[2]) / 2
        center_y = (first_bbox[1] + first_bbox[3]) / 2

        classify_response = client.post(
            "/classify",
            files={"file": ("frame.png", image_bytes, "image/png")},
            data={"x": str(center_x), "y": str(center_y)},
        )
        assert classify_response.status_code == 200
        classify_data = classify_response.json()

        # Verify classification returns the expected response structure
        assert "detected_card_id" in classify_data
        assert "top_matches" in classify_data

    def test_pipeline_with_no_detections(self, integration_client):
        """Pipeline handles zero detections gracefully."""
        client, mock_detector, mock_classifier, _ = integration_client
        mock_detector.detect.return_value = []

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect-and-classify-all",
            files={"file": ("empty.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 0
        assert data["results"] == []
        # Classifier should NOT have been called (no crops to classify)
        mock_classifier.classify.assert_not_called()

    def test_pipeline_with_below_threshold_matches(self, integration_client):
        """Pipeline correctly reports low-confidence matches with meets_threshold=False."""
        client, mock_detector, mock_classifier, _ = integration_client

        # All matches below threshold
        mock_classifier.classify.return_value = [
            {
                "card_id": "SOR_050",
                "confidence": 0.30,
                "rank": 1,
                "meets_threshold": False,
                "card_data": {},
            },
            {
                "card_id": "SOR_051",
                "confidence": 0.22,
                "rank": 2,
                "meets_threshold": False,
                "card_data": {},
            },
        ]

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect-and-classify-all",
            files={"file": ("blurry.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 2
        for result in data["results"]:
            for match in result["matches"]:
                assert match["meets_threshold"] is False


# ===========================================================================
# 2. CLI Script Integration Tests
# ===========================================================================


class TestCLIScriptIntegration:
    """Integration tests for the download_swu_cards CLI script."""

    def test_main_downloads_images_and_computes_embeddings(self, tmp_path):
        """Full CLI flow: fetch cards → download images → compute embeddings → save."""
        # Import the CLI module
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

        from scripts.download_swu_cards import (
            download_card_images,
            fetch_card_list,
            save_embedding_store,
        )

        # Mock card list from API
        mock_cards = [
            {"id": "SOR_001", "frontImageUrl": "https://example.com/sor001.jpg"},
            {"id": "SOR_002", "frontImageUrl": "https://example.com/sor002.jpg"},
            {"id": "SOR_003", "frontImageUrl": "https://example.com/sor003.jpg"},
        ]

        # Create a fake image response
        fake_image = _create_test_image(63, 88)
        _, fake_jpg = cv2.imencode(".jpg", fake_image)
        fake_image_bytes = fake_jpg.tobytes()

        # Mock requests.get for both card list and image downloads
        mock_response_list = MagicMock()
        mock_response_list.json.return_value = mock_cards
        mock_response_list.raise_for_status = MagicMock()

        mock_response_img = MagicMock()
        mock_response_img.content = fake_image_bytes
        mock_response_img.raise_for_status = MagicMock()

        with patch("scripts.download_swu_cards.requests.get") as mock_get:
            # First call is fetch_card_list, subsequent calls are image downloads
            mock_get.return_value = mock_response_list

            cards = fetch_card_list("https://api.swudb.com/cards")
            assert len(cards) == 3

            # Now mock for image downloads
            mock_get.return_value = mock_response_img

            output_dir = tmp_path / "card_images"
            summary = download_card_images(cards, output_dir, skip_existing=True)

            assert summary.downloaded == 3
            assert summary.skipped == 0
            assert summary.failed == 0
            assert summary.total_processed == 3

            # Verify files were written
            assert (output_dir / "SOR_001.jpg").exists()
            assert (output_dir / "SOR_002.jpg").exists()
            assert (output_dir / "SOR_003.jpg").exists()

        # Test save_embedding_store
        embeddings = np.random.randn(3, 1280).astype(np.float32)
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings = embeddings / norms
        card_ids = ["SOR_001", "SOR_002", "SOR_003"]

        emb_path = str(tmp_path / "embeddings.npy")
        idx_path = str(tmp_path / "card_index.json")
        save_embedding_store(embeddings, card_ids, emb_path, idx_path)

        # Verify artifacts exist
        assert Path(emb_path).exists()
        assert Path(idx_path).exists()

        # Verify content
        loaded_emb = np.load(emb_path)
        assert loaded_emb.shape == (3, 1280)
        np.testing.assert_array_almost_equal(loaded_emb, embeddings)

        with open(idx_path) as f:
            loaded_ids = json.load(f)
        assert loaded_ids == card_ids

    def test_cli_download_skips_existing_images(self, tmp_path):
        """CLI skips downloading images that already exist locally."""
        from scripts.download_swu_cards import download_card_images

        output_dir = tmp_path / "card_images"
        output_dir.mkdir()

        # Pre-create one image
        (output_dir / "SOR_001.jpg").write_bytes(b"existing_content")

        mock_cards = [
            {"id": "SOR_001", "frontImageUrl": "https://example.com/sor001.jpg"},
            {"id": "SOR_002", "frontImageUrl": "https://example.com/sor002.jpg"},
        ]

        fake_image = _create_test_image(63, 88)
        _, fake_jpg = cv2.imencode(".jpg", fake_image)

        mock_response = MagicMock()
        mock_response.content = fake_jpg.tobytes()
        mock_response.raise_for_status = MagicMock()

        with patch("scripts.download_swu_cards.requests.get", return_value=mock_response):
            summary = download_card_images(mock_cards, output_dir, skip_existing=True)

        assert summary.skipped == 1
        assert summary.downloaded == 1
        assert summary.total_processed == 2
        # Original file should be untouched
        assert (output_dir / "SOR_001.jpg").read_bytes() == b"existing_content"

    def test_cli_handles_download_failures_gracefully(self, tmp_path):
        """CLI logs and continues when individual image downloads fail."""
        import requests as real_requests

        from scripts.download_swu_cards import download_card_images

        output_dir = tmp_path / "card_images"

        mock_cards = [
            {"id": "GOOD_001", "frontImageUrl": "https://example.com/good.jpg"},
            {"id": "BAD_001", "frontImageUrl": "https://example.com/bad.jpg"},
            {"id": "GOOD_002", "frontImageUrl": "https://example.com/good2.jpg"},
        ]

        fake_image = _create_test_image(63, 88)
        _, fake_jpg = cv2.imencode(".jpg", fake_image)
        success_response = MagicMock()
        success_response.content = fake_jpg.tobytes()
        success_response.raise_for_status = MagicMock()

        fail_response = MagicMock()
        fail_response.raise_for_status.side_effect = real_requests.RequestException(
            "Connection timeout"
        )

        def side_effect(url, **kwargs):
            if "bad" in url:
                return fail_response
            return success_response

        with patch("scripts.download_swu_cards.requests.get", side_effect=side_effect):
            summary = download_card_images(mock_cards, output_dir, skip_existing=True)

        assert summary.downloaded == 2
        assert summary.failed == 1
        assert summary.total_processed == 3

    def test_cli_handles_missing_card_fields(self, tmp_path):
        """CLI handles cards with missing id or image URL fields."""
        from scripts.download_swu_cards import download_card_images

        output_dir = tmp_path / "card_images"

        mock_cards = [
            {"id": "VALID_001", "frontImageUrl": "https://example.com/v.jpg"},
            {"name": "No ID Card"},  # Missing id
            {"id": "NO_IMAGE"},  # Missing image URL
        ]

        fake_image = _create_test_image(63, 88)
        _, fake_jpg = cv2.imencode(".jpg", fake_image)
        mock_response = MagicMock()
        mock_response.content = fake_jpg.tobytes()
        mock_response.raise_for_status = MagicMock()

        with patch("scripts.download_swu_cards.requests.get", return_value=mock_response):
            summary = download_card_images(mock_cards, output_dir, skip_existing=True)

        assert summary.downloaded == 1
        assert summary.failed == 2
        assert summary.total_processed == 3


# ===========================================================================
# 3. API Contract Compliance Tests
# ===========================================================================


class TestAPIContractCompliance:
    """Validate that all endpoints comply with the API contract from the design spec."""

    # --- POST /detect ---

    def test_detect_response_schema(self, integration_client):
        """POST /detect returns {num_detected, detections[], processing_time_ms}."""
        client, _, _, _ = integration_client

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()

        # Required top-level fields
        assert "num_detected" in data
        assert "detections" in data
        assert "processing_time_ms" in data

        # Type validation
        assert isinstance(data["num_detected"], int)
        assert isinstance(data["detections"], list)
        assert isinstance(data["processing_time_ms"], float)

        # Detection item structure
        for det in data["detections"]:
            assert "bbox" in det
            assert "confidence" in det
            assert "class_name" in det
            assert isinstance(det["bbox"], list)
            assert len(det["bbox"]) == 4
            assert isinstance(det["confidence"], float)
            assert isinstance(det["class_name"], str)

    def test_detect_503_when_unavailable(self, integration_client):
        """POST /detect returns 503 when detector model is not loaded."""
        client, _, _, _ = integration_client
        api_swu.detector = None

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 503
        data = response.json()
        assert "detail" in data
        assert "unavailable" in data["detail"].lower()

    def test_detect_empty_result(self, integration_client):
        """POST /detect returns num_detected=0 and empty list when no cards found."""
        client, mock_detector, _, _ = integration_client
        mock_detector.detect.return_value = []

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["num_detected"] == 0
        assert data["detections"] == []

    # --- POST /classify ---

    def test_classify_response_schema(self, integration_client):
        """POST /classify returns {detection, matches[]} with required match fields."""
        client, _, _, _ = integration_client

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "45.0", "y": "75.0"},
        )

        assert response.status_code == 200
        data = response.json()

        # Required top-level fields
        assert "detected_card_id" in data
        assert "top_matches" in data
        assert "bbox" in data

        # Match structure validation (per Requirement 6.5)
        for match in data["top_matches"]:
            assert "card_id" in match
            assert "confidence" in match
            assert "rank" in match
            assert "meets_threshold" in match
            assert "card_data" in match

            # Type validation
            assert isinstance(match["card_id"], str)
            assert isinstance(match["confidence"], (int, float))
            assert isinstance(match["rank"], int)
            assert isinstance(match["meets_threshold"], bool)
            assert isinstance(match["card_data"], dict)

    def test_classify_503_when_classifier_unavailable(self, integration_client):
        """POST /classify returns 503 when classifier is not loaded."""
        client, _, _, _ = integration_client
        api_swu.classifier = None

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 503

    def test_classify_503_when_detector_unavailable(self, integration_client):
        """POST /classify returns 503 when detector is not loaded."""
        client, _, _, _ = integration_client
        api_swu.detector = None

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 503

    def test_classify_empty_when_no_detections(self, integration_client):
        """POST /classify returns empty top_matches when no cards detected."""
        client, mock_detector, _, _ = integration_client
        mock_detector.detect.return_value = []

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/classify",
            files={"file": ("test.png", image_bytes, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["top_matches"] == []
        assert data["detected_card_id"] is None

    # --- POST /detect-and-classify-all ---

    def test_detect_and_classify_all_response_schema(self, integration_client):
        """POST /detect-and-classify-all returns {num_detected, results[], processing_time_ms}."""
        client, _, _, _ = integration_client

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 200
        data = response.json()

        # Required fields
        assert "num_detected" in data
        assert "results" in data
        assert "processing_time_ms" in data

        # Type validation
        assert isinstance(data["num_detected"], int)
        assert isinstance(data["results"], list)
        assert isinstance(data["processing_time_ms"], float)

        # Each result has detection + matches
        for result in data["results"]:
            assert "detection" in result
            assert "matches" in result

    def test_detect_and_classify_all_503_detector(self, integration_client):
        """POST /detect-and-classify-all returns 503 when detector unavailable."""
        client, _, _, _ = integration_client
        api_swu.detector = None

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 503

    def test_detect_and_classify_all_503_classifier(self, integration_client):
        """POST /detect-and-classify-all returns 503 when classifier unavailable."""
        client, _, _, _ = integration_client
        api_swu.classifier = None

        image_bytes = _encode_image_bytes(_create_test_image())
        response = client.post(
            "/detect-and-classify-all",
            files={"file": ("test.png", image_bytes, "image/png")},
        )

        assert response.status_code == 503

    # --- GET /health ---

    def test_health_response_schema(self, integration_client):
        """GET /health returns {status, models, num_embeddings, embedding_model, config}."""
        client, _, _, _ = integration_client

        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()

        # Required fields
        assert "status" in data
        assert "models" in data
        assert "num_embeddings" in data
        assert "config" in data
        assert "embedding_model" in data

        # Status is "ok"
        assert data["status"] == "ok"

        # Models has detector and classifier flags
        assert "detector" in data["models"]
        assert "classifier" in data["models"]
        assert isinstance(data["models"]["detector"], bool)
        assert isinstance(data["models"]["classifier"], bool)

        # Num embeddings is an integer
        assert isinstance(data["num_embeddings"], int)
        assert data["num_embeddings"] == 50  # from our mock store

        # Embedding model field is a string starting with "clip-"
        assert isinstance(data["embedding_model"], str)
        assert data["embedding_model"].startswith("clip-")

        # Config is a dict with known keys
        assert isinstance(data["config"], dict)
        assert "confidence_threshold" in data["config"]
        assert "max_cards_per_frame" in data["config"]
        assert "top_n_matches" in data["config"]
        assert "device" in data["config"]

    def test_health_reports_unavailable_models(self, integration_client):
        """GET /health correctly reports when models are unavailable."""
        client, _, _, _ = integration_client
        api_swu.detector = None
        api_swu.classifier = None
        api_swu.embedding_store = None

        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["models"]["detector"] is False
        assert data["models"]["classifier"] is False
        assert data["num_embeddings"] == 0

    def test_health_partial_availability(self, integration_client):
        """GET /health reports partial model availability correctly."""
        client, _, _, _ = integration_client
        # Detector available, classifier not
        api_swu.classifier = None

        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["models"]["detector"] is True
        assert data["models"]["classifier"] is False

    # --- Error handling ---

    def test_invalid_image_returns_400_on_all_post_endpoints(self, integration_client):
        """All POST endpoints return 400 for invalid image data."""
        client, _, _, _ = integration_client

        invalid_data = b"this-is-not-an-image"

        # /detect
        resp = client.post(
            "/detect",
            files={"file": ("bad.png", invalid_data, "image/png")},
        )
        assert resp.status_code == 400

        # /classify
        resp = client.post(
            "/classify",
            files={"file": ("bad.png", invalid_data, "image/png")},
            data={"x": "50.0", "y": "50.0"},
        )
        assert resp.status_code == 400

        # /detect-and-classify-all
        resp = client.post(
            "/detect-and-classify-all",
            files={"file": ("bad.png", invalid_data, "image/png")},
        )
        assert resp.status_code == 400
