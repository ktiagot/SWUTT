"""Property-based tests for the embedding generation script.

Uses Hypothesis to verify correctness properties from the design document.
# Feature: clip-embeddings-migration, Property 4: File Extension Filtering
"""

import sys
import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.generate_embeddings import _collect_image_paths

# --- Strategies ---

# Valid image extensions that should be collected
VALID_EXTENSIONS = [".jpg", ".jpeg", ".png"]

# Invalid extensions that should be ignored
INVALID_EXTENSIONS = [".txt", ".bmp", ".gif", ".svg", ".webp", ".tiff", ".pdf", ".doc"]

# All extensions combined
ALL_EXTENSIONS = VALID_EXTENSIONS + INVALID_EXTENSIONS


@st.composite
def file_extension_lists(draw):
    """Generate a list of (filename, extension) pairs with a mix of valid/invalid extensions.

    Ensures at least one file is generated and filenames are unique.
    """
    extensions = draw(
        st.lists(
            st.sampled_from(ALL_EXTENSIONS),
            min_size=1,
            max_size=50,
        )
    )
    # Create unique filenames for each extension
    filenames = []
    for i, ext in enumerate(extensions):
        filenames.append((f"card_{i:04d}", ext))
    return filenames


class TestPropertyFileExtensionFiltering:
    """Property 4: File Extension Filtering.

    *For any* directory containing a mix of files with extensions .jpg, .jpeg, .png,
    and other extensions (e.g., .txt, .bmp, .gif, .svg), the Embedding_Generator
    SHALL process only files with .jpg, .jpeg, or .png extensions, and the resulting
    card_index SHALL contain exactly those file stems.

    **Validates: Requirements 2.1**
    """

    @settings(max_examples=100, deadline=None)
    @given(file_list=file_extension_lists())
    def test_only_valid_extensions_collected(self, file_list):
        """# Feature: clip-embeddings-migration, Property 4: File Extension Filtering"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # Arrange: create files with the generated extensions
            for stem, ext in file_list:
                (tmp_path / f"{stem}{ext}").write_text("fake image content")

            # Act: collect image paths using the function under test
            collected_paths = _collect_image_paths(tmp_path)

            # Assert: only valid extensions are collected
            collected_extensions = {p.suffix.lower() for p in collected_paths}
            for ext in collected_extensions:
                assert ext in {".jpg", ".jpeg", ".png"}, (
                    f"Unexpected extension '{ext}' was collected. "
                    f"Only .jpg, .jpeg, .png should be collected."
                )

    @settings(max_examples=100, deadline=None)
    @given(file_list=file_extension_lists())
    def test_all_valid_files_are_collected(self, file_list):
        """# Feature: clip-embeddings-migration, Property 4: File Extension Filtering"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # Arrange: create files
            for stem, ext in file_list:
                (tmp_path / f"{stem}{ext}").write_text("fake image content")

            # Compute expected valid stems
            expected_valid_stems = {
                stem for stem, ext in file_list if ext.lower() in {".jpg", ".jpeg", ".png"}
            }

            # Act
            collected_paths = _collect_image_paths(tmp_path)
            collected_stems = {p.stem for p in collected_paths}

            # Assert: all valid files are collected (completeness)
            assert collected_stems == expected_valid_stems, (
                f"Mismatch between collected stems and expected valid stems.\n"
                f"Expected: {sorted(expected_valid_stems)}\n"
                f"Got: {sorted(collected_stems)}"
            )

    @settings(max_examples=100, deadline=None)
    @given(file_list=file_extension_lists())
    def test_count_matches_valid_file_count(self, file_list):
        """# Feature: clip-embeddings-migration, Property 4: File Extension Filtering"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # Arrange: create files
            for stem, ext in file_list:
                (tmp_path / f"{stem}{ext}").write_text("fake image content")

            # Count expected valid files
            expected_count = sum(
                1 for _, ext in file_list if ext.lower() in {".jpg", ".jpeg", ".png"}
            )

            # Act
            collected_paths = _collect_image_paths(tmp_path)

            # Assert: count matches
            assert len(collected_paths) == expected_count, (
                f"Expected {expected_count} valid files but collected {len(collected_paths)}"
            )

    @settings(max_examples=100, deadline=None)
    @given(file_list=file_extension_lists())
    def test_invalid_extensions_never_collected(self, file_list):
        """# Feature: clip-embeddings-migration, Property 4: File Extension Filtering"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # Arrange: create files
            for stem, ext in file_list:
                (tmp_path / f"{stem}{ext}").write_text("fake image content")

            # Compute expected invalid stems (stems that appear ONLY with invalid extensions)
            valid_stems = {
                stem for stem, ext in file_list if ext.lower() in {".jpg", ".jpeg", ".png"}
            }
            invalid_only_stems = {
                stem for stem, ext in file_list
                if ext.lower() not in {".jpg", ".jpeg", ".png"}
            } - valid_stems

            # Act
            collected_paths = _collect_image_paths(tmp_path)
            collected_stems = {p.stem for p in collected_paths}

            # Assert: no invalid-only stems appear in collected results
            intersection = collected_stems & invalid_only_stems
            assert not intersection, (
                f"Invalid-only stems were incorrectly collected: {intersection}"
            )



