"""Property-based tests for CLIP Classifier preprocessing and classify_among ordering.

Uses Hypothesis to verify correctness properties from the design document.
# Feature: clip-embeddings-migration, Property 1: CLIP Preprocessing Produces Correct Tensor Shape
# Feature: clip-embeddings-migration, Property 9: classify_among Ordering
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import torch
from hypothesis import given, settings, assume, strategies as st
from PIL import Image

import open_clip


# --- Fixtures: Get CLIP preprocess transforms (lightweight, no model loading) ---

@pytest.fixture(scope="module")
def vit_b32_preprocess():
    """Get the preprocessing transform for ViT-B-32 (224x224 input)."""
    return open_clip.image_transform(224, is_train=False)


@pytest.fixture(scope="module")
def vit_l14_preprocess():
    """Get the preprocessing transform for ViT-L-14 (336x336 input)."""
    return open_clip.image_transform(336, is_train=False)


# --- Helper ---

def _random_image(height: int, width: int) -> np.ndarray:
    """Generate a random RGB image as numpy array (H, W, 3) with uint8 values."""
    return np.random.randint(0, 256, size=(height, width, 3), dtype=np.uint8)


# --- Property Tests ---

class TestPropertyCLIPPreprocessingShape:
    """Property 1: CLIP Preprocessing Produces Correct Tensor Shape.

    *For any* valid image (NumPy array with height >= 10 and width >= 10 and
    3 color channels), when preprocessed by the Classifier's CLIP transform,
    the resulting tensor SHALL have shape (1, 3, S, S) where S is 224 for
    ViT-B-32 or 336 for ViT-L-14.

    **Validates: Requirements 1.2**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        height=st.integers(min_value=10, max_value=2000),
        width=st.integers(min_value=10, max_value=2000),
    )
    def test_vit_b32_preprocessing_shape(self, height, width, vit_b32_preprocess):
        """Feature: clip-embeddings-migration, Property 1: CLIP Preprocessing Produces Correct Tensor Shape (ViT-B-32)."""
        # Generate random image
        image_np = _random_image(height, width)

        # Convert to PIL Image (same as SWUCardClassifier.compute_embedding does)
        pil_image = Image.fromarray(image_np)
        assert pil_image.mode == "RGB"

        # Apply CLIP preprocess transform
        tensor = vit_b32_preprocess(pil_image)

        # Add batch dimension (as done in compute_embedding)
        tensor = tensor.unsqueeze(0)

        # Verify shape is (1, 3, 224, 224) for ViT-B-32
        assert tensor.shape == (1, 3, 224, 224), (
            f"Expected shape (1, 3, 224, 224) for ViT-B-32 but got {tuple(tensor.shape)} "
            f"for input image of size ({height}, {width}, 3)"
        )

    @settings(max_examples=100, deadline=None)
    @given(
        height=st.integers(min_value=10, max_value=2000),
        width=st.integers(min_value=10, max_value=2000),
    )
    def test_vit_l14_preprocessing_shape(self, height, width, vit_l14_preprocess):
        """Feature: clip-embeddings-migration, Property 1: CLIP Preprocessing Produces Correct Tensor Shape (ViT-L-14)."""
        # Generate random image
        image_np = _random_image(height, width)

        # Convert to PIL Image (same as SWUCardClassifier.compute_embedding does)
        pil_image = Image.fromarray(image_np)
        assert pil_image.mode == "RGB"

        # Apply CLIP preprocess transform
        tensor = vit_l14_preprocess(pil_image)

        # Add batch dimension (as done in compute_embedding)
        tensor = tensor.unsqueeze(0)

        # Verify shape is (1, 3, 336, 336) for ViT-L-14
        assert tensor.shape == (1, 3, 336, 336), (
            f"Expected shape (1, 3, 336, 336) for ViT-L-14 but got {tuple(tensor.shape)} "
            f"for input image of size ({height}, {width}, 3)"
        )


# --- Property 9: classify_among Ordering ---

from classify_swu import EmbeddingStore, SWUCardClassifier


def _make_unit_vector(dim: int, rng: np.random.Generator = None) -> np.ndarray:
    """Create a single random unit-normalized vector."""
    if rng is None:
        rng = np.random.default_rng()
    vec = rng.standard_normal(dim).astype(np.float32)
    norm = np.linalg.norm(vec)
    while norm < 1e-8:
        vec = rng.standard_normal(dim).astype(np.float32)
        norm = np.linalg.norm(vec)
    return vec / norm


