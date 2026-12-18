"""Property-based tests for OCRRecognitionPipeline.

Uses Hypothesis to verify correctness properties from the design document.
"""

import math
import uuid
from typing import Optional
from unittest.mock import MagicMock, patch, call

import numpy as np
import pytest
from hypothesis import given, settings, assume, strategies as st

from ocr_pipeline import MULTI_SCALE_RATIOS, SWU_CARD_ASPECT_RATIO


class TestPropertyTitleRegionExtraction:
    """Property 1: Title region extraction uses configured ratio.

    For any card crop image of arbitrary dimensions and for any configured
    title region ratio (0.0 < ratio <= 1.0), the extracted title region height
    SHALL equal floor(crop_height * ratio) and the width SHALL equal the full
    crop width.

    **Validates: Requirements 1.1, 8.4**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        height=st.integers(min_value=50, max_value=2000),
        width=st.integers(min_value=50, max_value=2000),
        ratio=st.floats(min_value=0.01, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    def test_title_region_extraction_uses_configured_ratio(self, height, width, ratio):
        """Feature: hybrid-ocr-card-recognition, Property 1: Title region extraction uses configured ratio."""
        from ocr_pipeline import OCRRecognitionPipeline

        # Create a dummy card crop with the given dimensions (3 channels for BGR)
        card_crop = np.zeros((height, width, 3), dtype=np.uint8)

        # Create pipeline with mocked dependencies and the given ratio
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
            title_region_ratio=ratio,
        )

        # Extract the title region
        title_region = pipeline.extract_title_region(card_crop)

        # Assert: height = floor(crop_height * ratio), width = full crop width
        expected_height = math.floor(height * ratio)
        assert title_region.shape == (expected_height, width, 3), (
            f"Expected shape ({expected_height}, {width}, 3) "
            f"but got {title_region.shape} for crop ({height}, {width}, 3) with ratio={ratio}"
        )


class TestPropertyQueryConstruction:
    """Property 2: Pipeline query construction matches OCR completeness.

    For any OCR result containing a title string and an optional subtitle string,
    the pipeline SHALL construct a query containing the title, and if a subtitle
    is present, the query SHALL also include the subtitle. If only a title is
    present, the query SHALL use only the title.

    **Validates: Requirements 2.1, 2.2**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        title=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
        subtitle=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
    )
    def test_title_and_subtitle_produces_combined_query(self, title, subtitle):
        """Feature: hybrid-ocr-card-recognition, Property 2: query construction with title+subtitle."""
        from ocr_pipeline import OCRRecognitionPipeline

        # Ensure title and subtitle are non-empty after stripping
        assume(title.strip() != "")
        assume(subtitle.strip() != "")

        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # When both title and subtitle are present, query = "title subtitle"
        ocr_texts = [title, subtitle]
        query = pipeline.construct_query(ocr_texts)

        assert query == f"{title} {subtitle}", (
            f"Expected '{title} {subtitle}' but got '{query}'"
        )

    @settings(max_examples=100, deadline=None)
    @given(
        title=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
    )
    def test_title_only_produces_title_query(self, title):
        """Feature: hybrid-ocr-card-recognition, Property 2: query construction with title only."""
        from ocr_pipeline import OCRRecognitionPipeline

        assume(title.strip() != "")

        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # When only title is present, query = title
        ocr_texts = [title]
        query = pipeline.construct_query(ocr_texts)

        assert query == title, (
            f"Expected '{title}' but got '{query}'"
        )

    def test_empty_texts_produces_none(self):
        """Feature: hybrid-ocr-card-recognition, Property 2: no text produces None query."""
        from ocr_pipeline import OCRRecognitionPipeline

        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # When no text is available, query = None
        query = pipeline.construct_query([])

        assert query is None, (
            f"Expected None but got '{query}'"
        )


