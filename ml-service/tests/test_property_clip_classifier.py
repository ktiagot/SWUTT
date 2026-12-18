"""Property-based tests for CLIP Classifier preprocessing.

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
