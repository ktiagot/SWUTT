"""
Update the card embedding index when new cards (e.g. a new set) are released.

Steps:
    1. Fetch the card list from swuapi.com and download images we do not have.
    2. Embed ONLY the images that are not yet in the index (CLIP, same model as
       the classifier uses at runtime).
    3. Append them to data/embeddings.npy + data/card_index.json, keeping a
       .bak copy of the previous files.

Usage:
    python scripts/update_card_index.py                 # download + update
    python scripts/update_card_index.py --dry-run       # only report what is new
    python scripts/update_card_index.py --skip-download # index images already on disk
    python scripts/update_card_index.py --rebuild       # re-embed everything

The ml-service loads the index at startup, so restart it afterwards.
"""

import argparse
import json
import logging
import shutil
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swu_config import (  # noqa: E402
    ART_EMBEDDINGS_PATH,
    ART_WEIGHT,
    CARD_INDEX_PATH,
    CATALOG_PATH,
    CLIP_MODEL_NAME,
    CLIP_PRETRAINED,
    DEVICE,
    EMBEDDING_DIM,
    EMBEDDINGS_PATH,
    IMAGES_DIR,
    LOWRES_EMBEDDINGS_PATH,
    SWUAPI_BASE_URL,
)

logger = logging.getLogger("update_card_index")

VALID_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def load_existing_index(embeddings_path: str, card_index_path: str, expected_dim: int):
    """Load the current index, or return (None, []) if missing/incompatible."""
    try:
        embeddings = np.load(embeddings_path)
        with open(card_index_path, encoding="utf-8") as f:
            card_ids = json.load(f)
    except (FileNotFoundError, ValueError, OSError):
        return None, []

    if embeddings.ndim != 2 or embeddings.shape[1] != expected_dim or embeddings.shape[0] != len(card_ids):
        logger.warning(
            "Existing index is incompatible (shape %s, %d ids, expected dim %d); it will be rebuilt from scratch.",
            getattr(embeddings, "shape", None),
            len(card_ids),
            expected_dim,
        )
        return None, []

    return embeddings.astype(np.float32, copy=False), list(card_ids)


def list_image_paths(images_dir: Path) -> list[Path]:
    """Sorted image files in the directory (stem == card id)."""
    if not images_dir.exists():
        return []
    return sorted(p for p in images_dir.iterdir() if p.is_file() and p.suffix.lower() in VALID_EXTENSIONS)


def find_new_images(image_paths: Sequence[Path], indexed_ids: Sequence[str]) -> list[Path]:
    """Images whose card id is not in the index yet."""
    known = set(indexed_ids)
    return [p for p in image_paths if p.stem not in known]


def embed_images(
    paths: Sequence[Path],
    model,
    preprocess: Callable,
    device: str = "cpu",
    batch_size: int = 32,
    transform: Callable | None = None,
) -> tuple[np.ndarray, list[str]]:
    """Embed images with a CLIP-like model. Unreadable images are skipped.

    `transform` (optional) maps a PIL RGB image to another PIL image before
    embedding, e.g. to simulate a webcam view for the low-res index.

    Returns:
        (matrix [N, D] float32 with L2-normalized rows, card ids in the same order)
    """
    import torch
    from PIL import Image

    vectors: list[np.ndarray] = []
    ids: list[str] = []

    for start in range(0, len(paths), batch_size):
        batch_paths = paths[start : start + batch_size]
        tensors, names = [], []
        for path in batch_paths:
            try:
                image = Image.open(path).convert("RGB")
                if transform is not None:
                    image = transform(image)
                tensors.append(preprocess(image))
                names.append(path.stem)
            except Exception as e:  # corrupt download, truncated file, ...
                logger.warning("Skipping unreadable image %s: %s", path.name, e)

        if not tensors:
            continue

        with torch.no_grad():
            features = model.encode_image(torch.stack(tensors).to(device))

        batch = features.cpu().numpy().astype(np.float32)
        batch /= np.maximum(np.linalg.norm(batch, axis=1, keepdims=True), 1e-8)
        vectors.append(batch)
        ids.extend(names)
        logger.info("Embedded %d/%d", min(start + batch_size, len(paths)), len(paths))

    if not vectors:
        return np.empty((0, 0), dtype=np.float32), []
    return np.concatenate(vectors, axis=0), ids


def merge_index(
    old_embeddings,
    old_ids: Sequence[str],
    new_embeddings: np.ndarray,
    new_ids: Sequence[str],
) -> tuple[np.ndarray, list[str]]:
    """Append new rows to the index, validating consistency."""
    if len(new_ids) != new_embeddings.shape[0]:
        raise ValueError("new embeddings and ids have different lengths")

    if old_embeddings is None or len(old_ids) == 0:
        merged, merged_ids = new_embeddings, list(new_ids)
    else:
        if old_embeddings.shape[1] != new_embeddings.shape[1]:
            raise ValueError(
                f"dimension mismatch: index has {old_embeddings.shape[1]}, "
                f"new embeddings have {new_embeddings.shape[1]}"
            )
        merged = np.concatenate([old_embeddings, new_embeddings], axis=0)
        merged_ids = list(old_ids) + list(new_ids)

    if len(set(merged_ids)) != len(merged_ids):
        raise ValueError("duplicate card ids in merged index")
    if merged.shape[0] != len(merged_ids):
        raise ValueError("row count does not match number of ids")

    return merged, merged_ids


