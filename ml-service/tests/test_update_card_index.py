"""Tests for the incremental card index updater (scripts/update_card_index.py)."""

import json

import numpy as np
import pytest
import torch
from PIL import Image

from scripts import update_card_index as u


def _unit(rows, dim=4, seed=0):
    rng = np.random.default_rng(seed)
    m = rng.normal(size=(rows, dim)).astype(np.float32)
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def _write_image(path, color):
    Image.new("RGB", (16, 16), color).save(path)


class FakeClip:
    """encode_image returns the mean color per image, padded to `dim`."""

    def __init__(self, dim=4):
        self.dim = dim

    def encode_image(self, batch):
        means = batch.mean(dim=(2, 3))  # (B, 3)
        out = torch.zeros(batch.shape[0], self.dim)
        out[:, :3] = means
        out[:, 3] = 1.0
        return out


def fake_preprocess(image):
    arr = np.asarray(image.resize((4, 4)), dtype=np.float32) / 255.0
    return torch.from_numpy(arr).permute(2, 0, 1)


class TestFindNewImages:
    def test_returns_only_images_missing_from_index(self, tmp_path):
        paths = []
        for name in ("a", "b", "c"):
            p = tmp_path / f"{name}.jpg"
            _write_image(p, "red")
            paths.append(p)
        new = u.find_new_images(paths, ["a", "c"])
        assert [p.stem for p in new] == ["b"]

    def test_nothing_new(self, tmp_path):
        p = tmp_path / "a.jpg"
        _write_image(p, "red")
        assert u.find_new_images([p], ["a"]) == []


class TestListImagePaths:
    def test_filters_extensions_and_sorts(self, tmp_path):
        _write_image(tmp_path / "b.jpg", "red")
        _write_image(tmp_path / "a.png", "red")
        (tmp_path / "notes.txt").write_text("x")
        assert [p.name for p in u.list_image_paths(tmp_path)] == ["a.png", "b.jpg"]

    def test_missing_directory(self, tmp_path):
        assert u.list_image_paths(tmp_path / "nope") == []


class TestLoadExistingIndex:
    def test_loads_valid_index(self, tmp_path):
        emb = _unit(3)
        np.save(tmp_path / "e.npy", emb)
        (tmp_path / "i.json").write_text(json.dumps(["a", "b", "c"]))
        loaded, ids = u.load_existing_index(str(tmp_path / "e.npy"), str(tmp_path / "i.json"), 4)
        assert ids == ["a", "b", "c"]
        assert loaded.shape == (3, 4)

    def test_missing_files(self, tmp_path):
        assert u.load_existing_index(str(tmp_path / "x.npy"), str(tmp_path / "x.json"), 4) == (None, [])

    @pytest.mark.parametrize("ids,dim", [(["a", "b"], 4), (["a", "b", "c"], 8)])
    def test_incompatible_index_is_discarded(self, tmp_path, ids, dim):
        np.save(tmp_path / "e.npy", _unit(3))
        (tmp_path / "i.json").write_text(json.dumps(ids))
        assert u.load_existing_index(str(tmp_path / "e.npy"), str(tmp_path / "i.json"), dim) == (None, [])


class TestEmbedImages:
    def test_embeds_and_normalizes(self, tmp_path):
        paths = []
        for name, color in (("red", "red"), ("green", "green")):
            p = tmp_path / f"{name}.jpg"
            _write_image(p, color)
            paths.append(p)
        matrix, ids = u.embed_images(paths, FakeClip(), fake_preprocess, batch_size=1)
        assert ids == ["red", "green"]
        assert matrix.shape == (2, 4)
        assert np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=1e-5)

    def test_skips_unreadable_images(self, tmp_path):
        good = tmp_path / "good.jpg"
        _write_image(good, "blue")
        bad = tmp_path / "bad.jpg"
        bad.write_bytes(b"not an image")
        matrix, ids = u.embed_images([bad, good], FakeClip(), fake_preprocess)
        assert ids == ["good"]
        assert matrix.shape[0] == 1

    def test_nothing_embeddable(self, tmp_path):
        bad = tmp_path / "bad.jpg"
        bad.write_bytes(b"x")
        matrix, ids = u.embed_images([bad], FakeClip(), fake_preprocess)
        assert ids == []
        assert matrix.shape[0] == 0


class TestMergeIndex:
    def test_appends_new_rows_after_old_ones(self):
        old, new = _unit(2, seed=1), _unit(2, seed=2)
        merged, ids = u.merge_index(old, ["a", "b"], new, ["c", "d"])
        assert ids == ["a", "b", "c", "d"]
        assert np.array_equal(merged[:2], old)
        assert np.array_equal(merged[2:], new)

    def test_starts_from_empty_index(self):
        new = _unit(2)
        merged, ids = u.merge_index(None, [], new, ["a", "b"])
        assert ids == ["a", "b"]
        assert merged.shape == (2, 4)

    def test_rejects_dimension_mismatch(self):
        with pytest.raises(ValueError, match="dimension"):
            u.merge_index(_unit(1, dim=4), ["a"], _unit(1, dim=8), ["b"])

    def test_rejects_duplicate_ids(self):
        with pytest.raises(ValueError, match="duplicate"):
            u.merge_index(_unit(1), ["a"], _unit(1, seed=3), ["a"])

    def test_rejects_length_mismatch(self):
        with pytest.raises(ValueError):
            u.merge_index(None, [], _unit(2), ["only-one"])