class TestPropertySingleMatchReturn:
    """Property 3: Single API match returns directly without tiebreaking.

    For any SWU API response containing exactly one matching card, the pipeline
    SHALL return that card as the result with method="ocr_exact" and confidence=1.0,
    without invoking the embedding classifier for tiebreaking.

    **Validates: Requirements 2.3**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        card_id=st.text(min_size=1, max_size=36, alphabet=st.characters(whitelist_categories=('L', 'N'))),
        card_name=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
        ocr_text=st.text(min_size=1, max_size=100),
    )
    def test_single_match_returns_ocr_exact_without_embedding(self, card_id, card_name, ocr_text):
        """Feature: hybrid-ocr-card-recognition, Property 3: Single API match returns directly without tiebreaking."""
        from ocr_pipeline import OCRRecognitionPipeline

        # Create pipeline with mocked dependencies
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # Create a card dict representing the single API match
        card = {"id": card_id, "name": card_name}

        # Call handle_single_match with the card and OCR text
        result = pipeline.handle_single_match(card, ocr_text)

        # Assert: method is "ocr_exact"
        assert result.method == "ocr_exact", (
            f"Expected method='ocr_exact' but got '{result.method}'"
        )

        # Assert: confidence is 1.0
        assert result.confidence == 1.0, (
            f"Expected confidence=1.0 but got {result.confidence}"
        )

        # Assert: card_id matches the input card's id
        assert result.card_id == card_id, (
            f"Expected card_id='{card_id}' but got '{result.card_id}'"
        )

        # Assert: ocr_text matches the input
        assert result.ocr_text == ocr_text, (
            f"Expected ocr_text='{ocr_text}' but got '{result.ocr_text}'"
        )

        # Assert: candidates is None (no tiebreaking needed)
        assert result.candidates is None, (
            f"Expected candidates=None but got {result.candidates}"
        )

        # Assert: classifier was NOT called (no embedding tiebreaking)
        mock_classifier.assert_not_called(), (
            "Embedding classifier should NOT be called for single match"
        )


class TestPropertyTiebreaking:
    """Property 4: Tiebreaking among OCR candidates returns highest-scoring candidate within restricted scope.

    For any set of N (N > 1) candidate cards returned by the SWU API, the embedding
    tiebreaker SHALL compute similarity scores for exactly those N candidates (not the
    full embedding database) and return the candidate with the maximum similarity score.

    **Validates: Requirements 2.4, 3.1, 3.2, 3.3**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        num_candidates=st.integers(min_value=2, max_value=10),
        data=st.data(),
    )
    def test_tiebreaking_returns_highest_scoring_candidate(self, num_candidates, data):
        """Feature: hybrid-ocr-card-recognition, Property 4: Tiebreaking returns highest scoring candidate."""
        from ocr_pipeline import OCRRecognitionPipeline

        # Generate N candidates with unique IDs and random similarity scores
        candidates = []
        similarities = []
        for i in range(num_candidates):
            card_id = data.draw(
                st.text(min_size=5, max_size=20, alphabet=st.characters(whitelist_categories=('L', 'N'))),
                label=f"card_id_{i}",
            )
            card_name = data.draw(
                st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
                label=f"card_name_{i}",
            )
            similarity = data.draw(
                st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False),
                label=f"similarity_{i}",
            )
            candidates.append({"id": card_id, "name": card_name})
            similarities.append(similarity)

        # Ensure unique similarities so argmax is unambiguous
        assume(len(set(similarities)) == len(similarities))

        # Determine expected winner (highest similarity)
        max_idx = similarities.index(max(similarities))
        expected_winner_id = candidates[max_idx]["id"]

        # Build the scored candidates list sorted by similarity descending (as classifier would return)
        scored_candidates = [
            {"card": candidates[i], "similarity": similarities[i]}
            for i in range(num_candidates)
        ]
        scored_candidates.sort(key=lambda x: x["similarity"], reverse=True)

        # Generate a dummy OCR text
        ocr_text = data.draw(
            st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
            label="ocr_text",
        )

        # Create pipeline with mocked dependencies
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        # Mock classify_among to return the scored candidates sorted by similarity descending
        mock_classifier.classify_among.return_value = scored_candidates

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # Create a dummy card crop
        card_crop = np.zeros((100, 80, 3), dtype=np.uint8)

        # Call handle_tiebreak
        result = pipeline.handle_tiebreak(card_crop, candidates, ocr_text)

        # Assert: result.card_id matches the candidate with highest similarity
        assert result.card_id == expected_winner_id, (
            f"Expected card_id='{expected_winner_id}' but got '{result.card_id}'. "
            f"Similarities: {similarities}"
        )

        # Assert: result.method == "ocr_tiebreak"
        assert result.method == "ocr_tiebreak", (
            f"Expected method='ocr_tiebreak' but got '{result.method}'"
        )

        # Assert: classifier.classify_among was called exactly once with the exact candidate list
        mock_classifier.classify_among.assert_called_once_with(card_crop, candidates)

        # Assert: result.candidates has exactly N entries
        assert result.candidates is not None, "Expected candidates to be non-None"
        assert len(result.candidates) == num_candidates, (
            f"Expected {num_candidates} candidates in result but got {len(result.candidates)}"
        )


