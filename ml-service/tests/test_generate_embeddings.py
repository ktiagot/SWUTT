"""Unit tests for scripts/generate_embeddings.py."""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import torch as real_torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.generate_embeddings import _collect_image_paths, generate_embeddings


class TestCollectImagePaths:
    """Tests for _collect_image_paths helper."""

    def test_collects_jpg_jpeg_png(self, tmp_path):
        (tmp_path / "card1.jpg").write_text("fake")
        (tmp_path / "card2.jpeg").write_text("fake")
        (tmp_path / "card3.png").write_text("fake")
        (tmp_path / "card4.txt").write_text("fake")
        (tmp_path / "card5.bmp").write_text("fake")
        (tmp_path / "card6.gif").write_text("fake")

        paths = _collect_image_paths(tmp_path)
        extensions = {p.suffix.lower() for p in paths}

        assert len(paths) == 3
        assert extensions == {".jpg", ".jpeg", ".png"}

    def test_case_insensitive_extensions(self, tmp_path):
        (tmp_path / "card1.JPG").write_text("fake")
        (tmp_path / "card2.PNG").write_text("fake")
        (tmp_path / "card3.JPEG").write_text("fake")

        paths = _collect_image_paths(tmp_path)
        assert len(paths) == 3

    def test_returns_sorted(self, tmp_path):
        (tmp_path / "z_card.jpg").write_text("fake")
        (tmp_path / "a_card.jpg").write_text("fake")
        (tmp_path / "m_card.png").write_text("fake")

        paths = _collect_image_paths(tmp_path)
        assert paths == sorted(paths)

    def test_empty_directory(self, tmp_path):
        paths = _collect_image_paths(tmp_path)
        assert paths == []

    def test_ignores_subdirectories(self, tmp_path):
        subdir = tmp_path / "subdir.jpg"
        subdir.mkdir()
        (tmp_path / "real.jpg").write_text("fake")

        paths = _collect_image_paths(tmp_path)
        assert len(paths) == 1
        assert paths[0].name == "real.jpg"


class TestGenerateEmbeddingsExitCodes:
    """Tests for error conditions that should cause non-zero exit."""

    def test_exits_if_directory_missing(self, tmp_path):
        missing_dir = tmp_path / "nonexistent"
        with pytest.raises(SystemExit) as exc_info:
            generate_embeddings(
                images_dir=missing_dir,
                output_dir=tmp_path / "output",
            )
        assert exc_info.value.code == 1

    def test_exits_if_no_valid_images(self, tmp_path):
        images_dir = tmp_path / "images"
        images_dir.mkdir()
        (images_dir / "readme.txt").write_text("not an image")
        (images_dir / "data.csv").write_text("not an image")

        with pytest.raises(SystemExit) as exc_info:
            generate_embeddings(
                images_dir=images_dir,
                output_dir=tmp_path / "output",
            )
        assert exc_info.value.code == 1

    def test_exits_if_path_is_file(self, tmp_path):
        file_path = tmp_path / "not_a_dir.txt"
        file_path.write_text("I'm a file")

        with pytest.raises(SystemExit) as exc_info:
            generate_embeddings(
                images_dir=file_path,
                output_dir=tmp_path / "output",
            )
        assert exc_info.value.code == 1


