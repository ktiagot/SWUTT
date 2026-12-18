"""Tests for OCR pre-processing and the pipeline fallback contract."""

from unittest.mock import MagicMock

import numpy as np
import pytest

from ocr_engine import OCREngine, preprocess_for_ocr
from ocr_pipeline import OCRRecognitionPipeline
from swu_config import OCR_MIN_CONFIDENCE


class TestPreprocessForOcr:
    def test_small_region_is_upscaled_to_grayscale(self):
        out = preprocess_for_ocr(np.full((30, 200, 3), 127, dtype=np.uint8))
        assert out.ndim == 2
        assert out.shape[0] == 96
        assert out.shape[1] == 640

    def test_tall_region_is_not_upscaled(self):
        out = preprocess_for_ocr(np.full((120, 300, 3), 127, dtype=np.uint8))
        assert out.shape == (120, 300)

    @pytest.mark.parametrize("bad", [None, np.zeros((0, 0, 3), dtype=np.uint8)])
    def test_invalid_input_passthrough(self, bad):
        assert preprocess_for_ocr(bad) is bad


class TestExtractTextFiltering:
    def _engine(self, results):
        engine = object.__new__(OCREngine)
        engine._available = True
        engine._reader = MagicMock()
        engine._reader.readtext.return_value = results
        return engine

    def test_drops_low_confidence_and_strips_text(self):
        high = OCR_MIN_CONFIDENCE + 0.4
        low = OCR_MIN_CONFIDENCE / 2
        engine = self._engine([
            (None, "  Luke Skywalker ", high),
            (None, "noise", low),
            (None, "   ", high),
        ])
        assert engine.extract_text(np.zeros((40, 100, 3), dtype=np.uint8)) == ["Luke Skywalker"]

    def test_orders_by_confidence(self):
        engine = self._engine([(None, "second", 0.5), (None, "first", 0.9)])
        assert engine.extract_text(np.zeros((40, 100, 3), dtype=np.uint8)) == ["first", "second"]


class TestPipelineFallbackContract:
    """classify() returns a list of matches; the pipeline must use the top one."""

    def _pipeline(self, classifier):
        return OCRRecognitionPipeline(
            ocr_engine=MagicMock(), classifier=classifier, swu_api_client=MagicMock()
        )

    def test_handle_fallback_uses_top_match(self):
        classifier = MagicMock()
        classifier.classify.return_value = [
            {"card_id": "A", "confidence": 0.91, "card_data": {"name": "A"}},
            {"card_id": "B", "confidence": 0.50, "card_data": {}},
        ]
        result = self._pipeline(classifier).handle_fallback(np.zeros((50, 40, 3), dtype=np.uint8))
        assert (result.card_id, result.confidence, result.method) == ("A", 0.91, "embedding_fallback")
        assert result.card_data == {"name": "A"}

    def test_handle_fallback_without_matches(self):
        classifier = MagicMock()
        classifier.classify.return_value = []
        result = self._pipeline(classifier).handle_fallback(np.zeros((50, 40, 3), dtype=np.uint8))
        assert result.card_id == ""
        assert result.confidence == 0.0

    def test_multi_scale_prefers_scale_with_best_embedding_confidence(self):
        classifier = MagicMock()
        classifier.classify.side_effect = [
            [{"card_id": "x", "confidence": 0.2, "card_data": {}}],
            [{"card_id": "x", "confidence": 0.9, "card_data": {}}],
            [{"card_id": "x", "confidence": 0.4, "card_data": {}}],
            [{"card_id": "FINAL", "confidence": 0.88, "card_data": {}}],
        ]
        pipeline = self._pipeline(classifier)
        pipeline.ocr_engine.extract_text.return_value = []

        frame = np.zeros((400, 300, 3), dtype=np.uint8)
        result = pipeline.recognize(
            card_crop=frame, frame=frame, click_x=150, click_y=200, yolo_detected=False
        )

        assert result.card_id == "FINAL"
        assert classifier.classify.call_count == 4
        scale_2_crop = classifier.classify.call_args_list[1].args[0]
        fallback_crop = classifier.classify.call_args_list[3].args[0]
        assert np.array_equal(scale_2_crop, fallback_crop)