# --- Property 5: Batch Processing Resilience ---
# Additional imports needed for Property 5

import json
from unittest.mock import MagicMock, patch

import numpy as np
import torch as real_torch
from PIL import Image as PILImage


@st.composite
def batch_with_corrupt_files(draw):
    """Generate a mix of valid image count and corrupt file count.

    Returns (num_valid, num_corrupt) where:
    - num_valid: 1-20 valid images to create
    - num_corrupt: 1-10 corrupt files to create
    """
    num_valid = draw(st.integers(min_value=1, max_value=20))
    num_corrupt = draw(st.integers(min_value=1, max_value=10))
    return num_valid, num_corrupt


def _create_valid_image(path: Path, width: int = 50, height: int = 50) -> None:
    """Create a valid JPEG image file at the given path."""
    img = PILImage.new("RGB", (width, height), color=(
        int(np.random.randint(0, 255)),
        int(np.random.randint(0, 255)),
        int(np.random.randint(0, 255)),
    ))
    img.save(path, format="JPEG")


def _create_corrupt_file(path: Path) -> None:
    """Create a corrupt file with random bytes that cannot be opened as an image."""
    corrupt_data = bytes(np.random.randint(0, 255, size=100, dtype=np.uint8))
    path.write_bytes(corrupt_data)


class TestPropertyBatchProcessingResilience:
    """Property 5: Batch Processing Resilience.

    *For any* batch of image files where some files are corrupt (unreadable),
    the Embedding_Generator SHALL produce output containing embeddings only for
    the valid files, and the count of rows in the output matrix SHALL equal the
    count of successfully processed files.

    **Validates: Requirements 2.4**
    """

    @settings(max_examples=100, deadline=None)
    @given(data=batch_with_corrupt_files())
    def test_corrupt_files_skipped_output_contains_only_valid(self, data):
        """# Feature: clip-embeddings-migration, Property 5: Batch Processing Resilience"""
        from scripts.generate_embeddings import generate_embeddings

        num_valid, num_corrupt = data

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # Set up directory with valid images and corrupt files
            images_dir = tmp_path / "images"
            images_dir.mkdir(exist_ok=True)
            output_dir = tmp_path / "output"

            # Create valid images with predictable names
            valid_names = []
            for i in range(num_valid):
                name = f"valid_card_{i:03d}.jpg"
                _create_valid_image(images_dir / name)
                valid_names.append(f"valid_card_{i:03d}")

            # Create corrupt files with .jpg or .png extensions (so they get picked up)
            corrupt_names = []
            for i in range(num_corrupt):
                ext = ".jpg" if i % 2 == 0 else ".png"
                name = f"corrupt_{i:03d}{ext}"
                _create_corrupt_file(images_dir / name)
                corrupt_names.append(f"corrupt_{i:03d}")

            embedding_dim = 512

            # Mock open_clip to avoid downloading model weights
            with patch("scripts.generate_embeddings.open_clip") as mock_oc:
                mock_model = MagicMock()
                mock_model.eval.return_value = mock_model
                mock_preprocess = MagicMock(
                    side_effect=lambda img: real_torch.randn(3, 224, 224)
                )
                mock_oc.create_model_and_transforms.return_value = (
                    mock_model,
                    None,
                    mock_preprocess,
                )

                def encode_batch(batch_input):
                    batch_size = batch_input.shape[0]
                    return real_torch.randn(batch_size, embedding_dim)

                mock_model.encode_image.side_effect = encode_batch

                # Run the generator
                generate_embeddings(
                    images_dir=images_dir,
                    output_dir=output_dir,
                    model_name="ViT-B-32",
                    pretrained="openai",
                    batch_size=32,
                    device="cpu",
                )

            # Load outputs
            embeddings_path = output_dir / "embeddings.npy"
            card_index_path = output_dir / "card_index.json"

            assert embeddings_path.exists(), "embeddings.npy should be created"
            assert card_index_path.exists(), "card_index.json should be created"

            embeddings = np.load(str(embeddings_path))
            with open(card_index_path) as f:
                card_index = json.load(f)

            # Property: output matrix row count equals count of valid files
            assert embeddings.shape[0] == num_valid, (
                f"Expected {num_valid} rows (valid images) but got {embeddings.shape[0]}. "
                f"Corrupt files should have been skipped."
            )

            # Property: card_index length matches matrix rows
            assert len(card_index) == embeddings.shape[0], (
                f"card_index length ({len(card_index)}) must match "
                f"embedding matrix rows ({embeddings.shape[0]})"
            )

            # Property: corrupt files were NOT included in card_index
            for corrupt_name in corrupt_names:
                assert corrupt_name not in card_index, (
                    f"Corrupt file '{corrupt_name}' should not appear in card_index"
                )

            # Property: all valid file stems ARE in card_index
            for valid_name in valid_names:
                assert valid_name in card_index, (
                    f"Valid file '{valid_name}' should appear in card_index"
                )
