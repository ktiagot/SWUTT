"""
Unit tests for OCREngine class.

**Validates: Requirements 1.2, 1.4, 8.3**

Tests cover:
- Successful initialization sets is_available = True
- Failed initialization logs warning and sets is_available = False
- extract_text returns ordered text strings from mocked EasyOCR reader
- Graceful error handling when readtext throws an exception
"""

import sys
import logging
from unittest.mock import MagicMock, patch

import numpy as np
import pytest


class TestOCREngineInitSuccess:
    """Test OCREngine successful initialization.

    **Validates: Requirements 1.2, 8.3**
    """

    def test_successful_init_sets_available_true(self):
        """When easyocr.Reader initializes without error, is_available should be True."""
        mock_reader = MagicMock()
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.return_value = mock_reader

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            # Remove cached module to force re-import
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)

        assert engine.is_available is True
        mock_easyocr.Reader.assert_called_once_with(["en"], gpu=False)

    def test_successful_init_stores_reader(self):
        """When initialization succeeds, the internal reader should be set."""
        mock_reader = MagicMock()
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.return_value = mock_reader

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)

        assert engine._reader is mock_reader

    def test_successful_init_logs_info(self, caplog):
        """When initialization succeeds, an info message should be logged."""
        mock_reader = MagicMock()
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.return_value = mock_reader

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            with caplog.at_level(logging.INFO):
                engine = OCREngine(languages=["en"], gpu=False)

        assert "OCR engine initialized successfully" in caplog.text


class TestOCREngineInitFailure:
    """Test OCREngine failed initialization.

    **Validates: Requirements 1.4, 8.3**
    """

    def test_import_error_sets_available_false(self):
        """When easyocr.Reader raises ImportError, is_available should be False."""
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.side_effect = ImportError("No module named 'easyocr'")

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)

        assert engine.is_available is False

    def test_runtime_error_sets_available_false(self):
        """When easyocr.Reader raises RuntimeError, is_available should be False."""
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.side_effect = RuntimeError("GPU not available")

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)

        assert engine.is_available is False

    def test_failed_init_logs_warning(self, caplog):
        """When initialization fails, a warning should be logged.

        **Validates: Requirement 8.3**
        """
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.side_effect = RuntimeError("Model download failed")

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            with caplog.at_level(logging.WARNING):
                engine = OCREngine(languages=["en"], gpu=False)

        assert "OCR engine failed to initialize" in caplog.text
        assert "Model download failed" in caplog.text

    def test_failed_init_reader_is_none(self):
        """When initialization fails, the internal reader should remain None."""
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.side_effect = Exception("Unexpected failure")

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)

        assert engine._reader is None


class TestOCREngineExtractText:
    """Test OCREngine.extract_text method.

    **Validates: Requirements 1.2**
    """

    def _create_engine_with_mock_reader(self, mock_reader):
        """Helper to create an OCREngine with a pre-configured mock reader."""
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.return_value = mock_reader

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)
        return engine

    def test_extract_text_returns_ordered_strings(self):
        """extract_text should return text strings ordered by confidence (highest first).

        **Validates: Requirement 1.2**
        """
        mock_reader = MagicMock()
        # EasyOCR returns list of (bbox, text, confidence)
        bbox = [[0, 0], [100, 0], [100, 30], [0, 30]]
        mock_reader.readtext.return_value = [
            (bbox, "Luke Skywalker", 0.92),
            (bbox, "Jedi Knight", 0.45),
            (bbox, "Faithful Friend", 0.78),
        ]

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((100, 200, 3), dtype=np.uint8)
        result = engine.extract_text(image)

        # Should be ordered by confidence descending: 0.92, 0.78, 0.45
        assert result == ["Luke Skywalker", "Faithful Friend", "Jedi Knight"]

    def test_extract_text_passes_image_to_readtext(self):
        """extract_text should pass a pre-processed (upscaled grayscale) image to readtext."""
        mock_reader = MagicMock()
        mock_reader.readtext.return_value = []

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((50, 100, 3), dtype=np.uint8)
        engine.extract_text(image)

        mock_reader.readtext.assert_called_once()
        call_args = mock_reader.readtext.call_args[0][0]
        # OCR pre-processing converts to grayscale and upscales small regions.
        assert call_args.ndim == 2
        assert call_args.shape[0] >= image.shape[0]

    def test_extract_text_empty_results(self):
        """extract_text should return empty list when no text is detected."""
        mock_reader = MagicMock()
        mock_reader.readtext.return_value = []

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((100, 200, 3), dtype=np.uint8)
        result = engine.extract_text(image)

        assert result == []

    def test_extract_text_single_result(self):
        """extract_text should handle a single detected text correctly."""
        mock_reader = MagicMock()
        bbox = [[0, 0], [100, 0], [100, 30], [0, 30]]
        mock_reader.readtext.return_value = [
            (bbox, "Darth Vader", 0.85),
        ]

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((100, 200, 3), dtype=np.uint8)
        result = engine.extract_text(image)

        assert result == ["Darth Vader"]

    def test_extract_text_when_not_available_returns_empty(self):
        """extract_text should return empty list when engine is not available.

        **Validates: Requirement 1.4**
        """
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.side_effect = RuntimeError("Init failed")

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)

        image = np.zeros((100, 200, 3), dtype=np.uint8)
        result = engine.extract_text(image)

        assert result == []


class TestOCREngineExtractTextErrorHandling:
    """Test OCREngine.extract_text graceful error handling.

    **Validates: Requirements 1.4**
    """

    def _create_engine_with_mock_reader(self, mock_reader):
        """Helper to create an OCREngine with a pre-configured mock reader."""
        mock_easyocr = MagicMock()
        mock_easyocr.Reader.return_value = mock_reader

        with patch.dict(sys.modules, {"easyocr": mock_easyocr}):
            if "ocr_engine" in sys.modules:
                del sys.modules["ocr_engine"]
            from ocr_engine import OCREngine

            engine = OCREngine(languages=["en"], gpu=False)
        return engine

    def test_readtext_runtime_error_returns_empty_list(self):
        """When readtext raises RuntimeError, extract_text should return [].

        **Validates: Requirement 1.4**
        """
        mock_reader = MagicMock()
        mock_reader.readtext.side_effect = RuntimeError("CUDA out of memory")

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((100, 200, 3), dtype=np.uint8)
        result = engine.extract_text(image)

        assert result == []

    def test_readtext_exception_logs_error(self, caplog):
        """When readtext raises an exception, an error should be logged."""
        mock_reader = MagicMock()
        mock_reader.readtext.side_effect = RuntimeError("Processing failed")

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((100, 200, 3), dtype=np.uint8)

        with caplog.at_level(logging.ERROR):
            engine.extract_text(image)

        assert "OCR text extraction failed" in caplog.text

    def test_readtext_generic_exception_returns_empty_list(self):
        """When readtext raises any exception type, extract_text should return []."""
        mock_reader = MagicMock()
        mock_reader.readtext.side_effect = ValueError("Invalid image format")

        engine = self._create_engine_with_mock_reader(mock_reader)
        image = np.zeros((100, 200, 3), dtype=np.uint8)
        result = engine.extract_text(image)

        assert result == []
