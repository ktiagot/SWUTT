"""Property-based tests for EmbeddingStore validation.

Uses Hypothesis to verify correctness properties from the design document.
# Feature: clip-embeddings-migration, Property 7: EmbeddingStore Validation
"""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
from hypothesis import assume, given, settings
from hypothesis import strategies as st

# --- Mock heavy dependencies before importing classify_swu ---

def _ensure_mocks():
    """Mock torch, open_clip, and PIL if not available."""
    for mod_name in [
        "torch", "torch.nn",
        "torchvision", "torchvision.transforms", "torchvision.models",
        "open_clip",
        "PIL", "PIL.Image",
    ]:
        if mod_name not in sys.modules:
            sys.modules[mod_name] = MagicMock()


_ensure_mocks()

# Now we can safely import EmbeddingStore
if "classify_swu" in sys.modules:
    del sys.modules["classify_swu"]
from classify_swu import EmbeddingStore


def _write_store_files(matrix: np.ndarray, card_index: list) -> tuple:
    """Write embedding matrix and card index to temporary files.

    Returns (embeddings_path, card_index_path).
    """
    tmp_dir = tempfile.mkdtemp()
    embeddings_path = str(Path(tmp_dir) / "embeddings.npy")
    card_index_path = str(Path(tmp_dir) / "card_index.json")
    np.save(embeddings_path, matrix)
    with open(card_index_path, "w") as f:
        json.dump(card_index, f)
    return embeddings_path, card_index_path


class TestPropertyEmbeddingStoreValidation:
    """Property 7: EmbeddingStore Validation.

    *For any* (matrix, card_index) pair where the matrix is 2D with column count
    in {512, 768, 1280} and row count equals len(card_index), the EmbeddingStore
    SHALL load successfully and report `is_available == True`.

    *For any* pair violating these constraints (wrong column count, mismatched rows,
    non-2D matrix), the store SHALL set `is_available == False` and `num_cards == 0`.

    **Validates: Requirements 3.1, 3.2, 3.3**
    """

    @settings(max_examples=100, deadline=None)
    @given(
        num_rows=st.integers(min_value=1, max_value=200),
        dim=st.sampled_from([512, 768, 1280]),
    )
    def test_valid_matrix_loads_successfully(self, num_rows, dim):
        """Feature: clip-embeddings-migration, Property 7: EmbeddingStore Validation - valid pairs load successfully."""
        # Create a valid embedding matrix: 2D, supported dim, row count matches card_index
        matrix = np.random.randn(num_rows, dim).astype(np.float32)
        card_index = [f"CARD_{i:04d}" for i in range(num_rows)]

        embeddings_path, card_index_path = _write_store_files(matrix, card_index)

        # Load the store
        store = EmbeddingStore(embeddings_path, card_index_path)

        # Assert: store loaded successfully
        assert store.is_available is True, (
            f"Expected is_available=True for valid matrix ({num_rows}, {dim}) "
            f"with {num_rows} card_index entries"
        )
        assert store.num_cards == num_rows, (
            f"Expected num_cards={num_rows} but got {store.num_cards}"
        )
        assert store.embedding_dim == dim, (
            f"Expected embedding_dim={dim} but got {store.embedding_dim}"
        )

    @settings(max_examples=100, deadline=None)
    @given(
        num_rows=st.integers(min_value=1, max_value=200),
        dim=st.sampled_from([100, 2000, 64, 256, 1024, 2048]),
    )
    def test_unsupported_dim_sets_unavailable(self, num_rows, dim):
        """Feature: clip-embeddings-migration, Property 7: EmbeddingStore Validation - wrong column count."""
        # Ensure dim is NOT a supported dimension
        assume(dim not in {512, 768, 1280})

        # Create matrix with unsupported column count
        matrix = np.random.randn(num_rows, dim).astype(np.float32)
        card_index = [f"CARD_{i:04d}" for i in range(num_rows)]

        embeddings_path, card_index_path = _write_store_files(matrix, card_index)

        # Load the store
        store = EmbeddingStore(embeddings_path, card_index_path)

        # Assert: store is unavailable
        assert store.is_available is False, (
            f"Expected is_available=False for unsupported dim={dim}"
        )
        assert store.num_cards == 0, (
            f"Expected num_cards=0 for unsupported dim={dim} but got {store.num_cards}"
        )

    @settings(max_examples=100, deadline=None)
    @given(
        num_rows=st.integers(min_value=2, max_value=200),
        dim=st.sampled_from([512, 768, 1280]),
        index_offset=st.integers(min_value=1, max_value=50),
    )
    def test_mismatched_rows_sets_unavailable(self, num_rows, dim, index_offset):
        """Feature: clip-embeddings-migration, Property 7: EmbeddingStore Validation - mismatched rows."""
        # Create matrix with a row count that does NOT match card_index length
        matrix = np.random.randn(num_rows, dim).astype(np.float32)
        # card_index has a different length (offset ensures mismatch)
        mismatched_count = num_rows + index_offset
        card_index = [f"CARD_{i:04d}" for i in range(mismatched_count)]

        embeddings_path, card_index_path = _write_store_files(matrix, card_index)

        # Load the store
        store = EmbeddingStore(embeddings_path, card_index_path)

        # Assert: store is unavailable due to row mismatch
        assert store.is_available is False, (
            f"Expected is_available=False for mismatched rows: "
            f"matrix has {num_rows} rows but card_index has {mismatched_count} entries"
        )
        assert store.num_cards == 0, (
            f"Expected num_cards=0 for mismatched rows but got {store.num_cards}"
        )

    @settings(max_examples=100, deadline=None)
    @given(
        ndim=st.sampled_from([1, 3, 4]),
        size=st.integers(min_value=2, max_value=50),
    )
    def test_non_2d_matrix_sets_unavailable(self, ndim, size):
        """Feature: clip-embeddings-migration, Property 7: EmbeddingStore Validation - non-2D matrix."""
        # Create a non-2D matrix
        if ndim == 1:
            matrix = np.random.randn(size * 512).astype(np.float32)
        elif ndim == 3:
            matrix = np.random.randn(size, 512, 2).astype(np.float32)
        else:  # ndim == 4
            matrix = np.random.randn(size, 512, 2, 2).astype(np.float32)

        card_index = [f"CARD_{i:04d}" for i in range(size)]

        embeddings_path, card_index_path = _write_store_files(matrix, card_index)

        # Load the store
        store = EmbeddingStore(embeddings_path, card_index_path)

        # Assert: store is unavailable due to non-2D matrix
        assert store.is_available is False, (
            f"Expected is_available=False for {ndim}D matrix"
        )
        assert store.num_cards == 0, (
            f"Expected num_cards=0 for {ndim}D matrix but got {store.num_cards}"
        )