def backup_and_save(embeddings: np.ndarray, card_ids: Sequence[str], embeddings_path: str, card_index_path: str):
    """Write the index, keeping a .bak copy of the previous files."""
    for path in (embeddings_path, card_index_path):
        if Path(path).exists():
            shutil.copy2(path, f"{path}.bak")
    Path(embeddings_path).parent.mkdir(parents=True, exist_ok=True)
    np.save(embeddings_path, embeddings)
    with open(card_index_path, "w", encoding="utf-8") as f:
        json.dump(list(card_ids), f)


def _card_id(card: dict):
    return card.get("id") or card.get("uuid") or card.get("cardId") or card.get("card_id")


BACK_SUFFIX = "_back"


def with_back_sides(cards: Sequence[dict]) -> list[dict]:
    """Add one pseudo-card per double-sided card for its back image.

    Leaders are double-sided: the landscape front and the portrait "Leader
    Unit" side that is on the table once deployed. Each back becomes an index
    entry "<id>_back" pointing to the same card (front_id) and grouped with all
    its printings (canonical_id).
    """
    out = list(cards)
    for card in cards:
        back_url = card.get("back_image_url") or card.get("backImageUrl")
        cid = _card_id(card)
        if not back_url or not cid:
            continue
        back = dict(card)
        for key in ("id", "uuid", "cardId", "card_id"):
            back.pop(key, None)
        back["uuid"] = f"{cid}{BACK_SUFFIX}"
        back["front_image_url"] = back_url
        back["front_id"] = cid
        back["side"] = "back"
        back["variant_of_uuid"] = card.get("variant_of_uuid") or cid
        out.append(back)
    return out


def build_catalog(cards: Sequence[dict]) -> dict:
    """Map card id -> metadata. Printings of the same card share canonical_id."""
    catalog = {}
    for card in cards:
        cid = _card_id(card)
        if not cid:
            continue
        catalog[cid] = {
            "id": cid,
            "name": card.get("name", ""),
            "subtitle": card.get("subtitle") or "",
            "set": card.get("set_code") or card.get("set") or "",
            "number": str(card.get("card_number") or card.get("number") or ""),
            "variant": card.get("variant_type") or card.get("variantType") or "",
            "type": card.get("type", ""),
            "canonical_id": card.get("variant_of_uuid") or cid,
            "front_image_url": card.get("front_image_url") or card.get("frontImageUrl") or "",
        }
        if card.get("front_id"):
            # Back side image: matches report the real card id.
            catalog[cid]["front_id"] = card["front_id"]
            catalog[cid]["side"] = "back"
    return catalog


def save_catalog(catalog: dict, path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False)


def webcam_view(image):
    """PIL RGB -> PIL RGB degraded like a card seen by a webcam above the table."""
    import cv2
    from PIL import Image

    try:
        from build_lowres_index import degrade
    except ImportError:  # imported as scripts.update_card_index
        from scripts.build_lowres_index import degrade

    bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    return Image.fromarray(cv2.cvtColor(degrade(bgr), cv2.COLOR_BGR2RGB))


def update_lowres_index(model, preprocess, merged_ids, new_ids, device, batch_size, images_dir: Path):
    """Keep data/embeddings_lowres.npy row-aligned with the main index.

    Appends rows for new cards if the companion index is aligned, otherwise
    rebuilds it from all images.
    """
    try:
        old = np.load(LOWRES_EMBEDDINGS_PATH)
    except (FileNotFoundError, ValueError, OSError):
        old = None
    previous = len(merged_ids) - len(new_ids)

    if old is not None and old.ndim == 2 and old.shape[0] == previous:
        ids_todo = list(new_ids)
    else:
        logger.info("Low-res index missing or out of sync; rebuilding it for all %d cards.", len(merged_ids))
        old, ids_todo = None, list(merged_ids)

    paths = [images_dir / f"{cid}.jpg" for cid in ids_todo]
    low, low_ids = embed_images(paths, model, preprocess, device, batch_size, transform=webcam_view)
    if low_ids != ids_todo:
        logger.warning("Some images could not be read; low-res index not updated (run build_lowres_index.py).")
        return
    matrix = low if old is None else np.concatenate([old, low], axis=0)
    if Path(LOWRES_EMBEDDINGS_PATH).exists():
        shutil.copy2(LOWRES_EMBEDDINGS_PATH, f"{LOWRES_EMBEDDINGS_PATH}.bak")
    np.save(LOWRES_EMBEDDINGS_PATH, matrix)
    logger.info("Low-res index updated: %s", matrix.shape)


