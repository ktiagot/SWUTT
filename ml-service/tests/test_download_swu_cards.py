"""
Property-based tests for download_swu_cards module.

**Validates: Requirements 1.3, 1.4, 2.5, 7.1**

Property 11: Download Idempotency
For any set of card identifiers where some images already exist locally,
re-running the download process SHALL not re-download existing images and
SHALL only fetch images not yet present in the output directory.

Property 12: Error Resilience and Exclusion
For any batch of items where some fail processing (network error during download),
the final output SHALL contain entries only for successfully processed items,
and the total count of successful + failed items SHALL equal the input batch size.
"""

import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

# Ensure ml-service root is on sys.path
ML_SERVICE_DIR = str(Path(__file__).resolve().parent.parent)
if ML_SERVICE_DIR not in sys.path:
    sys.path.insert(0, ML_SERVICE_DIR)


def _import_download_module():
    """Import download_swu_cards with heavy deps mocked if unavailable."""
    try:
        import torch  # noqa: F401
    except ImportError:
        for mod_name in [
            "torch", "torch.nn", "torchvision",
            "torchvision.transforms", "torchvision.models",
            "PIL", "PIL.Image",
        ]:
            if mod_name not in sys.modules:
                sys.modules[mod_name] = MagicMock()

    try:
        import numpy  # noqa: F401
    except ImportError:
        sys.modules["numpy"] = MagicMock()

    from scripts.download_swu_cards import download_card_images, DownloadSummary
    return download_card_images, DownloadSummary


download_card_images, DownloadSummary = _import_download_module()


# --- Strategies ---

# Strategy for generating a card identifier (simple alphanumeric IDs)
card_id_strategy = st.from_regex(r"[A-Z]{2,4}_[0-9]{3}", fullmatch=True)

# Strategy for generating a batch of unique cards (min 2 to allow some fail, some succeed)
cards_batch_strategy = st.lists(
    card_id_strategy,
    min_size=2,
    max_size=20,
    unique=True,
).map(
    lambda ids: [
        {"id": cid, "frontImageUrl": f"https://example.com/{cid}.jpg"}
        for cid in ids
    ]
)


def fail_indices_strategy(batch_size):
    """Generate a set of indices that should fail (at least 1, fewer than all)."""
    return st.lists(
        st.integers(min_value=0, max_value=batch_size - 1),
        min_size=1,
        max_size=batch_size - 1,
        unique=True,
    ).map(set)


