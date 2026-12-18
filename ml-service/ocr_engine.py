"""OCR Engine module for EasyOCR-based text extraction from card images."""

import logging
from typing import Optional

import cv2
import numpy as np

from swu_config import OCR_LANGUAGES, OCR_GPU, OCR_MIN_CONFIDENCE

logger = logging.getLogger(__name__)


def preprocess_for_ocr(image: np.ndarray) -> np.ndarray:
    """Enhance a title-region crop to improve OCR accuracy.

    Webcam frames of card titles are often small and low-contrast. This
    upscales the region, converts to grayscale, and applies CLAHE contrast
    enhancement so EasyOCR has a cleaner signal.

    Args:
        image: BGR image array of the title region.

    Returns:
        A pre-processed grayscale image. Returns the input unchanged if it is
        empty or pre-processing fails.
    """
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        return image

    try:
        h, w = image.shape[:2]
        # Upscale small regions so text is at least ~64px tall.
        if h > 0 and h < 96:
            scale = 96.0 / h
            image = cv2.resize(
                image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC
            )

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        return clahe.apply(gray)
    except Exception as e:  # pragma: no cover - defensive
        logger.debug("OCR pre-processing failed, using raw region: %s", e)
        return image


class OCREngine:
    """Manages EasyOCR initialization and text extraction.

    Wraps EasyOCR reader creation and text recognition, providing graceful
    degradation when the engine fails to initialize or encounters errors
    during extraction.
    """

    def __init__(self, languages: Optional[list[str]] = None, gpu: Optional[bool] = None):
        """Initialize EasyOCR reader at startup.

        Args:
            languages: List of language codes for OCR recognition.
                       Defaults to OCR_LANGUAGES from swu_config.
            gpu: Whether to use GPU acceleration.
                 Defaults to OCR_GPU from swu_config.
        """
        self._available = False
        self._reader = None

        if languages is None:
            languages = OCR_LANGUAGES
        if gpu is None:
            gpu = OCR_GPU

        try:
            import easyocr

            self._reader = easyocr.Reader(languages, gpu=gpu)
            self._available = True
            logger.info(
                "OCR engine initialized successfully (languages=%s, gpu=%s)",
                languages,
                gpu,
            )
        except Exception as e:
            logger.warning(
                "OCR engine failed to initialize: %s. "
                "Service will continue with embedding-only classification.",
                e,
            )
            self._available = False

    @property
    def is_available(self) -> bool:
        """Whether OCR engine initialized successfully."""
        return self._available

    def extract_text(self, image: np.ndarray) -> list[str]:
        """Extract all text strings from an image region.

        Runs EasyOCR readtext on the provided image and returns detected
        text strings ordered by confidence (highest first).

        Args:
            image: BGR image array (e.g. title region crop).

        Returns:
            List of detected text strings, ordered by confidence (highest first).
            Returns an empty list if the engine is unavailable or an error occurs.
        """
        if not self._available or self._reader is None:
            return []

        try:
            processed = preprocess_for_ocr(image)
            results = self._reader.readtext(processed)
            # EasyOCR returns list of (bbox, text, confidence) tuples.
            # Drop low-confidence noise, then sort by confidence descending.
            filtered = [r for r in results if r[2] >= OCR_MIN_CONFIDENCE]
            filtered.sort(key=lambda r: r[2], reverse=True)
            return [text.strip() for (_, text, _) in filtered if text.strip()]
        except Exception as e:
            logger.error("OCR text extraction failed: %s", e)
            return []