class TestPropertyFallbackTriggers:
    """Property 5: Fallback triggers produce embedding classification with correct method flag.

    For any scenario where OCR produces no text OR the SWU API returns zero matches,
    the pipeline SHALL classify using the full embedding database and the response
    method field SHALL be "embedding_fallback".

    **Validates: Requirements 2.5, 4.1, 4.2, 4.3**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        card_id=st.text(min_size=1, max_size=36, alphabet=st.characters(whitelist_categories=('L', 'N'))),
        confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        height=st.integers(min_value=50, max_value=500),
        width=st.integers(min_value=50, max_value=500),
    )
    def test_fallback_produces_embedding_fallback_method(self, card_id, confidence, height, width):
        """Feature: hybrid-ocr-card-recognition, Property 5: Fallback produces embedding_fallback method."""
        from ocr_pipeline import OCRRecognitionPipeline

        # Create a dummy card crop with the given dimensions
        card_crop = np.zeros((height, width, 3), dtype=np.uint8)

        # Mock classifier.classify to return a result dict with generated values
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        mock_classifier.classify.return_value = [{
            "card_id": card_id,
            "card_data": {"id": card_id, "name": "Test Card"},
            "confidence": confidence,
        }]

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # Call handle_fallback with the card crop
        result = pipeline.handle_fallback(card_crop)

        # Assert: method == "embedding_fallback"
        assert result.method == "embedding_fallback", (
            f"Expected method='embedding_fallback' but got '{result.method}'"
        )

        # Assert: ocr_text is None
        assert result.ocr_text is None, (
            f"Expected ocr_text=None but got '{result.ocr_text}'"
        )

        # Assert: candidates is None
        assert result.candidates is None, (
            f"Expected candidates=None but got {result.candidates}"
        )

        # Assert: confidence matches classifier output
        assert result.confidence == confidence, (
            f"Expected confidence={confidence} but got {result.confidence}"
        )

        # Assert: card_id matches classifier's returned card_id
        assert result.card_id == card_id, (
            f"Expected card_id='{card_id}' but got '{result.card_id}'"
        )

        # Assert: classifier.classify was called exactly once with the card_crop
        mock_classifier.classify.assert_called_once_with(card_crop)


class TestPropertyMultiScaleCropDimensions:
    """Property 6: Multi-scale crop generation produces correct dimensions.

    For any frame of dimensions (W, H) and click point (x, y) within bounds,
    when no YOLO detection is available, the pipeline SHALL generate exactly 3
    crops with heights equal to floor(H * 0.25), floor(H * 0.35), and
    floor(H * 0.50), each with width = floor(height * 0.72).

    **Validates: Requirements 5.1, 5.2**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        frame_h=st.integers(min_value=200, max_value=2000),
        frame_w=st.integers(min_value=200, max_value=3000),
        data=st.data(),
    )
    def test_multi_scale_produces_correct_dimensions(self, frame_h, frame_w, data):
        """Feature: hybrid-ocr-card-recognition, Property 6: Multi-scale crop dimensions."""
        from ocr_pipeline import OCRRecognitionPipeline

        # Generate click point within frame bounds
        click_x = data.draw(st.integers(min_value=0, max_value=frame_w - 1))
        click_y = data.draw(st.integers(min_value=0, max_value=frame_h - 1))

        # Create frame with given dimensions (3 channels for BGR)
        frame = np.zeros((frame_h, frame_w, 3), dtype=np.uint8)

        # Create pipeline with mocked dependencies
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # Call generate_multi_scale_crops
        crops = pipeline.generate_multi_scale_crops(frame, click_x, click_y)

        # Assert: exactly 3 crops returned
        assert len(crops) == 3, (
            f"Expected exactly 3 crops but got {len(crops)}"
        )

        # Assert: each crop has correct scale and dimensions
        for i, (scale, crop) in enumerate(crops):
            expected_scale = MULTI_SCALE_RATIOS[i]
            assert scale == expected_scale, (
                f"Expected scale={expected_scale} but got {scale} for crop {i}"
            )

            expected_h = math.floor(frame_h * expected_scale)
            expected_w = math.floor(expected_h * SWU_CARD_ASPECT_RATIO)

            actual_h, actual_w = crop.shape[0], crop.shape[1]

            # Crops are clamped to frame bounds, so actual <= expected
            assert actual_h <= expected_h, (
                f"Crop {i} height {actual_h} exceeds expected {expected_h} "
                f"(frame_h={frame_h}, scale={expected_scale})"
            )
            assert actual_w <= expected_w, (
                f"Crop {i} width {actual_w} exceeds expected {expected_w} "
                f"(frame_w={frame_w}, scale={expected_scale})"
            )

            # Crops should also not exceed frame dimensions
            assert actual_h <= frame_h, (
                f"Crop {i} height {actual_h} exceeds frame height {frame_h}"
            )
            assert actual_w <= frame_w, (
                f"Crop {i} width {actual_w} exceeds frame width {frame_w}"
            )

    @settings(max_examples=100, deadline=None)
    @given(
        frame_h=st.integers(min_value=400, max_value=2000),
        frame_w=st.integers(min_value=400, max_value=3000),
    )
    def test_multi_scale_exact_dimensions_when_centered(self, frame_h, frame_w):
        """Feature: hybrid-ocr-card-recognition, Property 6: Exact dimensions when click is centered.

        When the click point is centered and the frame is large enough,
        dimensions should match exactly: height = floor(H * scale),
        width = floor(height * 0.72).
        """
        from ocr_pipeline import OCRRecognitionPipeline

        # Center click point in the frame so clamping does not affect dimensions
        click_x = frame_w // 2
        click_y = frame_h // 2

        # Ensure frame is large enough that no clamping occurs for any scale
        max_scale = max(MULTI_SCALE_RATIOS)
        max_crop_h = math.floor(frame_h * max_scale)
        max_crop_w = math.floor(max_crop_h * SWU_CARD_ASPECT_RATIO)

        # Only test if centered click has enough margin on all sides
        assume(click_x - max_crop_w // 2 >= 0)
        assume(click_y - max_crop_h // 2 >= 0)
        assume(click_x + max_crop_w // 2 <= frame_w)
        assume(click_y + max_crop_h // 2 <= frame_h)

        # Create frame
        frame = np.zeros((frame_h, frame_w, 3), dtype=np.uint8)

        # Create pipeline with mocked dependencies
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # Call generate_multi_scale_crops
        crops = pipeline.generate_multi_scale_crops(frame, click_x, click_y)

        # Assert exact dimensions when no clamping occurs
        for i, (scale, crop) in enumerate(crops):
            expected_h = math.floor(frame_h * scale)
            expected_w = math.floor(expected_h * SWU_CARD_ASPECT_RATIO)

            actual_h, actual_w = crop.shape[0], crop.shape[1]

            assert actual_h == expected_h, (
                f"Crop {i} (scale={scale}) height {actual_h} != expected {expected_h} "
                f"(frame_h={frame_h}, click centered)"
            )
            assert actual_w == expected_w, (
                f"Crop {i} (scale={scale}) width {actual_w} != expected {expected_w} "
                f"(frame_w={frame_w}, click centered)"
            )


class TestPropertyBestScaleSelection:
    """Property 7: Best scale selection prefers OCR completeness.

    For any set of multi-scale results where at least one scale produced OCR text,
    the selected scale SHALL be the one with the most complete text extraction
    (title+subtitle preferred over title-only, title-only preferred over no text).
    If multiple scales produce equally complete text, the one with highest embedding
    confidence SHALL be selected.

    **Validates: Requirements 5.3, 5.4**
    """

    @settings(max_examples=100, deadline=None)
    @given(data=st.data())
    def test_best_scale_prefers_completeness(self, data):
        """Feature: hybrid-ocr-card-recognition, Property 7: Best scale selection."""
        from ocr_pipeline import OCRRecognitionPipeline, ScaleResult

        # Define the three completeness levels
        completeness_options = st.sampled_from([
            (True, True),    # title + subtitle (level 2)
            (True, False),   # title only (level 1)
            (False, False),  # no text (level 0)
        ])

        # Generate 3 ScaleResults with random completeness and confidence
        scale_results = []
        for i, scale_val in enumerate([0.25, 0.35, 0.50]):
            has_title, has_subtitle = data.draw(
                completeness_options, label=f"completeness_{i}"
            )
            embedding_confidence = data.draw(
                st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False),
                label=f"confidence_{i}",
            )
            # Generate dummy ocr_texts matching completeness
            if has_title and has_subtitle:
                ocr_texts = ["Title Text", "Subtitle Text"]
            elif has_title:
                ocr_texts = ["Title Text"]
            else:
                ocr_texts = []

            sr = ScaleResult(
                scale=scale_val,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=ocr_texts,
                has_title=has_title,
                has_subtitle=has_subtitle,
                embedding_confidence=embedding_confidence,
            )
            scale_results.append(sr)

        # Ensure unique embedding confidences to avoid ambiguity when completeness is tied
        confidences = [sr.embedding_confidence for sr in scale_results]
        assume(len(set(confidences)) == len(confidences))

        # Create pipeline
        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        # Call select_best_scale
        result = pipeline.select_best_scale(scale_results)

        # Determine expected winner using completeness scoring
        def completeness_level(sr: ScaleResult) -> int:
            if sr.has_title and sr.has_subtitle:
                return 2
            elif sr.has_title:
                return 1
            return 0

        max_level = max(completeness_level(sr) for sr in scale_results)
        best_candidates = [sr for sr in scale_results if completeness_level(sr) == max_level]

        # Among equally complete results, the one with highest embedding confidence wins
        expected = max(best_candidates, key=lambda sr: sr.embedding_confidence)

        assert result.scale == expected.scale, (
            f"Expected scale={expected.scale} but got scale={result.scale}. "
            f"Levels: {[(sr.scale, completeness_level(sr), sr.embedding_confidence) for sr in scale_results]}"
        )
        assert result.embedding_confidence == expected.embedding_confidence, (
            f"Expected confidence={expected.embedding_confidence} but got {result.embedding_confidence}"
        )

    @settings(max_examples=100, deadline=None)
    @given(data=st.data())
    def test_title_subtitle_always_beats_title_only(self, data):
        """Feature: hybrid-ocr-card-recognition, Property 7: title+subtitle beats title-only.

        When one scale has title+subtitle and another has title-only,
        the title+subtitle scale SHALL always be selected regardless of confidence.
        """
        from ocr_pipeline import OCRRecognitionPipeline, ScaleResult

        # Generate confidences where title-only has higher confidence
        title_subtitle_conf = data.draw(
            st.floats(min_value=0.01, max_value=0.49, allow_nan=False, allow_infinity=False),
            label="title_subtitle_conf",
        )
        title_only_conf = data.draw(
            st.floats(min_value=0.50, max_value=0.99, allow_nan=False, allow_infinity=False),
            label="title_only_conf",
        )

        scale_results = [
            ScaleResult(
                scale=0.25,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=["Title", "Subtitle"],
                has_title=True,
                has_subtitle=True,
                embedding_confidence=title_subtitle_conf,
            ),
            ScaleResult(
                scale=0.35,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=["Title"],
                has_title=True,
                has_subtitle=False,
                embedding_confidence=title_only_conf,
            ),
            ScaleResult(
                scale=0.50,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=[],
                has_title=False,
                has_subtitle=False,
                embedding_confidence=0.95,
            ),
        ]

        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        result = pipeline.select_best_scale(scale_results)

        # title+subtitle (level 2) always wins regardless of lower confidence
        assert result.scale == 0.25, (
            f"Expected scale=0.25 (title+subtitle) but got scale={result.scale}. "
            f"title+subtitle_conf={title_subtitle_conf}, title_only_conf={title_only_conf}"
        )

    @settings(max_examples=100, deadline=None)
    @given(data=st.data())
    def test_title_only_beats_no_text(self, data):
        """Feature: hybrid-ocr-card-recognition, Property 7: title-only beats no text.

        When one scale has title-only and another has no text,
        the title-only scale SHALL always be selected regardless of confidence.
        """
        from ocr_pipeline import OCRRecognitionPipeline, ScaleResult

        # Generate confidences where no-text has higher confidence
        title_only_conf = data.draw(
            st.floats(min_value=0.01, max_value=0.49, allow_nan=False, allow_infinity=False),
            label="title_only_conf",
        )
        no_text_conf = data.draw(
            st.floats(min_value=0.50, max_value=0.99, allow_nan=False, allow_infinity=False),
            label="no_text_conf",
        )

        scale_results = [
            ScaleResult(
                scale=0.25,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=[],
                has_title=False,
                has_subtitle=False,
                embedding_confidence=no_text_conf,
            ),
            ScaleResult(
                scale=0.35,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=["Title"],
                has_title=True,
                has_subtitle=False,
                embedding_confidence=title_only_conf,
            ),
        ]

        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        result = pipeline.select_best_scale(scale_results)

        # title-only (level 1) always wins over no-text (level 0)
        assert result.scale == 0.35, (
            f"Expected scale=0.35 (title-only) but got scale={result.scale}. "
            f"title_only_conf={title_only_conf}, no_text_conf={no_text_conf}"
        )

    @settings(max_examples=100, deadline=None)
    @given(data=st.data())
    def test_equal_completeness_selects_highest_confidence(self, data):
        """Feature: hybrid-ocr-card-recognition, Property 7: equal completeness tiebreaker.

        When multiple scales have the same completeness level,
        the scale with highest embedding confidence SHALL be selected.
        """
        from ocr_pipeline import OCRRecognitionPipeline, ScaleResult

        # All three scales have the same completeness (title-only)
        conf_a = data.draw(
            st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False),
            label="conf_a",
        )
        conf_b = data.draw(
            st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False),
            label="conf_b",
        )
        conf_c = data.draw(
            st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False),
            label="conf_c",
        )

        # Ensure unique confidences so winner is unambiguous
        assume(len(set([conf_a, conf_b, conf_c])) == 3)

        scale_results = [
            ScaleResult(
                scale=0.25,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=["Title"],
                has_title=True,
                has_subtitle=False,
                embedding_confidence=conf_a,
            ),
            ScaleResult(
                scale=0.35,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=["Title"],
                has_title=True,
                has_subtitle=False,
                embedding_confidence=conf_b,
            ),
            ScaleResult(
                scale=0.50,
                crop=np.zeros((100, 72, 3), dtype=np.uint8),
                ocr_texts=["Title"],
                has_title=True,
                has_subtitle=False,
                embedding_confidence=conf_c,
            ),
        ]

        mock_ocr_engine = MagicMock()
        mock_classifier = MagicMock()
        mock_api_client = MagicMock()

        pipeline = OCRRecognitionPipeline(
            ocr_engine=mock_ocr_engine,
            classifier=mock_classifier,
            swu_api_client=mock_api_client,
        )

        result = pipeline.select_best_scale(scale_results)

        # Highest confidence should win
        max_conf = max(conf_a, conf_b, conf_c)
        expected_scale = [sr for sr in scale_results if sr.embedding_confidence == max_conf][0]

        assert result.scale == expected_scale.scale, (
            f"Expected scale={expected_scale.scale} (conf={max_conf}) but got scale={result.scale}. "
            f"Confidences: a={conf_a}, b={conf_b}, c={conf_c}"
        )
        assert result.embedding_confidence == max_conf, (
            f"Expected confidence={max_conf} but got {result.embedding_confidence}"
        )