class TestBackupAndSave:
    def test_keeps_previous_files_as_bak(self, tmp_path):
        emb_path, idx_path = str(tmp_path / "e.npy"), str(tmp_path / "i.json")
        old = _unit(1)
        u.backup_and_save(old, ["a"], emb_path, idx_path)
        assert not (tmp_path / "e.npy.bak").exists()  # nothing to back up the first time

        new = _unit(2, seed=5)
        u.backup_and_save(new, ["a", "b"], emb_path, idx_path)

        assert np.array_equal(np.load(emb_path), new)
        assert json.loads((tmp_path / "i.json").read_text()) == ["a", "b"]
        assert np.array_equal(np.load(str(tmp_path / "e.npy.bak")), old)
        assert json.loads((tmp_path / "i.json.bak").read_text()) == ["a"]


class TestMainSkipDownload:
    def test_adds_only_new_images_to_existing_index(self, tmp_path, monkeypatch):
        images = tmp_path / "images"
        images.mkdir()
        _write_image(images / "old.jpg", "red")
        _write_image(images / "new.jpg", "green")

        emb_path, idx_path = str(tmp_path / "e.npy"), str(tmp_path / "i.json")
        old_vec = _unit(1, seed=9)
        np.save(emb_path, old_vec)
        (tmp_path / "i.json").write_text(json.dumps(["old"]))

        low_path = str(tmp_path / "low.npy")
        monkeypatch.setattr(u, "IMAGES_DIR", images)
        monkeypatch.setattr(u, "EMBEDDINGS_PATH", emb_path)
        monkeypatch.setattr(u, "CARD_INDEX_PATH", idx_path)
        monkeypatch.setattr(u, "LOWRES_EMBEDDINGS_PATH", low_path)
        art_path = str(tmp_path / "art.npy")
        monkeypatch.setattr(u, "ART_EMBEDDINGS_PATH", art_path)
        monkeypatch.setattr(u, "ART_WEIGHT", 0.5)
        monkeypatch.setattr(u, "EMBEDDING_DIM", 4)
        monkeypatch.setattr(u, "_load_clip", lambda device: (FakeClip(), fake_preprocess))

        assert u.main(["--skip-download"]) == 0
        # low-res and artwork companion indexes are row-aligned with the main index
        assert np.load(low_path).shape == (2, 4)
        assert np.load(art_path).shape == (2, 4)

        merged = np.load(emb_path)
        assert json.loads((tmp_path / "i.json").read_text()) == ["old", "new"]
        assert merged.shape == (2, 4)
        assert np.array_equal(merged[0], old_vec[0])  # existing embedding untouched

        # Second run is a no-op
        assert u.main(["--skip-download"]) == 0
        assert np.load(emb_path).shape == (2, 4)

    def test_dry_run_does_not_write(self, tmp_path, monkeypatch):
        images = tmp_path / "images"
        images.mkdir()
        _write_image(images / "a.jpg", "red")
        monkeypatch.setattr(u, "IMAGES_DIR", images)
        monkeypatch.setattr(u, "LOWRES_EMBEDDINGS_PATH", str(tmp_path / "low.npy"))
        monkeypatch.setattr(u, "EMBEDDINGS_PATH", str(tmp_path / "e.npy"))
        monkeypatch.setattr(u, "CARD_INDEX_PATH", str(tmp_path / "i.json"))
        monkeypatch.setattr(u, "EMBEDDING_DIM", 4)

        assert u.main(["--skip-download", "--dry-run"]) == 0
        assert not (tmp_path / "e.npy").exists()


class TestLowresIndex:
    def test_appends_rows_when_aligned(self, tmp_path, monkeypatch):
        images = tmp_path
        _write_image(images / "a.jpg", "red")
        _write_image(images / "b.jpg", "blue")
        low_path = tmp_path / "low.npy"
        np.save(low_path, _unit(1))
        monkeypatch.setattr(u, "LOWRES_EMBEDDINGS_PATH", str(low_path))

        u.update_lowres_index(FakeClip(), fake_preprocess, ["a", "b"], ["b"], "cpu", 8, images)

        out = np.load(low_path)
        assert out.shape == (2, 4)
        assert np.array_equal(out[0], _unit(1)[0])  # existing row kept
        assert (tmp_path / "low.npy.bak").exists()

    def test_rebuilds_when_out_of_sync(self, tmp_path, monkeypatch):
        _write_image(tmp_path / "a.jpg", "red")
        _write_image(tmp_path / "b.jpg", "blue")
        low_path = tmp_path / "low.npy"
        np.save(low_path, _unit(5))  # wrong row count
        monkeypatch.setattr(u, "LOWRES_EMBEDDINGS_PATH", str(low_path))

        u.update_lowres_index(FakeClip(), fake_preprocess, ["a", "b"], ["b"], "cpu", 8, tmp_path)

        assert np.load(low_path).shape == (2, 4)

    def test_webcam_view_keeps_size(self):
        img = Image.new("RGB", (716, 1000), "green")
        out = u.webcam_view(img)
        assert out.size == img.size
