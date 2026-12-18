"""OCR Recognition Pipeline for hybrid OCR + embedding card recognition.

This module orchestrates the hybrid recognition flow:
OCR extraction -> API lookup -> tiebreaking/fallback.
"""

import math
import logging
from dataclasses import dataclass
from typing import Optional

import numpy as np

from preprocess import normalize_card_crop

logger = logging.getLogger(__name__)

# Multi-scale crop generation constants
MULTI_SCALE_RATIOS = [0.25, 0.35, 0.50]
SWU_CARD_ASPECT_RATIO = 0.72  # width/height ratio for SWU cards


@dataclass
class RecognitionResult:
    """Result from the hybrid recognition pipeline."""

    card_id: str
    card_data: dict
    confidence: float
    method: str  # "ocr_exact" | "ocr_tiebreak" | "embedding_fallback"
    ocr_text: Optional[str] = None
    candidates: Optional[list[dict]] = None


@dataclass
class ScaleResult:
    """Result from processing a single scale."""

    scale: float
    crop: np.ndarray
    ocr_texts: list[str]
    has_title: bool
    has_subtitle: bool
    embedding_confidence: float


class OCRRecognitionPipeline:
    """Hybrid OCR + embedding recognition pipeline."""

    def __init__(
        self,
        ocr_engine,
        classifier,
        swu_api_client,
        title_region_ratio: float = 0.20,
    ):
        """Initialize the pipeline with required dependencies.

        Args:
            ocr_engine: OCREngine instance for text extraction.
            classifier: SWUCardClassifier instance for embedding-based classification.
            swu_api_client: SWUAPIClient instance for card database queries.
            title_region_ratio: Fraction of crop height to use as title region (0.0-1.0).
        """
        self.ocr_engine = ocr_engine
        self.classifier = classifier
        self.swu_api_client = swu_api_client
        self.title_region_ratio = title_region_ratio

    def recognize(
        self,
        card_crop: np.ndarray,
        frame: Optional[np.ndarray] = None,
        click_x: Optional[int] = None,
        click_y: Optional[int] = None,
        yolo_detected: bool = False,
    ) -> RecognitionResult:
        """Run the full hybrid recognition pipeline on a card crop.

        When yolo_detected=True (YOLO provided the crop), uses the single crop directly.
        When yolo_detected=False and frame/click are provided, runs multi-scale processing.

        Pipeline:
        1. Determine crops (single or multi-scale)
        2. Extract title region from each crop
        3. Run OCR on each title region
        4. Select best scale (if multi-scale)
        5. Construct query from OCR text
        6. Query SWU API
        7. Handle result: exact match, tiebreak, or fallback

        Args:
            card_crop: The primary card crop (from YOLO or center scale).
            frame: Full frame (needed for multi-scale if no YOLO).
            click_x: X click coordinate (needed for multi-scale).
            click_y: Y click coordinate (needed for multi-scale).
            yolo_detected: Whether YOLO provided the crop.

        Returns:
            RecognitionResult with the identified card.
        """
        # Step 1: Determine which crop(s) to process
        if yolo_detected or frame is None or click_x is None or click_y is None:
            # Single crop path (YOLO detected or no frame info for multi-scale).
            # Normalize (deskew/perspective-correct) the crop before OCR/embedding.
            best_crop = normalize_card_crop(card_crop)
            title_region = self.extract_title_region(best_crop)
            ocr_texts = self.ocr_engine.extract_text(title_region)
        else:
            # Multi-scale path
            scale_crops = self.generate_multi_scale_crops(frame, click_x, click_y)

            scale_results = []
            for scale, raw_crop in scale_crops:
                crop = normalize_card_crop(raw_crop)
                title_region = self.extract_title_region(crop)
                texts = self.ocr_engine.extract_text(title_region)

                has_title = len(texts) >= 1
                has_subtitle = len(texts) >= 2

                # Get embedding confidence for this scale.
                # classify() returns a list of match dicts (highest confidence first).
                emb_matches = self.classifier.classify(crop)
                emb_confidence = emb_matches[0]["confidence"] if emb_matches else 0.0

                scale_results.append(ScaleResult(
                    scale=scale,
                    crop=crop,
                    ocr_texts=texts,
                    has_title=has_title,
                    has_subtitle=has_subtitle,
                    embedding_confidence=emb_confidence,
                ))

            best_scale = self.select_best_scale(scale_results)
            best_crop = best_scale.crop
            ocr_texts = best_scale.ocr_texts

        # Step 2: Look up card via OCR text
        query, cards = self.lookup_card(ocr_texts)

        # Step 3: Handle result based on match count
        if query is None or len(cards) == 0:
            # No OCR text or no API matches -> fallback
            return self.handle_fallback(best_crop)
        elif len(cards) == 1:
            # Exact match
            return self.handle_single_match(cards[0], query)
        else:
            # Multiple matches -> tiebreak
            return self.handle_tiebreak(best_crop, cards, query)

    def handle_single_match(self, card: dict, ocr_text: str) -> RecognitionResult:
        """Handle the case when SWU API returns exactly one match.

        Returns immediately with method="ocr_exact" and confidence=1.0.
        Does NOT invoke the embedding classifier.

        Args:
            card: The single matching card data from SWU API.
            ocr_text: The OCR text used for the query.

        Returns:
            RecognitionResult with method="ocr_exact", confidence=1.0
        """
        return RecognitionResult(
            card_id=card.get("id", ""),
            card_data=card,
            confidence=1.0,
            method="ocr_exact",
            ocr_text=ocr_text,
            candidates=None,
        )

    def extract_title_region(self, card_crop: np.ndarray) -> np.ndarray:
        """Extract the top portion of the card crop as the title region.

        Uses self.title_region_ratio to determine height.

        Args:
            card_crop: BGR image array of the card crop.

        Returns:
            BGR image array of the title region (top portion of the crop).
        """
        height = card_crop.shape[0]
        title_height = math.floor(height * self.title_region_ratio)
        return card_crop[:title_height, :, :]

    def construct_query(self, ocr_texts: list[str]) -> Optional[str]:
        """Construct search query from OCR text strings.

        Takes the list of detected text strings (ordered by confidence) and
        constructs a query. The first string is treated as the title, and the
        second (if present) as the subtitle.

        Args:
            ocr_texts: List of detected text strings (ordered by confidence).

        Returns:
            Query string combining title and subtitle, or title alone.
            Returns None if no text is available.
        """
        if not ocr_texts:
            return None

        title = ocr_texts[0]
        subtitle = ocr_texts[1] if len(ocr_texts) > 1 else None

        if subtitle:
            return f"{title} {subtitle}"
        return title

    def lookup_card(self, ocr_texts: list[str]) -> tuple[Optional[str], list[dict]]:
        """Construct query from OCR texts and look up cards via SWU API.

        Combines query construction and API lookup into a single step.
        Uses construct_query to build the search string, then calls
        the SWU API client to find matching cards.

        Args:
            ocr_texts: List of detected text strings (ordered by confidence).

        Returns:
            Tuple of (query_string, matching_cards). query_string is None
            if no text was available, and matching_cards is an empty list
            if no query could be constructed or no results were found.
        """
        query = self.construct_query(ocr_texts)
        if query is None:
            return None, []

        cards = self.swu_api_client.search_by_name(query)
        return query, cards

    def handle_tiebreak(
        self, card_crop: np.ndarray, candidates: list[dict], ocr_text: str
    ) -> RecognitionResult:
        """Handle the case when SWU API returns multiple matching cards.

        Computes embedding similarity for each candidate against the card crop,
        restricted to only the OCR-matched candidates (not the full database).
        Returns the candidate with the highest similarity score.

        Args:
            card_crop: BGR image array of the card crop for embedding comparison.
            candidates: List of matching card data dicts from SWU API (N > 1).
            ocr_text: The OCR text used for the query.

        Returns:
            RecognitionResult with method="ocr_tiebreak" and the highest-scoring candidate.
        """
        scored_candidates = self.classifier.classify_among(card_crop, candidates)

        best = scored_candidates[0]

        return RecognitionResult(
            card_id=best["card"].get("id", ""),
            card_data=best["card"],
            confidence=best["similarity"],
            method="ocr_tiebreak",
            ocr_text=ocr_text,
            candidates=scored_candidates,
        )

    def handle_fallback(self, card_crop: np.ndarray) -> RecognitionResult:
        """Handle the fallback case using full embedding classification.

        Used when OCR produces no text or SWU API returns zero matches.
        Classifies against the full embedding database.

        Args:
            card_crop: BGR image array of the card crop.

        Returns:
            RecognitionResult with method="embedding_fallback"
        """
        matches = self.classifier.classify(card_crop)

        # classify() returns a list of match dicts ordered by confidence.
        top = matches[0] if matches else {}

        return RecognitionResult(
            card_id=top.get("card_id", ""),
            card_data=top.get("card_data", {}),
            confidence=top.get("confidence", 0.0),
            method="embedding_fallback",
            ocr_text=None,
            candidates=None,
        )

    def select_best_scale(self, scale_results: list[ScaleResult]) -> ScaleResult:
        """Select the best scale result preferring OCR completeness.

        Priority order:
        1. Title + subtitle detected (highest completeness)
        2. Title only detected
        3. No text detected (rely on embedding confidence)

        Among equally complete results, select the one with highest embedding confidence.

        Args:
            scale_results: List of ScaleResult from each scale.

        Returns:
            The best ScaleResult based on the selection criteria.

        Raises:
            ValueError: If scale_results is empty.
        """
        if not scale_results:
            raise ValueError("scale_results cannot be empty")

        def completeness_score(sr: ScaleResult) -> tuple:
            """Score for sorting: (completeness_level, embedding_confidence)"""
            if sr.has_title and sr.has_subtitle:
                level = 2
            elif sr.has_title:
                level = 1
            else:
                level = 0
            return (level, sr.embedding_confidence)

        return max(scale_results, key=completeness_score)

    def generate_multi_scale_crops(
        self, frame: np.ndarray, click_x: int, click_y: int
    ) -> list[tuple[float, np.ndarray]]:
        """Generate card crops at multiple scales centered on click point.

        Used when no YOLO detection is available. Generates crops at
        25%, 35%, and 50% of the frame height.

        Args:
            frame: Full frame image (BGR).
            click_x: X coordinate of user's click point.
            click_y: Y coordinate of user's click point.

        Returns:
            List of (scale, crop) tuples for each scale.
        """
        frame_h, frame_w = frame.shape[:2]
        crops = []

        for scale in MULTI_SCALE_RATIOS:
            crop_h = math.floor(frame_h * scale)
            crop_w = math.floor(crop_h * SWU_CARD_ASPECT_RATIO)

            # Center on click point, clamp to frame bounds
            x1 = max(0, click_x - crop_w // 2)
            y1 = max(0, click_y - crop_h // 2)
            x2 = min(frame_w, x1 + crop_w)
            y2 = min(frame_h, y1 + crop_h)

            # Adjust if clamping pushed us past bounds
            x1 = max(0, x2 - crop_w)
            y1 = max(0, y2 - crop_h)

            crop = frame[y1:y2, x1:x2]
            crops.append((scale, crop))

        return crops
