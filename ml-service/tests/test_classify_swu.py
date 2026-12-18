"""
Property-based tests for classify_swu module.

**Validates: Requirements 2.4**

Property 2: Unit Normalization Invariant
For any embedding vector stored in the embedding matrix, its L2 norm SHALL equal
1.0 (within floating-point tolerance of 1e-6).
"""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from classify_swu import EmbeddingStore, SWUCardClassifier


# --- Configuration ---
# CLIP ViT-B-32 default dimension
CLIP_DIM = 512


# --- Strategies ---

# Strategy for generating random float vectors of dimension CLIP_DIM
embedding_vector_strategy = arrays(
    dtype=np.float32,
    shape=(CLIP_DIM,),
    elements=st.floats(
        min_value=-1e3,
        max_value=1e3,
        allow_nan=False,
        allow_infinity=False,
    ),
)

# Strategy for generating a batch of random embedding vectors (N x CLIP_DIM)
embedding_matrix_strategy = st.integers(min_value=1, max_value=20).flatmap(
    lambda n: arrays(
        dtype=np.float32,
        shape=(n, CLIP_DIM),
        elements=st.floats(
            min_value=-1e3,
            max_value=1e3,
            allow_nan=False,
            allow_infinity=False,
        ),
    )
)


def l2_normalize(vector: np.ndarray) -> np.ndarray:
    """Apply L2 normalization as done in compute_embeddings and compute_embedding."""
    norm = np.linalg.norm(vector)
    if norm > 0:
        return vector / norm
    return vector


class TestUnitNormalizationInvariant:
    """
    Property 2: Unit Normalization Invariant

    For any embedding vector stored in the embedding matrix, its L2 norm SHALL
    equal 1.0 (within floating-point tolerance of 1e-6).

    **Validates: Requirements 2.4**
    """

    @given(vector=embedding_vector_strategy)
    @settings(max_examples=200)
    def test_normalized_vector_has_unit_norm(self, vector):
        """
        For any random float vector of dimension CLIP_DIM, after L2 normalization,
        its L2 norm equals 1.0 within tolerance 1e-4 (float32 precision).

        **Validates: Requirements 2.4**
        """
        assume(np.linalg.norm(vector) > 0)
        normalized = l2_normalize(vector)
        norm = np.linalg.norm(normalized)
        assert abs(norm - 1.0) < 1e-4, (
            f"Expected L2 norm == 1.0 (±1e-4), got {norm}. "
            f"Original norm was {np.linalg.norm(vector)}"
        )

    @given(matrix=embedding_matrix_strategy)
    @settings(max_examples=100)
    def test_all_rows_in_normalized_matrix_have_unit_norm(self, matrix):
        """
        For any embedding matrix where rows are L2-normalized, every row's
        L2 norm equals 1.0 within tolerance 1e-4 (float32 precision).

        **Validates: Requirements 2.4**
        """
        row_norms = np.linalg.norm(matrix, axis=1)
        assume(np.all(row_norms > 0))
        normalized_matrix = matrix / row_norms[:, np.newaxis]
        result_norms = np.linalg.norm(normalized_matrix, axis=1)
        for i, norm in enumerate(result_norms):
            assert abs(norm - 1.0) < 1e-4, (
                f"Row {i}: expected L2 norm == 1.0 (±1e-4), got {norm}"
            )

    @given(matrix=embedding_matrix_strategy)
    @settings(max_examples=50)
    def test_stored_embeddings_maintain_unit_norm_after_save_load(self, matrix):
        """
        For any embedding matrix with normalized rows, saving to .npy and loading
        via EmbeddingStore preserves unit norm for all rows.

        **Validates: Requirements 2.4**
        """
        row_norms = np.linalg.norm(matrix, axis=1)
        assume(np.all(row_norms > 1e-3))
        normalized_matrix = (matrix / row_norms[:, np.newaxis]).astype(np.float32)
        # Verify normalization succeeded before saving
        check_norms = np.linalg.norm(normalized_matrix, axis=1)
        assume(np.all(np.abs(check_norms - 1.0) < 1e-4))

        n_rows = normalized_matrix.shape[0]
        card_ids = [f"CARD_{i:04d}" for i in range(n_rows)]

        with tempfile.TemporaryDirectory() as tmpdir:
            embeddings_path = str(Path(tmpdir) / "embeddings.npy")
            card_index_path = str(Path(tmpdir) / "card_index.json")

            np.save(embeddings_path, normalized_matrix)
            with open(card_index_path, "w") as f:
                json.dump(card_ids, f)

            store = EmbeddingStore(embeddings_path, card_index_path)
            assert store.is_available, "EmbeddingStore should be available after loading"

            loaded_norms = np.linalg.norm(store.embeddings, axis=1)
            for i, norm in enumerate(loaded_norms):
                assert abs(norm - 1.0) < 1e-4, (
                    f"Loaded row {i}: expected L2 norm == 1.0 (±1e-4), got {norm}"
                )

    @given(vector=embedding_vector_strategy)
    @settings(max_examples=100)
    def test_normalization_is_idempotent(self, vector):
        """
        Normalizing an already-normalized vector yields the same vector
        (norm remains 1.0). This ensures repeated normalization doesn't drift.

        **Validates: Requirements 2.4**
        """
        assume(np.linalg.norm(vector) > 0)
        normalized_once = l2_normalize(vector)
        normalized_twice = l2_normalize(normalized_once)

        norm_once = np.linalg.norm(normalized_once)
        norm_twice = np.linalg.norm(normalized_twice)

        assert abs(norm_once - 1.0) < 1e-6
        assert abs(norm_twice - 1.0) < 1e-6
        assert np.allclose(normalized_once, normalized_twice, atol=1e-6), (
            "Normalization should be idempotent"
        )


