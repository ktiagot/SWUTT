"""Tests for artwork-based identification: rotations, printing grouping, BGR handling,
and crop candidate selection in the /classify endpoint."""

import json
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi.testclient import TestClient

import api_swu
from classify_swu import CardCatalog, SWUCardClassifier


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


def _classifier(card_ids, embeddings, catalog=None):
    """Classifier with a fake store; compute_embedding is patched per test."""
    clf = object.__new__(SWUCardClassifier)
    clf.store = MagicMock()
    clf.store.is_available = True
    clf.store.card_ids = list(card_ids)
    clf.store.embeddings = np.stack([_unit(e) for e in embeddings])
    clf.catalog = catalog or CardCatalog(None)
    clf._available = True
    clf.device = "cpu"
    return clf


class TestCardCatalog:
    def test_loads_and_resolves_canonical_ids(self, tmp_path):
        path = tmp_path / "catalog.json"
        path.write_text(
            json.dumps(
                {
                    "base": {"name": "Admiral Ackbar", "canonical_id": "base"},
                    "prestige": {"name": "Admiral Ackbar", "canonical_id": "base"},
                }
            )
        )
        cat = CardCatalog(str(path))
        assert cat.canonical_id("prestige") == "base"
        assert cat.get("prestige")["name"] == "Admiral Ackbar"

    def test_unknown_id_is_its_own_canonical(self):
        assert CardCatalog(None).canonical_id("x") == "x"

    def test_missing_file_gives_empty_catalog(self, tmp_path):
        assert CardCatalog(str(tmp_path / "nope.json")).cards == {}


class TestClassifyRotations:
    def test_matches_card_seen_upside_down(self):
        """The best orientation wins, so a rotated card still matches."""
        clf = _classifier(["target", "other"], [[1, 0, 0], [0, 1, 0]])
        # Only the 180-degree view of the crop looks like "target".
        views = iter([_unit([0, 0, 1]), _unit([0, 0, 1]), _unit([1, 0, 0]), _unit([0, 0, 1])])
        clf.compute_embedding = MagicMock(side_effect=lambda img, bgr=False: next(views))

        results = clf.classify(np.zeros((40, 30, 3), dtype=np.uint8), top_n=2, rotations=True)

        assert results[0]["card_id"] == "target"
        assert results[0]["confidence"] == pytest.approx(1.0)
        assert clf.compute_embedding.call_count == 4

    def test_rotations_can_be_disabled(self):
        clf = _classifier(["a"], [[1, 0]])
        clf.compute_embedding = MagicMock(return_value=_unit([1, 0]))
        clf.classify(np.zeros((40, 30, 3), dtype=np.uint8), rotations=False)
        assert clf.compute_embedding.call_count == 1

    def test_crops_are_embedded_as_bgr(self):
        clf = _classifier(["a"], [[1, 0]])
        clf.compute_embedding = MagicMock(return_value=_unit([1, 0]))
        clf.classify(np.zeros((40, 30, 3), dtype=np.uint8), rotations=False)
        assert clf.compute_embedding.call_args.kwargs["bgr"] is True


class TestClassifyGroupsPrintings:
    def test_top_n_are_distinct_cards_with_best_printing(self, tmp_path):
        path = tmp_path / "catalog.json"
        path.write_text(
            json.dumps(
                {
                    "ack-std": {"name": "Admiral Ackbar", "set": "ASH", "number": "110", "canonical_id": "ack-std"},
                    "ack-prestige": {
                        "name": "Admiral Ackbar",
                        "set": "ASH",
                        "number": "822",
                        "canonical_id": "ack-std",
                    },
                    "luke": {"name": "Luke Skywalker", "canonical_id": "luke"},
                }
            )
        )
        clf = _classifier(
            ["ack-std", "ack-prestige", "luke"],
            [[0.9, 0.1, 0], [1, 0, 0], [0.5, 0.5, 0]],
            catalog=CardCatalog(str(path)),
        )
        clf.compute_embedding = MagicMock(return_value=_unit([1, 0, 0]))

        results = clf.classify(np.zeros((40, 30, 3), dtype=np.uint8), top_n=5, rotations=False)

        assert [r["canonical_id"] for r in results] == ["ack-std", "luke"]
        assert results[0]["card_id"] == "ack-prestige"  # best-matching printing
        assert results[0]["card_data"]["number"] == "822"
        assert [r["rank"] for r in results] == [1, 2]


