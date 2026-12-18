"""Tests for the FastSAM-based card segmenter (model is mocked)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import api_swu
import card_segmenter as cs

FRAME_W, FRAME_H = 1920, 1080


def _rect(cx, cy, w, h, angle=0.0):
    """Polygon (many points) of a rotated rectangle, like a mask outline."""
    box = cv2.boxPoints(((cx, cy), (w, h), angle))
    pts = []
    for i in range(4):
        a, b = box[i], box[(i + 1) % 4]
        for t in np.linspace(0, 1, 10, endpoint=False):
            pts.append(a + (b - a) * t)
    return np.array(pts, np.float32)


CARD = _rect(900, 500, 180, 251)  # portrait card, 0.716
ART = _rect(900, 450, 160, 112)  # artwork box inside the card
MAT = _rect(900, 500, 900, 700)  # big playmat region (too large)
LEADER = _rect(1400, 500, 251, 180, 12)  # landscape, rotated


class TestCardCandidates:
    def test_picks_whole_card_and_drops_artwork_box(self):
        dets = cs.card_candidates([ART, CARD, MAT], 900, 450, FRAME_W, FRAME_H)
        assert len(dets) == 1  # the artwork box inside the card is not a candidate
        x1, y1, x2, y2 = dets[0]["bbox"]
        assert (x2 - x1, y2 - y1) == pytest.approx((180, 251), abs=3)

    def test_landscape_artwork_box_of_portrait_card_is_dropped(self):
        # Leader unit side: portrait card whose artwork box is landscape-shaped.
        card = _rect(1100, 980, 230, 320)
        art = _rect(1100, 925, 225, 190)
        dets = cs.card_candidates([card, art], 1100, 925, FRAME_W, FRAME_H)
        assert len(dets) == 1
        x1, y1, x2, y2 = dets[0]["bbox"]
        assert (y2 - y1) == pytest.approx(320, abs=3)

    def test_click_near_card_edge_still_finds_it(self):
        dets = cs.card_candidates([CARD], 900 - 85, 500 + 120, FRAME_W, FRAME_H)
        assert len(dets) == 1

    def test_ignores_masks_not_under_click(self):
        assert cs.card_candidates([CARD], 1300, 900, FRAME_W, FRAME_H) == []

    def test_rejects_region_larger_than_a_card(self):
        assert cs.card_candidates([MAT], 900, 500, FRAME_W, FRAME_H) == []

    def test_rejects_non_card_shapes(self):
        square = _rect(900, 500, 200, 200)
        strip = _rect(900, 500, 400, 60)
        assert cs.card_candidates([square, strip], 900, 500, FRAME_W, FRAME_H) == []

    def test_landscape_rotated_card(self):
        dets = cs.card_candidates([LEADER], 1400, 500, FRAME_W, FRAME_H)
        assert len(dets) == 1
        assert len(dets[0]["quad"]) == 4


class TestMaskToQuad:
    def test_recovers_trapezoid_corners_of_tilted_card(self):
        trap = np.array([[100, 100], [280, 110], [300, 360], [90, 350]], np.float32)
        quad = cs.mask_to_quad(trap)
        for corner in trap:
            assert np.min(np.linalg.norm(quad - corner, axis=1)) < 3

    def test_rounded_corners_still_give_four_points(self):
        img = np.zeros((400, 400), np.uint8)
        cv2.rectangle(img, (100, 60), (280, 311), 255, -1)
        img = cv2.GaussianBlur(img, (31, 31), 0)  # rounds the corners
        contours, _ = cv2.findContours((img > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        quad = cs.mask_to_quad(contours[0].reshape(-1, 2))
        assert quad.shape == (4, 2)


class TestFindCardsAt:
    @pytest.fixture(autouse=True)
    def _full_res(self, monkeypatch):
        # These mocks return polygons in ROI pixels: segment at full resolution.
        monkeypatch.setattr(cs, "SEGMENT_MAX_SIDE", 100000)

    def test_downscaled_segmentation_maps_back_to_frame(self, monkeypatch):
        monkeypatch.setattr(cs, "SEGMENT_MAX_SIDE", 486)  # ROI 972px -> half size
        image = np.zeros((FRAME_H, FRAME_W, 3), np.uint8)
        x, y = 900, 500
        half = int(FRAME_H * cs.ROI_HALF)
        seen = []

        def model(roi, **kw):
            seen.append(roi.shape[:2])
            return [SimpleNamespace(masks=SimpleNamespace(xy=[(CARD - [x - half, y - half]) * 0.5]))]

        seg = self._segmenter([])
        seg.model = MagicMock(side_effect=model)
        dets = seg.find_cards_at(image, x, y)
        assert max(seen[0]) <= 486
        x1, y1, x2, y2 = dets[0]["bbox"]
        assert (x2 - x1, y2 - y1) == pytest.approx((180, 251), abs=4)
        assert ((x1 + x2) / 2, (y1 + y2) / 2) == pytest.approx((900, 500), abs=3)

    def _segmenter(self, polygons_in_roi):
        seg = object.__new__(cs.CardSegmenter)
        seg.imgsz, seg.device = 640, "cpu"
        masks = SimpleNamespace(xy=polygons_in_roi)
        seg.model = MagicMock(return_value=[SimpleNamespace(masks=masks)])
        return seg

    def test_maps_roi_polygons_back_to_frame(self):
        image = np.zeros((FRAME_H, FRAME_W, 3), np.uint8)
        x, y = 900, 500
        half = int(FRAME_H * cs.ROI_HALF)
        roi_card = CARD - [x - half, y - half]
        seg = self._segmenter([roi_card])
        dets = seg.find_cards_at(image, x, y)
        assert len(dets) == 1
        x1, y1, x2, y2 = dets[0]["bbox"]
        assert (x1 + x2) / 2 == pytest.approx(900, abs=2)
        assert (y1 + y2) / 2 == pytest.approx(500, abs=2)
        assert seg.model.call_count == 1  # found in the window, no full-frame pass

    def test_big_card_close_to_camera_found_in_full_frame_pass(self):
        # Card fills ~75% of the frame height (camera close to the table).
        big = _rect(700, 540, 580, 810)
        seg = object.__new__(cs.CardSegmenter)
        seg.imgsz, seg.device = 640, "cpu"

        def model(roi, **kw):
            full = roi.shape[:2] == (FRAME_H, FRAME_W)
            return [SimpleNamespace(masks=SimpleNamespace(xy=[big] if full else []))]

        seg.model = MagicMock(side_effect=model)
        dets = seg.find_cards_at(np.zeros((FRAME_H, FRAME_W, 3), np.uint8), 650, 700)
        assert len(dets) == 1
        x1, y1, x2, y2 = dets[0]["bbox"]
        assert (y2 - y1) == pytest.approx(810, abs=4)
        assert seg.model.call_count == 2

    def test_big_card_only_allowed_in_close_mode(self):
        big = _rect(700, 540, 580, 810)
        assert cs.card_candidates([big], 700, 540, FRAME_W, FRAME_H) == []
        assert len(cs.card_candidates([big], 700, 540, FRAME_W, FRAME_H, close=True)) == 1

    def test_clipped_card_in_window_is_not_trusted(self):
        # The window cuts a big card: pass 1 polygon touches the window edge.
        assert cs._touches_window([100, 100, 500, 700], (100, 50, 900, 850), FRAME_W, FRAME_H)
        assert not cs._touches_window([200, 100, 500, 700], (100, 50, 900, 850), FRAME_W, FRAME_H)
        # Window edges that are frame edges do not count.
        assert not cs._touches_window([0, 0, 500, 700], (0, 0, 900, 850), FRAME_W, FRAME_H)

    def test_no_masks(self):
        seg = self._segmenter([])
        seg.model.return_value = [SimpleNamespace(masks=None)]
        assert seg.find_cards_at(np.zeros((FRAME_H, FRAME_W, 3), np.uint8), 10, 10) == []

    def test_click_outside_image(self):
        assert self._segmenter([CARD]).find_cards_at(np.zeros((100, 100, 3), np.uint8), 500, 500) == []

    def test_model_error_returns_empty(self):
        seg = self._segmenter([])
        seg.model.side_effect = RuntimeError("boom")
        assert seg.find_cards_at(np.zeros((FRAME_H, FRAME_W, 3), np.uint8), 900, 500) == []

    def test_missing_weights(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            cs.CardSegmenter(weights=str(tmp_path / "nope.pt"))


class TestClassifyUsesSegmenter:
    def test_segmented_card_is_used_and_windows_skipped(self, monkeypatch):
        detector, classifier, segmenter = MagicMock(), MagicMock(), MagicMock()
        classifier.is_available = True
        detector.detect.return_value = []
        quad = [[860, 380], [940, 380], [940, 492], [860, 492]]
        segmenter.find_cards_at.return_value = [
            {"bbox": [860, 380, 940, 492], "confidence": 0.95, "class_name": "card_segment", "quad": quad}
        ]
        calls = []

        def classify(crop, top_n):
            calls.append(crop.shape[:2])
            return [
                {
                    "card_id": "leia",
                    "canonical_id": "leia",
                    "confidence": 0.8,
                    "rank": 1,
                    "meets_threshold": True,
                    "card_data": {"name": "Leia Organa"},
                }
            ]

        classifier.classify.side_effect = classify
        png = cv2.imencode(".png", np.zeros((FRAME_H, FRAME_W, 3), np.uint8))[1].tobytes()
        with TestClient(api_swu.app, raise_server_exceptions=False) as client:
            monkeypatch.setattr(api_swu, "detector", detector)
            monkeypatch.setattr(api_swu, "classifier", classifier)
            monkeypatch.setattr(api_swu, "segmenter", segmenter)
            r = client.post(
                "/classify",
                files={"file": ("f.png", png, "image/png")},
                data={"x": str(880 / FRAME_W), "y": str(400 / FRAME_H)},
            )

        data = r.json()
        assert data["detected_card_id"] == "leia"
        assert data["quad"] == quad
        assert data["bbox"] == {"x1": 860, "y1": 380, "x2": 940, "y2": 492}
        assert len(calls) == 1  # only the segmented card, no blind windows
        detector.find_card_at.assert_not_called()

    def test_click_off_card_returns_not_recognised_without_blind_search(self, monkeypatch):
        detector, classifier, segmenter = MagicMock(), MagicMock(), MagicMock()
        classifier.is_available = True
        # YOLO sees a neighbouring card, but the click is not on it.
        detector.detect.return_value = [{"bbox": [100, 100, 300, 380], "confidence": 0.9}]
        detector.find_card_at.return_value = []
        # Tilted neighbour: its bbox covers the click, its outline does not.
        detector.detect_by_contour.return_value = [
            {"bbox": [500, 300, 800, 700], "quad": [[650, 300], [800, 450], [650, 700], [500, 450]]}
        ]
        segmenter.find_cards_at.return_value = []
        png = cv2.imencode(".png", np.zeros((FRAME_H, FRAME_W, 3), np.uint8))[1].tobytes()
        with TestClient(api_swu.app, raise_server_exceptions=False) as client:
            monkeypatch.setattr(api_swu, "detector", detector)
            monkeypatch.setattr(api_swu, "classifier", classifier)
            monkeypatch.setattr(api_swu, "segmenter", segmenter)
            r = client.post(
                "/classify",
                files={"file": ("f.png", png, "image/png")},
                data={"x": str(510 / FRAME_W), "y": str(310 / FRAME_H)},
            )

        assert r.json()["detected_card_id"] is None
        classifier.classify.assert_not_called()