def update_art_index(model, preprocess, merged_ids, new_ids, device, batch_size, images_dir: Path):
    """Keep data/embeddings_art.npy (artwork windows) row-aligned with the index."""
    try:
        from build_art_index import build
    except ImportError:  # imported as scripts.update_card_index
        from scripts.build_art_index import build
    try:
        old = np.load(ART_EMBEDDINGS_PATH)
    except (FileNotFoundError, ValueError, OSError):
        old = None
    previous = len(merged_ids) - len(new_ids)
    if old is not None and old.ndim == 2 and old.shape[0] == previous:
        ids_todo = list(new_ids)
    else:
        logger.info("Art index missing or out of sync; rebuilding it for all %d cards.", len(merged_ids))
        old, ids_todo = None, list(merged_ids)
    if not ids_todo:
        return
    art = build(ids_todo, images_dir, model, preprocess, device, batch_size)
    matrix = art if old is None else np.concatenate([old, art], axis=0)
    if Path(ART_EMBEDDINGS_PATH).exists():
        shutil.copy2(ART_EMBEDDINGS_PATH, f"{ART_EMBEDDINGS_PATH}.bak")
    np.save(ART_EMBEDDINGS_PATH, matrix)
    logger.info("Art index updated: %s", matrix.shape)


def _load_clip(device: str):
    import open_clip

    model, _, preprocess = open_clip.create_model_and_transforms(
        CLIP_MODEL_NAME, pretrained=CLIP_PRETRAINED, device=device
    )
    model.eval()
    return model, preprocess


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Download new SWU cards and update the embedding index.")
    parser.add_argument("--dry-run", action="store_true", help="Only report what would change.")
    parser.add_argument("--skip-download", action="store_true", help="Do not contact swuapi.com; use images on disk.")
    parser.add_argument("--rebuild", action="store_true", help="Re-embed every image instead of only new ones.")
    parser.add_argument(
        "--catalog-only", action="store_true", help="Only refresh data/card_catalog.json (card names/sets)."
    )
    parser.add_argument("--device", default=DEVICE, help="cpu or cuda (default from DEVICE env).")
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    images_dir = Path(IMAGES_DIR)

    # 1) Download images we do not have yet
    if not args.skip_download:
        import requests
        from download_swu_cards import download_card_images, fetch_card_list

        try:
            cards = fetch_card_list(SWUAPI_BASE_URL)
        except requests.RequestException as e:
            logger.error("Could not fetch the card list: %s", e)
            return 1
        cards = with_back_sides(cards)

        if not args.dry_run:
            save_catalog(build_catalog(cards), CATALOG_PATH)
            logger.info("Card catalog saved (%d cards) to %s", len(cards), CATALOG_PATH)
        if args.catalog_only:
            return 0

        known_on_disk = {p.stem for p in list_image_paths(images_dir)}
        api_ids = {c.get("id") or c.get("cardId") or c.get("card_id") or c.get("uuid") for c in cards}
        missing = [
            c
            for c in cards
            if (c.get("id") or c.get("cardId") or c.get("card_id") or c.get("uuid")) not in known_on_disk
        ]
        logger.info("API has %d cards; %d not downloaded yet.", len(api_ids), len(missing))

        if args.dry_run:
            existing, existing_ids = load_existing_index(EMBEDDINGS_PATH, CARD_INDEX_PATH, EMBEDDING_DIM)
            new_ids = [i for i in api_ids if i and i not in set(existing_ids)]
            logger.info(
                "Dry run: %d cards in the index, %d cards from the API are missing from it.",
                len(existing_ids),
                len(new_ids),
            )
            return 0

        summary = download_card_images(cards, images_dir, skip_existing=True)
        logger.info("Downloaded %d, skipped %d, failed %d.", summary.downloaded, summary.skipped, summary.failed)

    # 2) Work out what needs embedding
    existing, existing_ids = (
        (None, []) if args.rebuild else load_existing_index(EMBEDDINGS_PATH, CARD_INDEX_PATH, EMBEDDING_DIM)
    )
    image_paths = list_image_paths(images_dir)
    todo = image_paths if existing is None else find_new_images(image_paths, existing_ids)

    logger.info("Index has %d cards; %d images to embed.", len(existing_ids), len(todo))
    if args.dry_run:
        return 0
    if not todo:
        logger.info("Index is already up to date.")
        return 0

    # 3) Embed and merge
    model, preprocess = _load_clip(args.device)
    new_embeddings, new_ids = embed_images(todo, model, preprocess, args.device, args.batch_size)
    if not new_ids:
        logger.error("No image could be embedded.")
        return 1

    merged, merged_ids = merge_index(existing, existing_ids, new_embeddings, new_ids)
    backup_and_save(merged, merged_ids, EMBEDDINGS_PATH, CARD_INDEX_PATH)
    update_lowres_index(model, preprocess, merged_ids, new_ids, args.device, args.batch_size, images_dir)
    if ART_WEIGHT > 0 or Path(ART_EMBEDDINGS_PATH).exists():
        update_art_index(model, preprocess, merged_ids, new_ids, args.device, args.batch_size, images_dir)

    logger.info("Index updated: +%d cards, %d total. Restart the ml-service to load it.", len(new_ids), len(merged_ids))
    return 0


if __name__ == "__main__":
    sys.exit(main())