class TestComputeEmbeddingColorOrder:
    def test_bgr_is_converted_to_rgb(self):
        clf = _classifier(["a"], [[1, 0]])
        seen = {}

        def preprocess(pil_image):
            seen["pixel"] = pil_image.getpixel((0, 0))
            import torch

            return torch.zeros(3, 2, 2)

        clf.preprocess = preprocess
        clf.model = MagicMock()
        import torch

        clf.model.encode_image.return_value = torch.ones(1, 2)
        clf.store.validate_query_dim = lambda q: True

        bgr = np.zeros((20, 20, 3), dtype=np.uint8)
        bgr[:, :, 0] = 255  # pure blue in OpenCV BGR order
        clf.compute_embedding(bgr, bgr=True)
        assert seen["pixel"] == (0, 0, 255)


@pytest.fixture
def art_client():
    detector = MagicMock()
    classifier = MagicMock()
    classifier.is_available = True
    with TestClient(api_swu.app, raise_server_exceptions=False) as client:
        api_swu.detector = detector
        api_swu.classifier = classifier
        yield client, detector, classifier
    api_swu.detector = None
    api_swu.classifier = None


def _png(h=400, w=600):
    import cv2

    return cv2.imencode(".png", np.zeros((h, w, 3), dtype=np.uint8))[1].tobytes()


def _match(card_id, confidence):
    return [
        {
            "card_id": card_id,
            "canonical_id": card_id,
            "confidence": confidence,
            "rank": 1,
            "meets_threshold": confidence >= 0.75,
            "card_data": {"name": card_id},
        }
    ]


class TestClassifyEndpointArtwork:
    def test_picks_candidate_with_strongest_match(self, art_client):
        client, detector, classifier = art_client
        # Whole-frame contour detections (detector.detect) include the clicked card.
        detector.detect.return_value = [
            {
                "bbox": [250, 150, 330, 262],
                "confidence": 0.05,
                "class_name": "card_contour",
                "quad": [[250, 150], [330, 150], [330, 262], [250, 262]],
            },
        ]
        # First candidate (the card outline) matches strongly, windows weakly.
        classifier.classify.side_effect = lambda crop, top_n: (
            _match("ackbar", 0.93) if crop.shape[:2] == (448, 321) else _match("noise", 0.4)
        )

        r = client.post("/classify", files={"file": ("f.png", _png(), "image/png")}, data={"x": "0.48", "y": "0.5"})

        data = r.json()
        assert r.status_code == 200
        assert data["detected_card_id"] == "ackbar"
        assert data["bbox"] == {"x1": 250, "y1": 150, "x2": 330, "y2": 262}
        assert data["top_matches"][0]["canonical_id"] == "ackbar"

    def test_falls_back_to_windows_around_click(self, art_client):
        client, detector, classifier = art_client
        detector.detect.return_value = []
        detector.detect_by_contour.return_value = []
        calls = []

        def classify(crop, top_n):
            calls.append(crop.shape[:2])
            return _match("card", 0.5 + 0.01 * len(calls))

        classifier.classify.side_effect = classify
        r = client.post("/classify", files={"file": ("f.png", _png(), "image/png")}, data={"x": "0.5", "y": "0.5"})

        assert r.json()["detected_card_id"] == "card"
        # portrait + landscape window for every configured scale
        assert len(calls) == 2 * len(api_swu.MULTI_SCALE_RATIOS)

    def test_click_outside_frame_returns_empty(self, art_client):
        client, detector, classifier = art_client
        detector.detect.return_value = []
        detector.detect_by_contour.return_value = []
        r = client.post("/classify", files={"file": ("f.png", _png(), "image/png")}, data={"x": "5", "y": "5"})
        assert r.json()["detected_card_id"] is None
        classifier.classify.assert_not_called()
