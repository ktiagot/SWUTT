"""Tests for SIFT/homography verification and the classifier re-ranking."""

from pathlib import Path

import cv2
import numpy as np

import card_verifier as cv_mod
from classify_swu import CardCatalog, SWUCardClassifier


def _texture(seed, size=(400, 286)):
    rng = np.random.default_rng(seed)
    img = np.zeros((*size, 3), np.uint8)
    for _ in range(120):
        c = tuple(int(v) for v in rng.integers(0, 255, 3))
        p = tuple(int(v) for v in (rng.integers(0, size[1]), rng.integers(0, size[0])))
        cv2.circle(img, p, int(rng.integers(3, 25)), c, -1)
        q = tuple(int(v) for v in (rng.integers(0, size[1]), rng.integers(0, size[0])))
        cv2.line(img, p, q, c, int(rng.integers(1, 4)))
    return img


def _webcam(img):
    """Perspective, rotation, blur, washed-out exposure."""
    h, w = img.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[12, 8], [w - 5, 0], [w - 15, h - 6], [0, h - 14]])
    out = cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, dst), (w, h))
    out = cv2.GaussianBlur(out, (0, 0), 1.0)
    out = cv2.convertScaleAbs(out, alpha=0.6, beta=80)
    return np.ascontiguousarray(np.rot90(out))


def _verifier(tmp_path: Path, images: dict):
    for cid, img in images.items():
        cv2.imwrite(str(tmp_path / f"{cid}.png"), img)
    return cv_mod.CardVerifier(lambda cid: tmp_path / f"{cid}.png")


class TestCardVerifier:
    def test_right_card_gets_many_more_inliers(self, tmp_path):
        refs = {f"c{i}": _texture(i) for i in range(4)}
        v = _verifier(tmp_path, refs)
        scores = dict(v.verify(_webcam(refs["c2"]), ["c0", "c1", "c3", "c2"]))
        assert scores["c2"] >= cv_mod.MIN_INLIERS
        assert scores["c2"] > 3 * max(scores["c0"], scores["c1"], scores["c3"])

    def test_stops_after_clear_match(self, tmp_path):
        refs = {f"c{i}": _texture(i) for i in range(3)}
        v = _verifier(tmp_path, refs)
        out = v.verify(_webcam(refs["c0"]), ["c0", "c1", "c2"])
        assert [c for c, _ in out] == ["c0"]

    def test_missing_image_and_tiny_crop(self, tmp_path):
        v = _verifier(tmp_path, {"a": _texture(1)})
        assert v.verify(_texture(1), ["missing"]) == [("missing", 0)]
        assert v.verify(np.zeros((10, 10, 3), np.uint8), ["a"]) == []


class _FakeVerifier:
    def __init__(self, scores):
        self.scores = scores

    def verify(self, crop, ids):
        return [(c, self.scores.get(c, 0)) for c in ids]


def _classifier(card_ids, sims, catalog=None):
    clf = object.__new__(SWUCardClassifier)
    store = type("S", (), {})()
    store.card_ids = card_ids
    store.embeddings = np.eye(len(card_ids), dtype=np.float32)
    store.is_available = True
    clf.store = store
    clf._available = True
    clf.lowres_embeddings = None
    clf.art_embeddings = None
    clf.catalog = catalog or CardCatalog()
    q = np.asarray(sims, np.float32)[None, :]
    clf._embed_views = lambda views: np.repeat(q, len(views), axis=0)
    return clf


class TestClassifierRerank:
    def test_verified_card_moves_to_top(self):
        clf = _classifier(["a", "b", "c"], [0.80, 0.78, 0.70])
        clf.verifier = _FakeVerifier({"c": 150, "a": 20})
        m = clf.classify(np.zeros((50, 40, 3), np.uint8), top_n=3)
        assert [x["card_id"] for x in m] == ["c", "a", "b"]
        assert m[0]["confidence"] >= 0.80

    def test_ambiguous_verification_keeps_clip_order(self):
        clf = _classifier(["a", "b", "c"], [0.80, 0.78, 0.70])
        clf.verifier = _FakeVerifier({"c": 60, "b": 50})
        m = clf.classify(np.zeros((50, 40, 3), np.uint8), top_n=3)
        assert [x["card_id"] for x in m] == ["a", "b", "c"]

    def test_base_printing_is_checked_too(self):
        cat = CardCatalog()
        cat.cards = {"alt": {"canonical_id": "base"}, "base": {"canonical_id": "base"}, "x": {}}
        clf = _classifier(["x", "alt", "base"], [0.80, 0.75, 0.40], cat)
        verifier = _FakeVerifier({"base": 140})
        seen = []
        verifier.verify = lambda crop, ids: (seen.extend(ids), [(c, {"base": 140}.get(c, 0)) for c in ids])[1]
        clf.verifier = verifier
        m = clf.classify(np.zeros((50, 40, 3), np.uint8), top_n=2)
        assert "base" in seen
        assert m[0]["canonical_id"] == "base"

    def test_back_side_reports_front_card_id(self):
        cat = CardCatalog()
        cat.cards = {"L_back": {"front_id": "L", "canonical_id": "L"}, "L": {"canonical_id": "L"}}
        clf = _classifier(["L", "L_back"], [0.5, 0.9], cat)
        m = clf.classify(np.zeros((50, 40, 3), np.uint8), top_n=1)
        assert m[0]["card_id"] == "L"
        assert m[0]["side"] == "back"
        assert m[0]["card_data"]["front_id"] == "L"

    def test_front_side_by_default(self):
        clf = _classifier(["a"], [0.9])
        assert clf.classify(np.zeros((50, 40, 3), np.uint8), top_n=1)[0]["side"] == "front"