def _make_unit_matrix(n: int, dim: int, rng: np.random.Generator = None) -> np.ndarray:
    """Create a matrix of n unit-normalized random embeddings."""
    if rng is None:
        rng = np.random.default_rng()
    matrix = rng.standard_normal((n, dim)).astype(np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    while np.any(norms < 1e-8):
        bad = (norms.flatten() < 1e-8)
        matrix[bad] = rng.standard_normal((bad.sum(), dim)).astype(np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / norms


def _create_classifier_for_classify_among(n_cards: int, dim: int = 512):
    """
    Create an SWUCardClassifier with:
    - A real EmbeddingStore containing n_cards unit-normalized embeddings
    - A mocked CLIP model whose encode_image returns a random tensor

    The mock model's encode_image returns a random float tensor of shape (1, dim)
    that, when processed through compute_embedding()'s L2-normalization, produces
    a valid unit vector.
    """
    # Build a real EmbeddingStore (bypassing file loading)
    rng = np.random.default_rng()
    with patch.object(EmbeddingStore, '_load'):
        store = EmbeddingStore.__new__(EmbeddingStore)
        store.embeddings = _make_unit_matrix(n_cards, dim, rng)
        store.card_ids = [f"CARD_{i:04d}" for i in range(n_cards)]

    # Create a mock CLIP model
    mock_model = MagicMock()
    mock_model.eval = MagicMock(return_value=mock_model)

    # encode_image returns a torch tensor of shape (1, dim) with random values
    def mock_encode_image(tensor):
        """Simulate CLIP encode_image returning a (1, dim) tensor."""
        vec = rng.standard_normal((1, dim)).astype(np.float32)
        return torch.from_numpy(vec)

    mock_model.encode_image = MagicMock(side_effect=mock_encode_image)

    # Mock preprocess: accepts a PIL image, returns a torch tensor of shape (3, 224, 224)
    def mock_preprocess(pil_image):
        return torch.randn(3, 224, 224)

    # Patch _load_clip_model to avoid actually loading CLIP weights
    with patch.object(SWUCardClassifier, '_load_clip_model', return_value=(mock_model, mock_preprocess)):
        with patch('classify_swu.EMBEDDING_DIM', dim):
            classifier = SWUCardClassifier(embedding_store=store, device="cpu")

    return classifier, store


class TestPropertyClassifyAmongOrdering:
    """Property 9: classify_among Ordering.

    *For any* set of candidate cards with stored embeddings and any query image,
    `classify_among()` SHALL return results sorted in strictly non-increasing
    order of cosine similarity scores.

    **Validates: Requirements 7.1**
    """

    # Feature: clip-embeddings-migration, Property 9: classify_among Ordering

    @settings(max_examples=100, deadline=None)
    @given(
        n_cards=st.integers(min_value=2, max_value=50),
        n_candidates=st.integers(min_value=2, max_value=20),
    )
    def test_classify_among_returns_results_in_non_increasing_similarity_order(
        self, n_cards, n_candidates
    ):
        """
        For any set of candidate cards with stored embeddings and any query image,
        classify_among() returns results sorted in non-increasing order of
        cosine similarity scores.

        **Validates: Requirements 7.1**
        """
        # Ensure we don't request more candidates than available cards
        n_candidates = min(n_candidates, n_cards)

        classifier, store = _create_classifier_for_classify_among(n_cards, dim=512)

        # Build candidate list - a subset of the store's card_ids
        candidates = [
            {"id": store.card_ids[i], "name": f"Card {i}"}
            for i in range(n_candidates)
        ]

        # Create a dummy image (valid enough for compute_embedding to process)
        dummy_image = np.random.randint(0, 256, size=(64, 64, 3), dtype=np.uint8)

        # Call classify_among
        results = classifier.classify_among(dummy_image, candidates)

        # PROPERTY: results are in non-increasing order of similarity
        assert len(results) == n_candidates, (
            f"Expected {n_candidates} results but got {len(results)}"
        )

        similarities = [r["similarity"] for r in results]
        for i in range(len(similarities) - 1):
            assert similarities[i] >= similarities[i + 1], (
                f"Results not sorted in non-increasing order: "
                f"similarity[{i}]={similarities[i]} < similarity[{i+1}]={similarities[i+1]}. "
                f"Full similarity list: {similarities}"
            )

    @settings(max_examples=100, deadline=None)
    @given(
        n_cards=st.integers(min_value=2, max_value=50),
        n_candidates=st.integers(min_value=1, max_value=20),
    )
    def test_classify_among_results_contain_card_and_similarity_keys(
        self, n_cards, n_candidates
    ):
        """
        For any set of candidate cards, classify_among() results SHALL each
        contain a "card" key (with the candidate dict) and a "similarity" key
        (with a float score).

        **Validates: Requirements 7.1**
        """
        n_candidates = min(n_candidates, n_cards)

        classifier, store = _create_classifier_for_classify_among(n_cards, dim=512)

        candidates = [
            {"id": store.card_ids[i], "name": f"Card {i}"}
            for i in range(n_candidates)
        ]

        dummy_image = np.random.randint(0, 256, size=(64, 64, 3), dtype=np.uint8)

        results = classifier.classify_among(dummy_image, candidates)

        for i, result in enumerate(results):
            assert "card" in result, (
                f"Result {i} missing 'card' key. Keys: {list(result.keys())}"
            )
            assert "similarity" in result, (
                f"Result {i} missing 'similarity' key. Keys: {list(result.keys())}"
            )
            assert isinstance(result["similarity"], float), (
                f"Result {i} 'similarity' should be float, got {type(result['similarity'])}"
            )
            assert isinstance(result["card"], dict), (
                f"Result {i} 'card' should be dict, got {type(result['card'])}"
            )

    @settings(max_examples=100, deadline=None)
    @given(
        n_cards=st.integers(min_value=3, max_value=50),
        n_candidates=st.integers(min_value=2, max_value=20),
    )
    def test_classify_among_similarity_scores_are_valid_cosine_values(
        self, n_cards, n_candidates
    ):
        """
        For any candidates with stored embeddings, the similarity scores
        returned by classify_among() SHALL be valid cosine similarity values
        (in the range [-1.0, 1.0] for unit-normalized vectors).

        **Validates: Requirements 7.1**
        """
        n_candidates = min(n_candidates, n_cards)

        classifier, store = _create_classifier_for_classify_among(n_cards, dim=512)

        candidates = [
            {"id": store.card_ids[i], "name": f"Card {i}"}
            for i in range(n_candidates)
        ]

        dummy_image = np.random.randint(0, 256, size=(64, 64, 3), dtype=np.uint8)

        results = classifier.classify_among(dummy_image, candidates)

        for i, result in enumerate(results):
            sim = result["similarity"]
            assert -1.0 - 1e-6 <= sim <= 1.0 + 1e-6, (
                f"Result {i} similarity={sim} outside valid cosine range [-1, 1]"
            )
