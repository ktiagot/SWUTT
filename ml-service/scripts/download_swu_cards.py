"""
CLI script to download SWU card front images from swuapi.com.

Usage:
    python scripts/download_swu_cards.py

Only downloads images that are not already present locally. It does NOT touch
the embedding index. To download new cards AND update the CLIP index in one
step (what you want when a new set is released), use:

    python scripts/update_card_index.py
"""

import json
import logging
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import numpy as np
import requests

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swu_config import IMAGES_DIR, SWUAPI_BASE_URL

logger = logging.getLogger(__name__)


@dataclass
class DownloadSummary:
    """Summary of a card image download run."""

    total_processed: int
    downloaded: int
    skipped: int
    failed: int


def fetch_card_list(base_url: str) -> List[Dict]:
    """Fetch all cards from swuapi.com GET /cards with pagination.

    Args:
        base_url: The base URL for the card API endpoint.

    Returns:
        List of card dictionaries from the API response.

    Raises:
        requests.RequestException: If the API request fails.
    """
    logger.info(f"Fetching card list from {base_url}")
    all_cards = []
    page = 1
    offset = 0
    limit = 100

    while True:
        logger.info(f"Fetching page {page} (offset={offset})...")
        separator = "&" if "?" in base_url else "?"
        url = f"{base_url}{separator}limit={limit}&offset={offset}"
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()

        # Extract cards from response
        if isinstance(data, list):
            all_cards.extend(data)
            break
        elif isinstance(data, dict):
            cards = data.get("cards") or data.get("data") or []
            all_cards.extend(cards)

            # Check if we've fetched all cards
            pagination = data.get("pagination", {})
            total = pagination.get("total", 0)
            if len(all_cards) >= total or len(cards) == 0:
                break
            offset += limit
            page += 1
        else:
            break

    logger.info(f"Fetched {len(all_cards)} cards total from API")
    return all_cards


def _download_one(card_id: str, url: str, image_path: Path) -> bool:
    """Download a single image. Returns True on success."""
    try:
        # (connect, read) timeouts: fail fast on unreachable hosts.
        img_response = requests.get(url, timeout=(10, 30))
        img_response.raise_for_status()
        # Write to a temp file first so an interrupted run never leaves a
        # truncated image that would be skipped as "existing" next time.
        tmp_path = image_path.with_suffix(image_path.suffix + ".part")
        tmp_path.write_bytes(img_response.content)
        tmp_path.replace(image_path)
        return True
    except requests.RequestException as e:
        logger.warning(f"Failed to download card {card_id}: {e}")
        return False


def download_card_images(
    cards: List[Dict],
    output_dir: Path,
    skip_existing: bool = True,
    max_workers: int = 8,
) -> DownloadSummary:
    """Download front images for all cards.

    Downloads card images to the output directory, using the card identifier
    as the filename. Downloads run in parallel; network errors are logged per
    card and the run continues.

    Args:
        cards: List of card dictionaries containing image URLs and identifiers.
        output_dir: Directory path where images will be saved.
        skip_existing: If True, skip cards whose images already exist locally.
        max_workers: Number of parallel downloads.

    Returns:
        DownloadSummary with counts: total_processed, downloaded, skipped, failed.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    skipped = 0
    failed = 0
    jobs = []

    for i, card in enumerate(cards):
        # Extract card identifier - try common field names
        card_id = card.get("id") or card.get("cardId") or card.get("card_id") or card.get("uuid")
        if not card_id:
            logger.warning(f"Card at index {i} has no identifier, skipping")
            failed += 1
            continue

        # Extract front image URL
        front_image_url = (
            card.get("frontImageUrl")
            or card.get("front_image_url")
            or card.get("frontArt")
            or card.get("image")
        )
        if not front_image_url:
            logger.warning(f"Card {card_id} has no front image URL, skipping")
            failed += 1
            continue

        image_path = output_dir / f"{card_id}.jpg"
        if skip_existing and image_path.exists():
            skipped += 1
            continue

        jobs.append((card_id, front_image_url, image_path))

    logger.info(f"{len(jobs)} images to download ({skipped} already on disk)")

    downloaded = 0
    if jobs:
        with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
            futures = [pool.submit(_download_one, *job) for job in jobs]
            for done, future in enumerate(as_completed(futures), start=1):
                if future.result():
                    downloaded += 1
                else:
                    failed += 1
                if done % 50 == 0 or done == len(jobs):
                    logger.info(f"Download progress: {done}/{len(jobs)} ({downloaded} ok, {failed} failed)")

    total_processed = downloaded + skipped + failed
    return DownloadSummary(
        total_processed=total_processed,
        downloaded=downloaded,
        skipped=skipped,
        failed=failed,
    )


def save_embedding_store(
    embeddings: np.ndarray,
    card_ids: List[str],
    embeddings_path: str,
    card_index_path: str,
) -> None:
    """Save embedding matrix and card index to disk.

    Args:
        embeddings: NumPy float32 array of shape (N, D), unit-normalized rows.
        card_ids: List of card identifier strings, length N.
        embeddings_path: File path for saving the .npy embedding matrix.
        card_index_path: File path for saving the JSON card index.
    """
    # Ensure parent directories exist
    Path(embeddings_path).parent.mkdir(parents=True, exist_ok=True)
    Path(card_index_path).parent.mkdir(parents=True, exist_ok=True)

    np.save(embeddings_path, embeddings)
    with open(card_index_path, "w") as f:
        json.dump(card_ids, f)

    logger.info(f"Saved embeddings to {embeddings_path}")
    logger.info(f"Saved card index ({len(card_ids)} entries) to {card_index_path}")


def main():
    """Download any card images that are not yet present locally."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    logger.info(f"API URL: {SWUAPI_BASE_URL}")
    logger.info(f"Output directory: {IMAGES_DIR}")

    try:
        cards = fetch_card_list(SWUAPI_BASE_URL)
    except requests.RequestException as e:
        logger.error(f"Failed to fetch card list: {e}")
        sys.exit(1)

    if not cards:
        logger.warning("No cards returned from API")
        sys.exit(0)

    summary = download_card_images(cards, IMAGES_DIR, skip_existing=True)
    logger.info(
        f"Summary: total_processed={summary.total_processed}, "
        f"downloaded={summary.downloaded}, "
        f"skipped={summary.skipped}, "
        f"failed={summary.failed}"
    )

    if summary.downloaded > 0:
        logger.info(
            "New images downloaded. Run `python scripts/update_card_index.py "
            "--skip-download` to add them to the embedding index."
        )


if __name__ == "__main__":
    main()
