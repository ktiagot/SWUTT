"""
Unit Tests for EmbeddingStore class.

Tests cover:
- Successful loading of embeddings and card index
- Handling missing embedding file
- Handling missing card index file
- Handling corrupt/invalid files
- Handling mismatched dimensions
- num_cards property
- is_available property
"""

import json
import logging

import numpy as np
import pytest

from classify_swu import EmbeddingStore


@pytest.fixture
def valid_embedding_store(tmp_path):
    """Create valid embeddings.npy and card_index.json files."""
    embeddings = np.random.randn(10, 1280).astype(np.float32)
    # Normalize rows to unit length
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / norms

    card_ids = [f"SOR_{i:03d}" for i in range(10)]

    embeddings_path = str(tmp_path / "embeddings.npy")
    card_index_path = str(tmp_path / "card_index.json")

    np.save(embeddings_path, embeddings)
    with open(card_index_path, "w") as f:
        json.dump(card_ids, f)

    return embeddings_path, card_index_path, embeddings, card_ids


class TestEmbeddingStoreLoading:
    """Tests for EmbeddingStore initialization and loading."""

    def test_successful_load(self, valid_embedding_store):
        """Test that valid files load correctly."""
        embeddings_path, card_index_path, expected_embeddings, expected_ids = (
            valid_embedding_store
        )

        store = EmbeddingStore(embeddings_path, card_index_path)

        assert store.is_available
        assert store.num_cards == 10
        np.testing.assert_array_almost_equal(store.embeddings, expected_embeddings)
        assert store.card_ids == expected_ids

    def test_missing_embeddings_file(self, tmp_path, caplog):
        """Test graceful handling when embeddings.npy is missing."""
        card_index_path = str(tmp_path / "card_index.json")
        with open(card_index_path, "w") as f:
            json.dump(["card1", "card2"], f)

        with caplog.at_level(logging.ERROR):
            store = EmbeddingStore(
                str(tmp_path / "nonexistent.npy"), card_index_path
            )

        assert not store.is_available
        assert store.num_cards == 0
        assert store.embeddings is None
        assert store.card_ids == []
        assert "not found" in caplog.text.lower()

    def test_missing_card_index_file(self, tmp_path, caplog):
        """Test graceful handling when card_index.json is missing."""
        embeddings_path = str(tmp_path / "embeddings.npy")
        np.save(embeddings_path, np.random.randn(5, 1280).astype(np.float32))

        with caplog.at_level(logging.ERROR):
            store = EmbeddingStore(
                embeddings_path, str(tmp_path / "nonexistent.json")
            )

        assert not store.is_available
        assert store.num_cards == 0
        assert store.embeddings is None
        assert store.card_ids == []
        assert "not found" in caplog.text.lower()

    def test_both_files_missing(self, tmp_path, caplog):
        """Test when both files are missing."""
        with caplog.at_level(logging.ERROR):
            store = EmbeddingStore(
                str(tmp_path / "nonexistent.npy"),
                str(tmp_path / "nonexistent.json"),
            )

        assert not store.is_available
        assert store.num_cards == 0

    def test_corrupt_embeddings_file(self, tmp_path, caplog):
        """Test handling of corrupt/invalid .npy file."""
        embeddings_path = str(tmp_path / "embeddings.npy")
        with open(embeddings_path, "w") as f:
            f.write("not a valid npy file")

        card_index_path = str(tmp_path / "card_index.json")
        with open(card_index_path, "w") as f:
            json.dump(["card1"], f)

        with caplog.at_level(logging.ERROR):
            store = EmbeddingStore(embeddings_path, card_index_path)

        assert not store.is_available

    def test_corrupt_card_index_file(self, tmp_path, caplog):
        """Test handling of corrupt/invalid JSON file."""
        embeddings_path = str(tmp_path / "embeddings.npy")
        np.save(embeddings_path, np.random.randn(5, 1280).astype(np.float32))

        card_index_path = str(tmp_path / "card_index.json")
        with open(card_index_path, "w") as f:
            f.write("not valid json {{{{")

        with caplog.at_level(logging.ERROR):
            store = EmbeddingStore(embeddings_path, card_index_path)

        assert not store.is_available

    def test_mismatched_dimensions(self, tmp_path, caplog):
        """Test handling when matrix rows don't match card_ids length."""
        embeddings_path = str(tmp_path / "embeddings.npy")
        np.save(embeddings_path, np.random.randn(10, 1280).astype(np.float32))

        card_index_path = str(tmp_path / "card_index.json")
        with open(card_index_path, "w") as f:
            json.dump(["card1", "card2", "card3"], f)  # Only 3, but matrix has 10

        with caplog.at_level(logging.ERROR):
            store = EmbeddingStore(embeddings_path, card_index_path)

        assert not store.is_available
        assert store.num_cards == 0
        assert "does not match" in caplog.text.lower()


class TestEmbeddingStoreProperties:
    """Tests for EmbeddingStore properties."""

    def test_num_cards_with_valid_store(self, valid_embedding_store):
        """Test num_cards returns correct count."""
        embeddings_path, card_index_path, _, _ = valid_embedding_store
        store = EmbeddingStore(embeddings_path, card_index_path)
        assert store.num_cards == 10

    def test_num_cards_with_unavailable_store(self, tmp_path):
        """Test num_cards returns 0 when store is unavailable."""
        store = EmbeddingStore(
            str(tmp_path / "nope.npy"), str(tmp_path / "nope.json")
        )
        assert store.num_cards == 0

    def test_is_available_true(self, valid_embedding_store):
        """Test is_available is True with valid data."""
        embeddings_path, card_index_path, _, _ = valid_embedding_store
        store = EmbeddingStore(embeddings_path, card_index_path)
        assert store.is_available is True

    def test_is_available_false_when_missing(self, tmp_path):
        """Test is_available is False when files are missing."""
        store = EmbeddingStore(
            str(tmp_path / "nope.npy"), str(tmp_path / "nope.json")
        )
        assert store.is_available is False

    def test_empty_store(self, tmp_path):
        """Test with empty embeddings (0 rows) and empty card_ids."""
        embeddings_path = str(tmp_path / "embeddings.npy")
        np.save(embeddings_path, np.empty((0, 1280), dtype=np.float32))

        card_index_path = str(tmp_path / "card_index.json")
        with open(card_index_path, "w") as f:
            json.dump([], f)

        store = EmbeddingStore(embeddings_path, card_index_path)

        # Empty store should report as unavailable (no cards to match against)
        assert not store.is_available
        assert store.num_cards == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