# --- Property 1: Embedding Dimension Invariant (updated for CLIP) ---

import torch

# Strategy for valid image dimensions
image_height_strategy = st.integers(min_value=16, max_value=512)
image_width_strategy = st.integers(min_value=16, max_value=512)


def _make_random_rgb_image(height: int, width: int) -> np.ndarray:
    """Create a random RGB image as a numpy array (H, W, 3) with uint8 values."""
    return np.random.randint(0, 256, size=(height, width, 3), dtype=np.uint8)


def _create_classifier_with_mock(dim: int = CLIP_DIM):
    """
    Create an SWUCardClassifier instance with a mocked CLIP model.

    Mocks _load_clip_model to avoid downloading actual weights while
    preserving the embedding dimension and normalization logic.
    """
    # Create a mock embedding store
    with patch.object(EmbeddingStore, '_load'):
        store = EmbeddingStore.__new__(EmbeddingStore)
        store.embeddings = np.random.randn(10, dim).astype(np.float32)
        norms = np.linalg.norm(store.embeddings, axis=1, keepdims=True)
        store.embeddings = store.embeddings / norms
        store.card_ids = [f"card_{i}" for i in range(10)]

    # Create a mock CLIP model that outputs dim-dimensional vectors
    mock_model = MagicMock()
    mock_model.eval = MagicMock(return_value=mock_model)

    def mock_encode_image(tensor):
        """Simulate CLIP encode_image: returns (batch, dim) tensor."""
        batch_size = tensor.shape[0] if hasattr(tensor, 'shape') else 1
        return torch.from_numpy(
            np.random.randn(batch_size, dim).astype(np.float32)
        )

    mock_model.encode_image = MagicMock(side_effect=mock_encode_image)

    # Mock preprocess: accepts PIL image, returns a torch tensor
    def mock_preprocess(pil_image):
        return torch.randn(3, 224, 224)

    with patch.object(SWUCardClassifier, '_load_clip_model',
                      return_value=(mock_model, mock_preprocess)):
        with patch('classify_swu.EMBEDDING_DIM', dim):
            classifier = SWUCardClassifier(embedding_store=store, device="cpu")

    return classifier