class TestGenerateEmbeddingsIntegration:
    """Tests for the full embedding generation pipeline with mocked CLIP model."""

    @pytest.fixture
    def setup_images(self, tmp_path):
        """Set up a directory with valid test images."""
        from PIL import Image

        images_dir = tmp_path / "images"
        images_dir.mkdir()
        output_dir = tmp_path / "output"

        for i in range(5):
            img = Image.new("RGB", (50, 50), color=(i * 50, 100, 150))
            img.save(images_dir / f"card_{i:03d}.jpg")

        return images_dir, output_dir

    @patch("scripts.generate_embeddings.open_clip")
    def test_generates_correct_output_files(self, mock_open_clip, setup_images):
        """Verify embeddings.npy and card_index.json are created with correct shapes."""
        images_dir, output_dir = setup_images
        embedding_dim = 512

        # Mock CLIP model
        mock_model = MagicMock()
        mock_model.eval.return_value = mock_model
        mock_preprocess = MagicMock(
            side_effect=lambda img: real_torch.randn(3, 224, 224)
        )
        mock_open_clip.create_model_and_transforms.return_value = (
            mock_model,
            None,
            mock_preprocess,
        )

        def encode_batch(batch_input):
            batch_size = batch_input.shape[0]
            return real_torch.randn(batch_size, embedding_dim)

        mock_model.encode_image.side_effect = encode_batch

        generate_embeddings(
            images_dir=images_dir,
            output_dir=output_dir,
            model_name="ViT-B-32",
            pretrained="openai",
            batch_size=2,
            device="cpu",
        )

        # Verify output files exist
        embeddings_path = output_dir / "embeddings.npy"
        card_index_path = output_dir / "card_index.json"
        assert embeddings_path.exists()
        assert card_index_path.exists()

        # Verify shapes
        embeddings = np.load(str(embeddings_path))
        with open(card_index_path) as f:
            card_index = json.load(f)

        assert embeddings.shape == (5, embedding_dim)
        assert embeddings.dtype == np.float32
        assert len(card_index) == 5

        # Verify L2 normalization
        norms = np.linalg.norm(embeddings, axis=1)
        np.testing.assert_allclose(norms, 1.0, atol=1e-5)

    @patch("scripts.generate_embeddings.open_clip")
    def test_skips_corrupt_images(self, mock_open_clip, tmp_path):
        """Verify corrupt images are skipped and valid ones are still processed."""
        from PIL import Image

        images_dir = tmp_path / "images"
        images_dir.mkdir()
        output_dir = tmp_path / "output"

        # Create one valid image and one corrupt file
        img = Image.new("RGB", (50, 50), color=(100, 100, 100))
        img.save(images_dir / "valid_card.jpg")
        (images_dir / "corrupt_card.png").write_bytes(b"not a valid image at all")

        embedding_dim = 512
        mock_model = MagicMock()
        mock_model.eval.return_value = mock_model
        mock_preprocess = MagicMock(
            side_effect=lambda img: real_torch.randn(3, 224, 224)
        )
        mock_open_clip.create_model_and_transforms.return_value = (
            mock_model,
            None,
            mock_preprocess,
        )

        def encode_batch(batch_input):
            return real_torch.randn(batch_input.shape[0], embedding_dim)

        mock_model.encode_image.side_effect = encode_batch

        generate_embeddings(
            images_dir=images_dir,
            output_dir=output_dir,
            batch_size=32,
            device="cpu",
        )

        embeddings_path = output_dir / "embeddings.npy"
        card_index_path = output_dir / "card_index.json"

        embeddings = np.load(str(embeddings_path))
        with open(card_index_path) as f:
            card_index = json.load(f)

        # Only the valid card should be processed; corrupt one is skipped
        assert embeddings.shape[0] >= 1
        assert len(card_index) == embeddings.shape[0]
        assert "valid_card" in card_index

    @patch("scripts.generate_embeddings.open_clip")
    def test_batch_size_clamping(self, mock_open_clip, tmp_path):
        """Verify batch_size out of range is clamped with a warning."""
        from PIL import Image

        images_dir = tmp_path / "images"
        images_dir.mkdir()
        img = Image.new("RGB", (50, 50), color=(100, 100, 100))
        img.save(images_dir / "card.jpg")
        output_dir = tmp_path / "output"

        mock_model = MagicMock()
        mock_model.eval.return_value = mock_model
        mock_preprocess = MagicMock(
            side_effect=lambda img: real_torch.randn(3, 224, 224)
        )
        mock_open_clip.create_model_and_transforms.return_value = (
            mock_model,
            None,
            mock_preprocess,
        )

        def encode_batch(batch_input):
            return real_torch.randn(batch_input.shape[0], 512)

        mock_model.encode_image.side_effect = encode_batch

        # batch_size=500 should be clamped to 256
        generate_embeddings(
            images_dir=images_dir,
            output_dir=output_dir,
            batch_size=500,
            device="cpu",
        )

        # Script should still produce output (clamped, not errored)
        assert (output_dir / "embeddings.npy").exists()
        assert (output_dir / "card_index.json").exists()

    @patch("scripts.generate_embeddings.open_clip")
    def test_card_index_contains_stems(self, mock_open_clip, tmp_path):
        """Verify card_index.json contains file stems (no extension)."""
        from PIL import Image

        images_dir = tmp_path / "images"
        images_dir.mkdir()
        output_dir = tmp_path / "output"

        for name in ["SOR_001", "SOR_002", "TWI_100"]:
            img = Image.new("RGB", (50, 50), color=(100, 100, 100))
            img.save(images_dir / f"{name}.jpg")

        mock_model = MagicMock()
        mock_model.eval.return_value = mock_model
        mock_preprocess = MagicMock(
            side_effect=lambda img: real_torch.randn(3, 224, 224)
        )
        mock_open_clip.create_model_and_transforms.return_value = (
            mock_model,
            None,
            mock_preprocess,
        )

        def encode_batch(batch_input):
            return real_torch.randn(batch_input.shape[0], 512)

        mock_model.encode_image.side_effect = encode_batch

        generate_embeddings(
            images_dir=images_dir,
            output_dir=output_dir,
            batch_size=32,
            device="cpu",
        )

        with open(output_dir / "card_index.json") as f:
            card_index = json.load(f)

        assert sorted(card_index) == ["SOR_001", "SOR_002", "TWI_100"]