class TestPropertyResponseFormat:
    """Property 8: Response format includes method-specific fields while preserving backward compatibility.

    For any classification response, all legacy fields (detected_card_id, detection_confidence,
    classification_confidence, top_matches, bbox, processing_time_ms) SHALL be present.
    The method field SHALL be one of "ocr_exact", "ocr_tiebreak", or "embedding_fallback".
    When method is "ocr_exact" or "ocr_tiebreak", ocr_text SHALL be non-null.
    When method is "ocr_tiebreak", ocr_candidates SHALL be a non-empty list.

    **Validates: Requirements 7.1, 7.2, 7.3, 7.4**
    """

    LEGACY_FIELDS = {
        "detected_card_id",
        "detection_confidence",
        "classification_confidence",
        "top_matches",
        "bbox",
        "processing_time_ms",
    }

    VALID_METHODS = {"ocr_exact", "ocr_tiebreak", "embedding_fallback"}

    @staticmethod
    def _import_api_functions():
        """Import api_swu response builder functions, mocking heavy dependencies if needed."""
        import sys

        # Mock heavy modules that may not be available in the test environment
        heavy_modules = [
            "torch", "torch.nn", "torch.nn.functional",
            "torchvision", "torchvision.models", "torchvision.transforms",
            "PIL", "PIL.Image",
            "easyocr",
            "cv2",
            "uvicorn",
            "fastapi", "fastapi.middleware", "fastapi.middleware.cors",
        ]
        mocked = []
        for mod_name in heavy_modules:
            if mod_name not in sys.modules:
                sys.modules[mod_name] = MagicMock()
                mocked.append(mod_name)

        from api_swu import _build_ocr_response, _build_classify_response
        return _build_ocr_response, _build_classify_response

    @settings(max_examples=100, deadline=None)
    @given(
        method=st.sampled_from(["ocr_exact", "ocr_tiebreak", "embedding_fallback"]),
        confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        det_confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        processing_time=st.floats(min_value=0.0, max_value=10000.0, allow_nan=False, allow_infinity=False),
        data=st.data(),
    )
    def test_ocr_response_preserves_legacy_and_adds_method_fields(
        self, method, confidence, det_confidence, processing_time, data
    ):
        """Feature: hybrid-ocr-card-recognition, Property 8: Response format via _build_ocr_response."""
        _build_ocr_response, _ = self._import_api_functions()
        from ocr_pipeline import RecognitionResult

        # Generate a card_id
        card_id = data.draw(
            st.text(min_size=1, max_size=36, alphabet=st.characters(whitelist_categories=('L', 'N'))),
            label="card_id",
        )

        # Generate OCR text for ocr_exact and ocr_tiebreak, None for embedding_fallback
        if method in ("ocr_exact", "ocr_tiebreak"):
            ocr_text = data.draw(
                st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N', 'Zs'))),
                label="ocr_text",
            )
        else:
            ocr_text = None

        # Generate candidates for ocr_tiebreak, None for other methods
        if method == "ocr_tiebreak":
            num_candidates = data.draw(st.integers(min_value=2, max_value=5), label="num_candidates")
            candidates = [
                {
                    "card": {"id": f"card_{i}", "name": f"Card Name {i}", "subtitle": f"Subtitle {i}"},
                    "similarity": data.draw(
                        st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                        label=f"sim_{i}",
                    ),
                }
                for i in range(num_candidates)
            ]
        else:
            candidates = None

        # Build RecognitionResult
        result = RecognitionResult(
            card_id=card_id,
            card_data={"id": card_id, "name": "Test Card"},
            confidence=confidence,
            method=method,
            ocr_text=ocr_text,
            candidates=candidates,
        )

        # Generate bbox coordinates
        bbox = [
            data.draw(st.floats(min_value=0, max_value=500, allow_nan=False, allow_infinity=False), label="x1"),
            data.draw(st.floats(min_value=0, max_value=500, allow_nan=False, allow_infinity=False), label="y1"),
            data.draw(st.floats(min_value=501, max_value=1000, allow_nan=False, allow_infinity=False), label="x2"),
            data.draw(st.floats(min_value=501, max_value=1000, allow_nan=False, allow_infinity=False), label="y2"),
        ]

        # Call _build_ocr_response
        response = _build_ocr_response(
            result=result,
            det_confidence=det_confidence,
            bbox=bbox,
            processing_time_ms=processing_time,
        )

        # Assert: all legacy fields are present
        for field in self.LEGACY_FIELDS:
            assert field in response, (
                f"Legacy field '{field}' missing from response. Keys: {list(response.keys())}"
            )

        # Assert: method field is valid
        assert "method" in response, "Response missing 'method' field"
        assert response["method"] in self.VALID_METHODS, (
            f"Invalid method '{response['method']}', expected one of {self.VALID_METHODS}"
        )
        assert response["method"] == method, (
            f"Response method '{response['method']}' doesn't match input method '{method}'"
        )

        # Assert: when method is ocr_exact or ocr_tiebreak, ocr_text is non-null
        if method in ("ocr_exact", "ocr_tiebreak"):
            assert response.get("ocr_text") is not None, (
                f"ocr_text should be non-null for method='{method}' but got None"
            )

        # Assert: when method is ocr_tiebreak, ocr_candidates is a non-empty list
        if method == "ocr_tiebreak":
            assert response.get("ocr_candidates") is not None, (
                f"ocr_candidates should be non-null for method='ocr_tiebreak'"
            )
            assert isinstance(response["ocr_candidates"], list), (
                f"ocr_candidates should be a list but got {type(response['ocr_candidates'])}"
            )
            assert len(response["ocr_candidates"]) > 0, (
                "ocr_candidates should be non-empty for method='ocr_tiebreak'"
            )

        # Assert: when method is embedding_fallback, ocr_text is None
        if method == "embedding_fallback":
            assert response.get("ocr_text") is None, (
                f"ocr_text should be None for method='embedding_fallback' but got '{response.get('ocr_text')}'"
            )

    @settings(max_examples=100, deadline=None)
    @given(
        det_confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        processing_time=st.floats(min_value=0.0, max_value=10000.0, allow_nan=False, allow_infinity=False),
        data=st.data(),
    )
    def test_classify_response_preserves_legacy_fields(self, det_confidence, processing_time, data):
        """Feature: hybrid-ocr-card-recognition, Property 8: _build_classify_response legacy fields."""
        _, _build_classify_response = self._import_api_functions()

        # Generate some matches (could be empty)
        num_matches = data.draw(st.integers(min_value=0, max_value=5), label="num_matches")
        matches = []
        for i in range(num_matches):
            conf = data.draw(
                st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                label=f"match_conf_{i}",
            )
            matches.append({
                "card_id": f"card_{i}",
                "confidence": conf,
                "rank": i + 1,
                "meets_threshold": conf >= 0.75,
                "card_data": {"id": f"card_{i}", "name": f"Card {i}"},
            })

        # Build detection dict
        bbox = [
            data.draw(st.floats(min_value=0, max_value=500, allow_nan=False, allow_infinity=False), label="x1"),
            data.draw(st.floats(min_value=0, max_value=500, allow_nan=False, allow_infinity=False), label="y1"),
            data.draw(st.floats(min_value=501, max_value=1000, allow_nan=False, allow_infinity=False), label="x2"),
            data.draw(st.floats(min_value=501, max_value=1000, allow_nan=False, allow_infinity=False), label="y2"),
        ]
        detection = {"bbox": bbox, "confidence": det_confidence}

        # Call _build_classify_response
        response = _build_classify_response(matches, detection, processing_time)

        # Assert: all legacy fields are present
        for field in self.LEGACY_FIELDS:
            assert field in response, (
                f"Legacy field '{field}' missing from _build_classify_response. Keys: {list(response.keys())}"
            )

        # Assert: method is always "embedding_fallback" for classify_response
        assert "method" in response, "Response missing 'method' field"
        assert response["method"] == "embedding_fallback", (
            f"Expected method='embedding_fallback' for _build_classify_response but got '{response['method']}'"
        )

        # Assert: ocr_text is None for embedding-only path
        assert response.get("ocr_text") is None, (
            f"ocr_text should be None for embedding-only path but got '{response.get('ocr_text')}'"
        )

        # Assert: ocr_candidates is None for embedding-only path
        assert response.get("ocr_candidates") is None, (
            f"ocr_candidates should be None for embedding-only path but got {response.get('ocr_candidates')}"
        )

        # Assert: bbox is a dict with x1, y1, x2, y2 keys
        assert isinstance(response["bbox"], dict), (
            f"Expected bbox to be a dict but got {type(response['bbox'])}"
        )
        for key in ("x1", "y1", "x2", "y2"):
            assert key in response["bbox"], (
                f"bbox missing key '{key}'. Keys: {list(response['bbox'].keys())}"
            )

    @settings(max_examples=100, deadline=None)
    @given(
        method=st.sampled_from(["ocr_exact", "ocr_tiebreak", "embedding_fallback"]),
        confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        data=st.data(),
    )
    def test_response_method_field_matches_recognition_result(self, method, confidence, data):
        """Feature: hybrid-ocr-card-recognition, Property 8: method field reflects actual path used."""
        _build_ocr_response, _ = self._import_api_functions()
        from ocr_pipeline import RecognitionResult

        card_id = data.draw(
            st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('L', 'N'))),
            label="card_id",
        )

        # Build appropriate result based on method
        if method == "ocr_tiebreak":
            ocr_text = "Some Card Title"
            candidates = [
                {"card": {"id": "c1", "name": "Card 1", "subtitle": "Sub 1"}, "similarity": 0.9},
                {"card": {"id": "c2", "name": "Card 2", "subtitle": "Sub 2"}, "similarity": 0.7},
            ]
        elif method == "ocr_exact":
            ocr_text = "Exact Card Title"
            candidates = None
        else:
            ocr_text = None
            candidates = None

        result = RecognitionResult(
            card_id=card_id,
            card_data={"id": card_id, "name": "Test"},
            confidence=confidence,
            method=method,
            ocr_text=ocr_text,
            candidates=candidates,
        )

        response = _build_ocr_response(
            result=result,
            det_confidence=0.85,
            bbox=[10, 20, 300, 400],
            processing_time_ms=150.0,
        )

        # The response method must exactly match the input method
        assert response["method"] == method, (
            f"Response method '{response['method']}' doesn't match RecognitionResult method '{method}'"
        )