class TestEmbeddingDimensionInvariant:
    """
    Property 1: Embedding Dimension Invariant

    For any valid card image processed by the CLIP feature extractor,
    the resulting embedding vector SHALL have exactly CLIP_DIM dimensions.

    **Validates: Requirements 1.4**
    """

    @given(
        height=image_height_strategy,
        width=image_width_strategy,
    )
    @settings(max_examples=100)
    def test_embedding_always_has_clip_dimensions(self, height, width):
        """
        For any valid RGB image of arbitrary dimensions (H x W x 3),
        compute_embedding() SHALL return a vector with exactly CLIP_DIM elements.

        **Validates: Requirements 1.4**
        """
        image = _make_random_rgb_image(height, width)
        classifier = _create_classifier_with_mock()
        embedding = classifier.compute_embedding(image)

        assert embedding.shape == (CLIP_DIM,), (
            f"Expected embedding shape ({CLIP_DIM},), got {embedding.shape} "
            f"for input image of shape ({height}, {width}, 3)"
        )

    @given(
        height=image_height_strategy,
        width=image_width_strategy,
    )
    @settings(max_examples=50)
    def test_embedding_is_1d_numpy_array(self, height, width):
        """
        The returned embedding SHALL be a 1-D numpy ndarray with exactly
        CLIP_DIM elements.

        **Validates: Requirements 1.4**
        """
        image = _make_random_rgb_image(height, width)
        classifier = _create_classifier_with_mock()
        embedding = classifier.compute_embedding(image)

        assert isinstance(embedding, np.ndarray), (
            f"Expected numpy ndarray, got {type(embedding)}"
        )
        assert embedding.ndim == 1, (
            f"Embedding should be 1-D, got {embedding.ndim} dimensions"
        )
        assert len(embedding) == CLIP_DIM, (
            f"Embedding length {len(embedding)} != {CLIP_DIM}"
        )

    @given(
        height=image_height_strategy,
        width=image_width_strategy,
    )
    @settings(max_examples=50)
    def test_embedding_dimension_independent_of_input_size(self, height, width):
        """
        Regardless of input image dimensions (as long as they are valid RGB images),
        the embedding output is always exactly CLIP_DIM dimensions.

        **Validates: Requirements 1.4**
        """
        image = _make_random_rgb_image(height, width)
        classifier = _create_classifier_with_mock()
        embedding = classifier.compute_embedding(image)

        assert embedding.shape == (CLIP_DIM,), (
            f"Embedding shape {embedding.shape} != ({CLIP_DIM},) "
            f"for image of size ({height}, {width}, 3). "
            f"The preprocessing should normalize any input size to produce {CLIP_DIM} dims."
        )


# --- Property 7: Top-N Results Sorted Descending ---

# Strategy for number of cards in the store (at least 1)
num_cards_strategy = st.integers(min_value=1, max_value=50)

# Strategy for top_n parameter (at least 1)
top_n_strategy = st.integers(min_value=1, max_value=30)


