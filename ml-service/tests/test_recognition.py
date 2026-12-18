"""Unit tests for recognition.CardRecognizer and the /classify response builder."""

from unittest.mock import MagicMock

import numpy as np

from recognition import NO_DETECTION, CardRecognizer, build_classify_response, click_inside_quad

FRAME = np.zeros((1080, 1920, 3), np.uint8)
QUAD = [[860, 380], [940, 380], [940, 492], [860, 492]]
OUTLINE = {"bbox": [860, 380, 940, 492], "confidence": 0.9, "class_name": "card_segment", "quad": QUAD}


def _match(card_id, confidence, **extra):
    return [
        {
            "card_id": card_id,
            "canonical_id": card_id,
            "confidence": confidence,
            "rank": 1,
            "meets_threshold": confidence >= 0.75,
            "card_data": {"name": card_id},
            **extra,
        }
    ]


def _classifier(fn):
    clf = MagicMock()
    clf.classify.side_effect = fn
    return clf


class TestCandidateCrops:
    def test_segmented_outline_skips_contours_and_windows(self):
        segmenter, detector = MagicMock(), MagicMock()
        segmenter.find_cards_at.return_value = [OUTLINE]
        rec = CardRecognizer(classifier=MagicMock(), detector=detector, segmenter=segmenter)
        crops = rec.candidate_crops(FRAME, [], 900, 430)
        assert [d["class_name"] for _, d in crops] == ["card_segment"]
        detector.find_card_at.assert_not_called()

    def test_segmenter_miss_means_no_blind_windows(self):
        segmenter, detector = MagicMock(), MagicMock()
        segmenter.find_cards_at.return_value = []
        detector.find_card_at.return_value = []
        rec = CardRecognizer(classifier=MagicMock(), detector=detector, segmenter=segmenter)
        assert rec.candidate_crops(FRAME, [], 100, 100) == []

    def test_without_segmenter_tries_windows_in_both_orientations(self):
        detector = MagicMock()
        detector.find_card_at.return_value = []
        rec = CardRecognizer(classifier=MagicMock(), detector=detector, multi_scale_ratios=(0.2, 0.3))
        kinds = [d["class_name"] for _, d in rec.candidate_crops(FRAME, [], 900, 500)]
        assert kinds == ["card_window"] * 4

    def test_failing_finder_does_not_break_recognition(self):
        segmenter = MagicMock()
        segmenter.find_cards_at.side_effect = RuntimeError("boom")
        rec = CardRecognizer(classifier=MagicMock(), segmenter=segmenter)
        assert rec.candidate_crops(FRAME, [OUTLINE], 900, 430)[0][1] is OUTLINE

    def test_click_outside_frame(self):
        rec = CardRecognizer(classifier=MagicMock())
        assert rec.candidate_crops(FRAME, [], 5000, 5000) == []


class TestIdentify:
    def test_confident_outline_stops_search(self):
        detector = MagicMock()
        detector.find_card_at.return_value = []
        clf = _classifier(lambda crop, top_n: _match("leia", 0.9))
        rec = CardRecognizer(classifier=clf, detector=detector)
        trace = []
        matches, det = rec.identify(FRAME, 900, 430, detections=[OUTLINE], trace=trace)
        assert matches[0]["card_id"] == "leia" and det is OUTLINE
        assert clf.classify.call_count == 1 and len(trace) == 1

    def test_nothing_classified_returns_none(self):
        rec = CardRecognizer(classifier=_classifier(lambda crop, top_n: []))
        assert rec.identify(FRAME, 900, 430) is None


class TestResponse:
    def test_not_recognised(self):
        r = build_classify_response([], NO_DETECTION, 12.345)
        assert r["detected_card_id"] is None and r["top_matches"] == [] and r["processing_time_ms"] == 12.35

    def test_verified_back_side(self):
        r = build_classify_response(_match("L", 0.9, side="back", verified=True), OUTLINE)
        assert r["detected_card_id"] == "L"
        assert r["detected_side"] == "back"
        assert r["method"] == "artwork_verified"
        assert r["quad"] == QUAD
        assert r["top_matches"][0]["side"] == "back"

    def test_unverified_is_plain_artwork(self):
        assert build_classify_response(_match("x", 0.6), OUTLINE)["method"] == "artwork"


def test_click_inside_quad():
    diamond = [[650, 300], [800, 450], [650, 700], [500, 450]]
    assert click_inside_quad(diamond, 650, 450)
    assert not click_inside_quad(diamond, 510, 310)  # inside the bbox, outside the card
    assert click_inside_quad(None, 0, 0)