class TestDownloadIdempotency:
    """
    Property 11: Download Idempotency

    For any set of cards where some images already exist, re-running download
    does not re-download existing images and only fetches images not yet present.

    **Validates: Requirements 1.4, 7.1**
    """

    @given(data=st.data())
    @settings(max_examples=50, deadline=None)
    def test_existing_images_are_skipped(self, data):
        """
        For any set of cards where some images already exist on disk,
        download_card_images with skip_existing=True skips already-existing images.

        **Validates: Requirements 1.4**
        """
        # Generate a random list of cards
        cards = data.draw(cards_batch_strategy)
        num_cards = len(cards)

        # Select a random subset of cards to pre-create on disk
        pre_existing_indices = data.draw(
            st.lists(
                st.integers(min_value=0, max_value=num_cards - 1),
                unique=True,
                min_size=0,
                max_size=num_cards,
            )
        )

        tmp_dir = tempfile.mkdtemp()
        try:
            # Pre-create image files for selected cards
            output_dir = Path(tmp_dir) / "card_images"
            output_dir.mkdir(parents=True, exist_ok=True)

            pre_existing_ids = set()
            for idx in pre_existing_indices:
                card_id = cards[idx]["id"]
                image_path = output_dir / f"{card_id}.jpg"
                image_path.write_bytes(b"existing_image_data")
                pre_existing_ids.add(card_id)

            # Track which URLs are actually fetched
            downloaded_urls = []

            def mock_get(url, timeout=None):
                downloaded_urls.append(url)
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.content = b"new_image_data"
                mock_response.raise_for_status = MagicMock()
                return mock_response

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(cards, output_dir, skip_existing=True)

            # Verify: skipped count matches pre-existing count
            assert summary.skipped == len(pre_existing_ids), (
                f"Expected skipped={len(pre_existing_ids)}, got {summary.skipped}"
            )

            # Verify: downloaded count matches cards NOT pre-existing
            expected_downloads = num_cards - len(pre_existing_ids)
            assert summary.downloaded == expected_downloads, (
                f"Expected downloaded={expected_downloads}, got {summary.downloaded}"
            )

            # Verify: no HTTP request was made for pre-existing card images
            pre_existing_urls = {
                card["frontImageUrl"]
                for card in cards
                if card["id"] in pre_existing_ids
            }
            for url in downloaded_urls:
                assert url not in pre_existing_urls, (
                    f"Pre-existing card was re-downloaded (URL: {url})"
                )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @given(data=st.data())
    @settings(max_examples=50, deadline=None)
    def test_idempotent_second_run(self, data):
        """
        Running download_card_images twice on the same set of cards yields the same
        final state: second run downloads nothing and skips all.

        **Validates: Requirements 1.4, 7.1**
        """
        # Generate a random list of cards
        cards = data.draw(cards_batch_strategy)

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"
            output_dir.mkdir(parents=True, exist_ok=True)

            def mock_get(url, timeout=None):
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.content = b"downloaded_image_data"
                mock_response.raise_for_status = MagicMock()
                return mock_response

            # First run: downloads everything
            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                first_summary = download_card_images(cards, output_dir, skip_existing=True)

            # All should be downloaded on first run
            assert first_summary.downloaded == len(cards)
            assert first_summary.skipped == 0

            # Track calls in second run
            second_run_urls = []

            def mock_get_second(url, timeout=None):
                second_run_urls.append(url)
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.content = b"downloaded_image_data"
                mock_response.raise_for_status = MagicMock()
                return mock_response

            # Second run: should skip all existing
            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get_second):
                second_summary = download_card_images(cards, output_dir, skip_existing=True)

            # Verify idempotency: second run downloads nothing
            assert second_summary.downloaded == 0, (
                f"Second run should download 0, got {second_summary.downloaded}"
            )
            assert second_summary.skipped == len(cards), (
                f"Second run should skip all {len(cards)}, got {second_summary.skipped}"
            )
            assert second_summary.failed == 0

            # Verify no HTTP requests were made in second run
            assert len(second_run_urls) == 0, (
                f"No HTTP requests expected in second run, got {len(second_run_urls)}"
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @given(data=st.data())
    @settings(max_examples=50, deadline=None)
    def test_only_new_images_are_downloaded(self, data):
        """
        For any set of cards with a subset already existing, only the non-existing
        card images trigger HTTP downloads.

        **Validates: Requirements 7.1**
        """
        # Generate a random list of cards (at least 2 to have both existing and new)
        cards = data.draw(cards_batch_strategy)
        num_cards = len(cards)

        # Ensure at least one exists and one doesn't
        pre_existing_count = data.draw(
            st.integers(min_value=1, max_value=num_cards - 1)
        )
        pre_existing_indices = data.draw(
            st.lists(
                st.integers(min_value=0, max_value=num_cards - 1),
                unique=True,
                min_size=pre_existing_count,
                max_size=pre_existing_count,
            )
        )

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"
            output_dir.mkdir(parents=True, exist_ok=True)

            pre_existing_ids = set()
            for idx in pre_existing_indices:
                card_id = cards[idx]["id"]
                image_path = output_dir / f"{card_id}.jpg"
                image_path.write_bytes(b"pre_existing_content")
                pre_existing_ids.add(card_id)

            new_card_ids = {c["id"] for c in cards} - pre_existing_ids

            # Track which card IDs are actually downloaded
            downloaded_card_ids = []

            def mock_get(url, timeout=None):
                # Extract card ID from the URL pattern
                for card in cards:
                    if card["frontImageUrl"] == url:
                        downloaded_card_ids.append(card["id"])
                        break
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.content = b"new_image_content"
                mock_response.raise_for_status = MagicMock()
                return mock_response

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(cards, output_dir, skip_existing=True)

            # Verify only new images were downloaded
            assert set(downloaded_card_ids) == new_card_ids, (
                f"Downloaded IDs {set(downloaded_card_ids)} != expected new IDs {new_card_ids}"
            )
            assert summary.downloaded == len(new_card_ids)
            assert summary.skipped == len(pre_existing_ids)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


class TestErrorResilience:
    """
    Property 12: Error Resilience and Exclusion

    **Validates: Requirements 1.3, 2.5**

    For any batch where some items fail download due to network errors,
    the final output contains only successful items on disk, and
    summary.downloaded + summary.failed + summary.skipped == summary.total_processed.
    """

    @given(data=st.data())
    @settings(max_examples=50, deadline=None)
    def test_error_resilience_only_successful_items_on_disk(self, data):
        """
        For any batch where some cards fail download, only successfully
        downloaded images exist on disk. No partial or corrupt files for failed cards.

        **Validates: Requirements 1.3**
        """
        import requests as req_module

        # Generate a batch of cards
        cards = data.draw(cards_batch_strategy)
        batch_size = len(cards)

        # Decide which cards will fail
        fail_indices = data.draw(fail_indices_strategy(batch_size))

        fail_card_urls = {cards[i]["frontImageUrl"] for i in fail_indices}

        # Fake image content for successful downloads
        fake_image_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 100

        def mock_get(url, timeout=30):
            """Mock requests.get that fails for specified URLs."""
            if url in fail_card_urls:
                raise req_module.RequestException(
                    f"Simulated network error for {url}"
                )
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = fake_image_bytes
            mock_response.raise_for_status = MagicMock()
            return mock_response

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(cards, output_dir, skip_existing=False)

            # Verify: only successful cards have files on disk
            files_on_disk = set(f.stem for f in output_dir.iterdir() if f.is_file())
            expected_success_ids = {
                cards[i]["id"] for i in range(batch_size) if i not in fail_indices
            }
            expected_fail_ids = {cards[i]["id"] for i in fail_indices}

            # All successful card images exist on disk
            assert files_on_disk == expected_success_ids, (
                f"Files on disk should match successful cards. "
                f"On disk: {files_on_disk}, Expected: {expected_success_ids}"
            )

            # No failed card has a file on disk
            assert files_on_disk.isdisjoint(expected_fail_ids), (
                f"Failed cards should NOT have files on disk. "
                f"Found: {files_on_disk & expected_fail_ids}"
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @given(data=st.data())
    @settings(max_examples=50, deadline=None)
    def test_error_resilience_summary_arithmetic(self, data):
        """
        For any batch where some cards fail download,
        summary.downloaded + summary.failed + summary.skipped == summary.total_processed.

        **Validates: Requirements 1.3, 2.5**
        """
        import requests as req_module

        # Generate a batch of cards
        cards = data.draw(cards_batch_strategy)
        batch_size = len(cards)

        # Decide which cards will fail
        fail_indices = data.draw(fail_indices_strategy(batch_size))

        fail_card_urls = {cards[i]["frontImageUrl"] for i in fail_indices}

        fake_image_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 100

        def mock_get(url, timeout=30):
            if url in fail_card_urls:
                raise req_module.RequestException(
                    f"Simulated network error for {url}"
                )
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = fake_image_bytes
            mock_response.raise_for_status = MagicMock()
            return mock_response

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(cards, output_dir, skip_existing=False)

            # Core property: arithmetic of summary counts
            assert summary.downloaded + summary.failed + summary.skipped == summary.total_processed, (
                f"Summary arithmetic violated: "
                f"downloaded({summary.downloaded}) + failed({summary.failed}) + "
                f"skipped({summary.skipped}) != total_processed({summary.total_processed})"
            )

            # Additional: total_processed equals input batch size
            assert summary.total_processed == batch_size, (
                f"total_processed({summary.total_processed}) should equal batch_size({batch_size})"
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @given(data=st.data())
    @settings(max_examples=50, deadline=None)
    def test_error_resilience_failed_counted_correctly(self, data):
        """
        For any batch where some cards fail download, failed cards are counted
        in summary.failed and successful cards in summary.downloaded.

        **Validates: Requirements 1.3, 2.5**
        """
        import requests as req_module

        # Generate a batch of cards
        cards = data.draw(cards_batch_strategy)
        batch_size = len(cards)

        # Decide which cards will fail
        fail_indices = data.draw(fail_indices_strategy(batch_size))

        expected_fail_count = len(fail_indices)
        expected_success_count = batch_size - expected_fail_count

        fail_card_urls = {cards[i]["frontImageUrl"] for i in fail_indices}

        fake_image_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 100

        def mock_get(url, timeout=30):
            if url in fail_card_urls:
                raise req_module.RequestException(
                    f"Simulated network error for {url}"
                )
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = fake_image_bytes
            mock_response.raise_for_status = MagicMock()
            return mock_response

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(cards, output_dir, skip_existing=False)

            # Failed count matches expected
            assert summary.failed == expected_fail_count, (
                f"summary.failed({summary.failed}) should equal "
                f"expected_fail_count({expected_fail_count})"
            )

            # Downloaded count matches expected
            assert summary.downloaded == expected_success_count, (
                f"summary.downloaded({summary.downloaded}) should equal "
                f"expected_success_count({expected_success_count})"
            )

            # Skipped should be 0 since skip_existing=False and no pre-existing files
            assert summary.skipped == 0, (
                f"summary.skipped should be 0, got {summary.skipped}"
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)



class TestSummaryCountAccuracy:
    """
    Property 13: Summary Count Accuracy

    For any download execution, downloaded + skipped + failed == total cards processed.

    **Validates: Requirements 1.5**
    """

    @given(data=st.data())
    @settings(max_examples=200, deadline=None)
    def test_summary_counts_sum_to_total_processed(self, data):
        """
        For any combination of card outcomes (success, failure, skip, missing data),
        the invariant downloaded + skipped + failed == total_processed SHALL hold.

        **Validates: Requirements 1.5**
        """
        import requests as req_module

        # Strategy for card outcome
        card_outcome = st.sampled_from(
            ["success", "no_url", "no_id", "http_error", "existing"]
        )
        outcomes = data.draw(st.lists(card_outcome, min_size=0, max_size=50))

        # Build card list from outcomes
        cards = []
        existing_card_ids = set()
        success_urls = set()
        fail_urls = set()

        for i, outcome in enumerate(outcomes):
            if outcome == "no_id":
                # Card with no identifier field - counts as failed
                cards.append({"frontImageUrl": f"https://example.com/card_{i}.jpg"})
            elif outcome == "no_url":
                # Card with identifier but no image URL - counts as failed
                cards.append({"id": f"PROP13_{i:04d}"})
            else:
                card = {
                    "id": f"PROP13_{i:04d}",
                    "frontImageUrl": f"https://example.com/card_{i}.jpg",
                }
                cards.append(card)
                url = f"https://example.com/card_{i}.jpg"
                if outcome == "existing":
                    existing_card_ids.add(f"PROP13_{i:04d}")
                elif outcome == "success":
                    success_urls.add(url)
                elif outcome == "http_error":
                    fail_urls.add(url)

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"
            output_dir.mkdir(parents=True, exist_ok=True)

            # Pre-create files for cards that should be "existing"
            for card_id in existing_card_ids:
                (output_dir / f"{card_id}.jpg").write_bytes(b"fake image data")

            def mock_get(url, timeout=30):
                if url in fail_urls:
                    raise req_module.RequestException("Simulated HTTP error")
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.content = b"fake image bytes"
                mock_response.raise_for_status = MagicMock()
                return mock_response

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(
                    cards=cards,
                    output_dir=output_dir,
                    skip_existing=True,
                )

            # PROPERTY: downloaded + skipped + failed == total_processed
            assert summary.downloaded + summary.skipped + summary.failed == summary.total_processed, (
                f"Sum mismatch: downloaded={summary.downloaded} + skipped={summary.skipped} + "
                f"failed={summary.failed} = "
                f"{summary.downloaded + summary.skipped + summary.failed}, "
                f"but total_processed={summary.total_processed}"
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @given(data=st.data())
    @settings(max_examples=100, deadline=None)
    def test_total_processed_equals_input_count(self, data):
        """
        For any input card list, total_processed SHALL equal the number of input cards.
        This is a stronger form: not only must the sum be consistent,
        but total_processed must account for every input card.

        **Validates: Requirements 1.5**
        """
        import requests as req_module

        card_outcome = st.sampled_from(
            ["success", "no_url", "no_id", "http_error", "existing"]
        )
        outcomes = data.draw(st.lists(card_outcome, min_size=0, max_size=50))

        cards = []
        existing_card_ids = set()
        success_urls = set()
        fail_urls = set()

        for i, outcome in enumerate(outcomes):
            if outcome == "no_id":
                cards.append({"frontImageUrl": f"https://example.com/card_{i}.jpg"})
            elif outcome == "no_url":
                cards.append({"id": f"P13B_{i:04d}"})
            else:
                card = {
                    "id": f"P13B_{i:04d}",
                    "frontImageUrl": f"https://example.com/card_{i}.jpg",
                }
                cards.append(card)
                url = f"https://example.com/card_{i}.jpg"
                if outcome == "existing":
                    existing_card_ids.add(f"P13B_{i:04d}")
                elif outcome == "success":
                    success_urls.add(url)
                elif outcome == "http_error":
                    fail_urls.add(url)

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"
            output_dir.mkdir(parents=True, exist_ok=True)

            for card_id in existing_card_ids:
                (output_dir / f"{card_id}.jpg").write_bytes(b"fake image data")

            def mock_get(url, timeout=30):
                if url in fail_urls:
                    raise req_module.RequestException("Simulated HTTP error")
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.content = b"fake image bytes"
                mock_response.raise_for_status = MagicMock()
                return mock_response

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(
                    cards=cards,
                    output_dir=output_dir,
                    skip_existing=True,
                )

            # PROPERTY: total_processed accounts for every card in the input list
            assert summary.total_processed == len(cards), (
                f"total_processed={summary.total_processed} != len(cards)={len(cards)}"
            )

            # PROPERTY: the arithmetic invariant still holds
            assert summary.downloaded + summary.skipped + summary.failed == summary.total_processed
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @given(n_cards=st.integers(min_value=0, max_value=30))
    @settings(max_examples=50, deadline=None)
    def test_all_successful_downloads_counted(self, n_cards):
        """
        When all cards have valid IDs, URLs, and downloads succeed,
        downloaded == total_processed and skipped == 0 and failed == 0.

        **Validates: Requirements 1.5**
        """
        cards = [
            {"id": f"P13C_{i:04d}", "frontImageUrl": f"https://example.com/card_{i}.jpg"}
            for i in range(n_cards)
        ]

        def mock_get(url, timeout=30):
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = b"fake image bytes"
            mock_response.raise_for_status = MagicMock()
            return mock_response

        tmp_dir = tempfile.mkdtemp()
        try:
            output_dir = Path(tmp_dir) / "card_images"

            with patch("scripts.download_swu_cards.requests.get", side_effect=mock_get):
                summary = download_card_images(
                    cards=cards,
                    output_dir=output_dir,
                    skip_existing=True,
                )

            # PROPERTY: all cards downloaded successfully
            assert summary.downloaded == n_cards
            assert summary.skipped == 0
            assert summary.failed == 0
            assert summary.downloaded + summary.skipped + summary.failed == summary.total_processed
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