def _make_unit_normalized_matrix(n_cards: int, dim: int = CLIP_DIM) -> np.ndarray:
    """Create a matrix of n_cards unit-normalized random embeddings."""
    rng = np.random.default_rng()
    matrix = rng.standard_normal((n_cards, dim)).astype(np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    while np.any(norms == 0):
        zero_mask = (norms.flatten() == 0)
        matrix[zero_mask] = rng.standard_normal((zero_mask.sum(), dim)).astype(np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / norms


def _make_unit_normalized_vector(dim: int = CLIP_DIM) -> np.ndarray:
    """Create a single unit-normalized random embedding vector."""
    rng = np.random.default_rng()
    vec = rng.standard_normal(dim).astype(np.float32)
    norm = np.linalg.norm(vec)
    while norm == 0:
        vec = rng.standard_normal(dim).astype(np.float32)
        norm = np.linalg.norm(vec)
    return vec / norm


def _create_classifier_for_top_n(n_cards: int, dim: int = CLIP_DIM):
    """
    Create an SWUCardClassifier with a real EmbeddingStore containing
    n_cards unit-normalized embeddings, and a mocked compute_embedding
    that returns a random unit-normalized query vector.
    """
    with patch.object(EmbeddingStore, '_load'):
        store = EmbeddingStore.__new__(EmbeddingStore)
        store.embeddings = _make_unit_normalized_matrix(n_cards, dim)
        store.card_ids = [f"CARD_{i:04d}" for i in range(n_cards)]

    mock_model = MagicMock()
    mock_model.eval = MagicMock(return_value=mock_model)

    def mock_preprocess(pil_image):
        return torch.randn(3, 224, 224)

    with patch.object(SWUCardClassifier, '_load_clip_model',
                      return_value=(mock_model, mock_preprocess)):
        with patch('classify_swu.EMBEDDING_DIM', dim):
            classifier = SWUCardClassifier(embedding_store=store, device="cpu")

    # Mock compute_embedding to return a random unit-normalized vector
    query_embedding = _make_unit_normalized_vector(dim)
    classifier.compute_embedding = MagicMock(return_value=query_embedding)

    return classifier


class TestTopNSortedDescending:
    """
    Property 7: Top-N Results Sorted Descending

    For any classification result containing multiple matches, the confidence
    scores SHALL be in strictly non-increasing order, and the result list length
    SHALL be at most min(N, total_cards_in_store).

    **Validates: Requirements 5.3**
    """

    @given(
        n_cards=num_cards_strategy,
        top_n=top_n_strategy,
    )
    @settings(max_examples=200)
    def test_results_sorted_by_descending_confidence(self, n_cards, top_n):
        """
        For any EmbeddingStore with n_cards and any top_n value,
        classify() SHALL return results where confidence[i] >= confidence[i+1].

        **Validates: Requirements 5.3**
        """
        classifier = _create_classifier_for_top_n(n_cards)
        dummy_image = np.zeros((64, 64, 3), dtype=np.uint8)
        results = classifier.classify(dummy_image, top_n=top_n)

        confidences = [r["confidence"] for r in results]
        for i in range(len(confidences) - 1):
            assert confidences[i] >= confidences[i + 1], (
                f"Results not sorted descending: confidence[{i}]={confidences[i]} "
                f"< confidence[{i+1}]={confidences[i+1]}. "
                f"Full confidence list: {confidences}"
            )

    @given(
        n_cards=num_cards_strategy,
        top_n=top_n_strategy,
    )
    @settings(max_examples=200)
    def test_result_length_at_most_min_topn_total_cards(self, n_cards, top_n):
        """
        For any EmbeddingStore with n_cards and any top_n value,
        the result list length SHALL be <= min(top_n, total_cards_in_store).

        **Validates: Requirements 5.3**
        """
        classifier = _create_classifier_for_top_n(n_cards)
        dummy_image = np.zeros((64, 64, 3), dtype=np.uint8)
        results = classifier.classify(dummy_image, top_n=top_n)

        expected_max_length = min(top_n, n_cards)
        assert len(results) <= expected_max_length, (
            f"Result list length {len(results)} exceeds min(top_n={top_n}, "
            f"total_cards={n_cards}) = {expected_max_length}"
        )

    @given(
        n_cards=num_cards_strategy,
        top_n=top_n_strategy,
    )
    @settings(max_examples=200)
    def test_all_confidences_in_valid_cosine_range(self, n_cards, top_n):
        """
        For any classification result, all confidence scores SHALL be valid
        cosine similarity values (between -1 and 1 inclusive for unit vectors).

        **Validates: Requirements 5.3**
        """
        classifier = _create_classifier_for_top_n(n_cards)
        dummy_image = np.zeros((64, 64, 3), dtype=np.uint8)
        results = classifier.classify(dummy_image, top_n=top_n)

        for i, r in enumerate(results):
            confidence = r["confidence"]
            assert -1.0 <= confidence <= 1.0 + 1e-6, (
                f"Confidence[{i}]={confidence} is outside valid cosine range [-1, 1]."
            )


# --- Property 6: Cosine Similarity via Dot Product ---

# Strategy for embedding dimension (fixed at CLIP_DIM per design)
EMBEDDING_DIM = CLIP_DIM


def _generate_unit_normalized_vector(dim: int) -> np.ndarray:
    """Generate a random unit-normalized vector of given dimension."""
    vec = np.random.randn(dim).astype(np.float64)
    norm = np.linalg.norm(vec)
    if norm == 0:
        vec[0] = 1.0
        norm = 1.0
    return (vec / norm).astype(np.float64)


def _cosine_similarity_reference(a: np.ndarray, b: np.ndarray) -> float:
    """
    Compute cosine similarity using the standard formula:
    cos_sim(a, b) = (a · b) / (||a|| * ||b||)
    """
    dot = np.dot(a, b)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# Strategy for generating unit-normalized vectors
unit_vector_strategy = arrays(
    dtype=np.float64,
    shape=(EMBEDDING_DIM,),
    elements=st.floats(
        min_value=-10.0,
        max_value=10.0,
        allow_nan=False,
        allow_infinity=False,
    ),
).filter(lambda v: np.linalg.norm(v) > 1e-10).map(
    lambda v: v / np.linalg.norm(v)
)

# Strategy for generating unit-normalized matrices (N x EMBEDDING_DIM)
unit_matrix_strategy = st.integers(min_value=1, max_value=30).flatmap(
    lambda n: arrays(
        dtype=np.float64,
        shape=(n, EMBEDDING_DIM),
        elements=st.floats(
            min_value=-10.0,
            max_value=10.0,
            allow_nan=False,
            allow_infinity=False,
        ),
    ).filter(
        lambda m: np.all(np.linalg.norm(m, axis=1) > 1e-10)
    ).map(
        lambda m: m / np.linalg.norm(m, axis=1, keepdims=True)
    )
)


class TestCosineSimilarityViaDotProduct:
    """
    Property 6: Cosine Similarity via Dot Product

    For any unit-normalized query vector and unit-normalized embedding matrix,
    the cosine similarity scores SHALL equal the matrix-vector dot product.

    **Validates: Requirements 5.2**
    """

    @given(query=unit_vector_strategy, matrix=unit_matrix_strategy)
    @settings(max_examples=200)
    def test_dot_product_equals_cosine_similarity_for_unit_vectors(self, query, matrix):
        """
        For any unit-normalized query vector and unit-normalized matrix,
        matrix @ query SHALL equal the cosine similarity computed via
        the standard formula for every row.

        **Validates: Requirements 5.2**
        """
        dot_product_scores = matrix @ query
        cosine_scores = np.array([
            _cosine_similarity_reference(row, query) for row in matrix
        ])

        np.testing.assert_allclose(
            dot_product_scores,
            cosine_scores,
            atol=1e-10,
            err_msg=(
                "Dot product scores do not match cosine similarity scores "
                "for unit-normalized vectors."
            ),
        )

    @given(query=unit_vector_strategy, matrix=unit_matrix_strategy)
    @settings(max_examples=100)
    def test_dot_product_scores_bounded_minus_one_to_one(self, query, matrix):
        """
        For unit-normalized vectors, dot product (cosine similarity) values
        SHALL always be in the range [-1.0, 1.0].

        **Validates: Requirements 5.2**
        """
        scores = matrix @ query
        assert np.all(scores >= -1.0 - 1e-10), f"Found score below -1.0: {np.min(scores)}"
        assert np.all(scores <= 1.0 + 1e-10), f"Found score above 1.0: {np.max(scores)}"

    @given(query=unit_vector_strategy)
    @settings(max_examples=100)
    def test_self_similarity_equals_one(self, query):
        """
        The dot product of a unit-normalized vector with itself SHALL equal 1.0.

        **Validates: Requirements 5.2**
        """
        self_similarity = np.dot(query, query)
        assert abs(self_similarity - 1.0) < 1e-10, (
            f"Self-similarity should be 1.0, got {self_similarity}"
        )

    @given(query=unit_vector_strategy, matrix=unit_matrix_strategy)
    @settings(max_examples=100)
    def test_dot_product_ordering_matches_cosine_ordering(self, query, matrix):
        """
        The sorted scores by dot product SHALL match sorted scores by cosine
        similarity for unit-normalized vectors.

        **Validates: Requirements 5.2**
        """
        dot_product_scores = matrix @ query
        cosine_scores = np.array([
            _cosine_similarity_reference(row, query) for row in matrix
        ])

        dot_sorted = np.sort(dot_product_scores)[::-1]
        cosine_sorted = np.sort(cosine_scores)[::-1]

        np.testing.assert_allclose(
            dot_sorted,
            cosine_sorted,
            atol=1e-10,
            err_msg="Sorted dot product scores do not match sorted cosine scores",
        )


# --- Property 14: Preprocessing Determinism ---

import hashlib


def _create_deterministic_classifier(dim: int = CLIP_DIM):
    """
    Create a classifier with a deterministic mock pipeline.

    The mock model produces the same output for the same input,
    simulating the real stateless/deterministic preprocessing pipeline.
    """
    with patch.object(EmbeddingStore, '_load'):
        store = EmbeddingStore.__new__(EmbeddingStore)
        store.embeddings = np.random.randn(10, dim).astype(np.float32)
        norms = np.linalg.norm(store.embeddings, axis=1, keepdims=True)
        store.embeddings = store.embeddings / norms
        store.card_ids = [f"card_{i}" for i in range(10)]

    mock_model = MagicMock()
    mock_model.eval = MagicMock(return_value=mock_model)

    def deterministic_encode_image(tensor):
        """Simulate CLIP encode_image deterministically using input hash as seed."""
        if hasattr(tensor, 'numpy'):
            data = tensor.numpy()
        else:
            data = np.zeros((1, 3, 224, 224), dtype=np.float32)
        data_bytes = data.tobytes()
        seed = int(hashlib.md5(data_bytes).hexdigest()[:8], 16)
        rng = np.random.RandomState(seed)
        output_data = rng.randn(1, dim).astype(np.float32)
        return torch.from_numpy(output_data)

    mock_model.encode_image = MagicMock(side_effect=deterministic_encode_image)

    def deterministic_preprocess(pil_image):
        """Simulate CLIP preprocess deterministically using pixel data hash."""
        img_array = np.array(pil_image)
        data_bytes = img_array.tobytes()
        seed = int(hashlib.md5(data_bytes).hexdigest()[:8], 16)
        rng = np.random.RandomState(seed)
        return torch.from_numpy(rng.randn(3, 224, 224).astype(np.float32))

    with patch.object(SWUCardClassifier, '_load_clip_model',
                      return_value=(mock_model, deterministic_preprocess)):
        with patch('classify_swu.EMBEDDING_DIM', dim):
            classifier = SWUCardClassifier(embedding_store=store, device="cpu")

    return classifier


class TestPreprocessingDeterminism:
    """
    Property 14: Preprocessing Determinism

    For any single image, applying the preprocessing transform multiple times
    SHALL produce the same tensor output (the transform is deterministic).

    **Validates: Requirements 5.1**
    """

    @given(
        height=st.integers(min_value=16, max_value=512),
        width=st.integers(min_value=16, max_value=512),
    )
    @settings(max_examples=100)
    def test_transform_produces_identical_output_on_repeated_applications(self, height, width):
        """
        For any random RGB image, applying the preprocessing transform multiple
        times (3 applications) produces the exact same tensor each time.

        **Validates: Requirements 5.1**
        """
        image = _make_random_rgb_image(height, width)
        classifier = _create_deterministic_classifier()

        embedding_1 = classifier.compute_embedding(image)
        embedding_2 = classifier.compute_embedding(image)
        embedding_3 = classifier.compute_embedding(image)

        assert np.array_equal(embedding_1, embedding_2), (
            f"First and second application produced different results.\n"
            f"Max difference: {np.max(np.abs(embedding_1 - embedding_2))}"
        )
        assert np.array_equal(embedding_2, embedding_3), (
            f"Second and third application produced different results.\n"
            f"Max difference: {np.max(np.abs(embedding_2 - embedding_3))}"
        )

    @given(
        height=st.integers(min_value=16, max_value=512),
        width=st.integers(min_value=16, max_value=512),
    )
    @settings(max_examples=50)
    def test_transform_output_shape_is_consistent_across_calls(self, height, width):
        """
        For any image, repeated applications of the preprocessing transform
        always produce embeddings of the same shape.

        **Validates: Requirements 5.1**
        """
        image = _make_random_rgb_image(height, width)
        classifier = _create_deterministic_classifier()

        shapes = set()
        for _ in range(3):
            embedding = classifier.compute_embedding(image)
            shapes.add(embedding.shape)

        assert len(shapes) == 1, (
            f"Expected consistent shape across calls, got different shapes: {shapes}"
        )
        assert (CLIP_DIM,) in shapes, (
            f"Expected shape ({CLIP_DIM},), got {shapes}"
        )


# --- Property 8: Threshold Flagging Correctness ---


class TestThresholdFlaggingCorrectness:
    """
    Property 8: Threshold Flagging Correctness

    For any classification match result, `meets_threshold` SHALL be true
    if and only if `confidence >= CONFIDENCE_THRESHOLD`.

    **Validates: Requirements 5.4**
    """

    @given(
        n_cards=st.integers(min_value=1, max_value=50),
        top_n=st.integers(min_value=1, max_value=10),
        image_height=st.integers(min_value=16, max_value=256),
        image_width=st.integers(min_value=16, max_value=256),
    )
    @settings(max_examples=100)
    def test_meets_threshold_matches_confidence_comparison(
        self, n_cards, top_n, image_height, image_width
    ):
        """
        For any EmbeddingStore with random unit-normalized embeddings and any
        random query embedding, every match in classify() results has
        meets_threshold == (confidence >= CONFIDENCE_THRESHOLD).

        **Validates: Requirements 5.4**
        """
        from swu_config import CONFIDENCE_THRESHOLD

        raw_matrix = np.random.randn(n_cards, CLIP_DIM).astype(np.float32)
        norms = np.linalg.norm(raw_matrix, axis=1, keepdims=True)
        assume(np.all(norms > 0))
        unit_matrix = raw_matrix / norms

        card_ids = [f"CARD_{i:04d}" for i in range(n_cards)]

        with patch.object(EmbeddingStore, '_load'):
            store = EmbeddingStore.__new__(EmbeddingStore)
            store.embeddings = unit_matrix
            store.card_ids = card_ids

        query_raw = np.random.randn(CLIP_DIM).astype(np.float32)
        query_norm = np.linalg.norm(query_raw)
        assume(query_norm > 0)
        query_unit = query_raw / query_norm

        mock_model = MagicMock()
        mock_model.eval = MagicMock(return_value=mock_model)

        def mock_preprocess(pil_image):
            return torch.randn(3, 224, 224)

        with patch.object(SWUCardClassifier, '_load_clip_model',
                          return_value=(mock_model, mock_preprocess)):
            with patch('classify_swu.EMBEDDING_DIM', CLIP_DIM):
                classifier = SWUCardClassifier(embedding_store=store, device="cpu")

        with patch.object(classifier, 'compute_embedding', return_value=query_unit):
            image = np.random.randint(0, 256, size=(image_height, image_width, 3), dtype=np.uint8)
            results = classifier.classify(image, top_n=top_n)

        for result in results:
            expected_flag = result["confidence"] >= CONFIDENCE_THRESHOLD
            assert result["meets_threshold"] == expected_flag, (
                f"Threshold flagging mismatch for card {result['card_id']}: "
                f"confidence={result['confidence']}, "
                f"meets_threshold={result['meets_threshold']}, "
                f"expected meets_threshold={expected_flag} "
                f"(CONFIDENCE_THRESHOLD={CONFIDENCE_THRESHOLD})"
            )

    @given(
        n_cards=st.integers(min_value=1, max_value=30),
        top_n=st.integers(min_value=1, max_value=10),
    )
    @settings(max_examples=100)
    def test_threshold_boundary_values(self, n_cards, top_n):
        """
        Validates threshold flagging at boundary conditions.

        **Validates: Requirements 5.4**
        """
        from swu_config import CONFIDENCE_THRESHOLD

        raw_matrix = np.random.randn(n_cards, CLIP_DIM).astype(np.float32)
        norms = np.linalg.norm(raw_matrix, axis=1, keepdims=True)
        assume(np.all(norms > 0))
        unit_matrix = raw_matrix / norms

        card_ids = [f"CARD_{i:04d}" for i in range(n_cards)]

        with patch.object(EmbeddingStore, '_load'):
            store = EmbeddingStore.__new__(EmbeddingStore)
            store.embeddings = unit_matrix
            store.card_ids = card_ids

        query_raw = np.random.randn(CLIP_DIM).astype(np.float32)
        query_norm = np.linalg.norm(query_raw)
        assume(query_norm > 0)
        query_unit = query_raw / query_norm

        mock_model = MagicMock()
        mock_model.eval = MagicMock(return_value=mock_model)

        def mock_preprocess(pil_image):
            return torch.randn(3, 224, 224)

        with patch.object(SWUCardClassifier, '_load_clip_model',
                          return_value=(mock_model, mock_preprocess)):
            with patch('classify_swu.EMBEDDING_DIM', CLIP_DIM):
                classifier = SWUCardClassifier(embedding_store=store, device="cpu")

        with patch.object(classifier, 'compute_embedding', return_value=query_unit):
            image = np.random.randint(0, 256, size=(64, 64, 3), dtype=np.uint8)
            results = classifier.classify(image, top_n=top_n)

        for result in results:
            confidence = result["confidence"]
            meets = result["meets_threshold"]
            if confidence >= CONFIDENCE_THRESHOLD:
                assert meets is True, (
                    f"confidence={confidence} >= threshold={CONFIDENCE_THRESHOLD} "
                    f"but meets_threshold is False"
                )
            else:
                assert meets is False, (
                    f"confidence={confidence} < threshold={CONFIDENCE_THRESHOLD} "
                    f"but meets_threshold is True"
                )


# --- Property 9: Classification Result Structure ---


class TestClassificationResultStructure:
    """
    Property 9: Classification Result Structure

    For any match in a classification response, the result SHALL contain the fields:
    card_id (string), confidence (float), rank (int), meets_threshold (bool),
    and card_data (dict).

    **Validates: Requirements 6.5**
    """

    @given(
        n_cards=st.integers(min_value=1, max_value=50),
        top_n=st.integers(min_value=1, max_value=10),
        height=st.integers(min_value=16, max_value=256),
        width=st.integers(min_value=16, max_value=256),
    )
    @settings(max_examples=100)
    def test_every_result_contains_required_fields(self, n_cards, top_n, height, width):
        """
        For any classification call, every result dict SHALL contain card_id,
        confidence, rank, meets_threshold, and card_data fields.

        **Validates: Requirements 6.5**
        """
        classifier = _create_classifier_with_mock()
        image = np.random.randint(0, 256, size=(height, width, 3), dtype=np.uint8)
        results = classifier.classify(image, top_n=top_n)

        assert len(results) > 0, "Should return at least one result when store is available"
        assert len(results) <= min(top_n, 10), (
            f"Results length {len(results)} exceeds min(top_n={top_n}, n_cards=10)"
        )

        for i, match in enumerate(results):
            assert "card_id" in match, f"Result {i} missing 'card_id' field"
            assert "confidence" in match, f"Result {i} missing 'confidence' field"
            assert "rank" in match, f"Result {i} missing 'rank' field"
            assert "meets_threshold" in match, f"Result {i} missing 'meets_threshold' field"
            assert "card_data" in match, f"Result {i} missing 'card_data' field"

            assert isinstance(match["card_id"], str)
            assert isinstance(match["confidence"], float)
            assert isinstance(match["rank"], int)
            assert isinstance(match["meets_threshold"], bool)
            assert isinstance(match["card_data"], dict)

    @given(
        n_cards=st.integers(min_value=1, max_value=20),
        top_n=st.integers(min_value=1, max_value=10),
    )
    @settings(max_examples=50)
    def test_card_id_comes_from_store(self, n_cards, top_n):
        """
        For any classification result, the card_id field SHALL be a value
        that exists in the embedding store's card_ids list.

        **Validates: Requirements 6.5**
        """
        classifier = _create_classifier_for_top_n(n_cards)
        image = np.random.randint(0, 256, size=(64, 64, 3), dtype=np.uint8)
        results = classifier.classify(image, top_n=top_n)

        for i, match in enumerate(results):
            assert match["card_id"] in classifier.store.card_ids, (
                f"Result {i}: card_id '{match['card_id']}' not in store's card_ids"
            )

    @given(
        n_cards=st.integers(min_value=1, max_value=20),
        top_n=st.integers(min_value=1, max_value=10),
    )
    @settings(max_examples=50)
    def test_rank_is_sequential_starting_from_one(self, n_cards, top_n):
        """
        For any classification result, the rank field SHALL be sequential
        integers starting from 1.

        **Validates: Requirements 6.5**
        """
        classifier = _create_classifier_for_top_n(n_cards)
        image = np.random.randint(0, 256, size=(64, 64, 3), dtype=np.uint8)
        results = classifier.classify(image, top_n=top_n)

        expected_ranks = list(range(1, len(results) + 1))
        actual_ranks = [match["rank"] for match in results]
        assert actual_ranks == expected_ranks, (
            f"Ranks should be sequential from 1, got {actual_ranks}"
        )
