"""SWU API Client for querying the swuapi.com card database."""

import logging
from typing import Any

import requests

from swu_config import SWUAPI_SEARCH_URL, SWUAPI_TIMEOUT

logger = logging.getLogger(__name__)


class SWUAPIClient:
    """Client for querying swuapi.com card database.

    Provides card search by name with normalized response data.
    Handles HTTP errors, timeouts, and malformed responses gracefully
    by returning empty lists and logging warnings.
    """

    def __init__(self, base_url: str | None = None, timeout: float | None = None):
        """Initialize the SWU API client.

        Args:
            base_url: Base URL for the SWU API card search endpoint.
                      Defaults to SWUAPI_SEARCH_URL from swu_config.
            timeout: Request timeout in seconds.
                     Defaults to SWUAPI_TIMEOUT from swu_config.
        """
        self.base_url = base_url if base_url is not None else SWUAPI_SEARCH_URL
        self.timeout = timeout if timeout is not None else SWUAPI_TIMEOUT

    def search_by_name(self, name: str) -> list[dict]:
        """Search cards by name (title or title+subtitle).

        Queries the SWU API with the given name string and returns
        normalized card data for all matching results.

        Args:
            name: Card name to search for (title, or title + subtitle).

        Returns:
            List of normalized card data dictionaries. Returns an empty
            list if the request fails, times out, or returns malformed data.
        """
        if not name or not name.strip():
            return []

        try:
            response = requests.get(
                self.base_url,
                # swuapi.com filters by `name` (partial match); `q` is ignored.
                params={"name": name.strip()},
                timeout=self.timeout,
            )
            response.raise_for_status()

            data = response.json()
            cards = self._extract_cards(data)
            return [self._normalize_card(card) for card in cards]

        except requests.exceptions.Timeout:
            logger.warning(
                "SWU API request timed out after %.1fs for query: %s",
                self.timeout,
                name,
            )
            return []
        except requests.exceptions.HTTPError as e:
            logger.warning(
                "SWU API HTTP error %s for query: %s",
                e.response.status_code if e.response is not None else "unknown",
                name,
            )
            return []
        except requests.exceptions.ConnectionError:
            logger.warning(
                "SWU API connection error for query: %s", name
            )
            return []
        except requests.exceptions.RequestException as e:
            logger.warning(
                "SWU API request failed for query '%s': %s", name, e
            )
            return []
        except (ValueError, KeyError, TypeError) as e:
            logger.warning(
                "SWU API returned malformed response for query '%s': %s",
                name,
                e,
            )
            return []

    def _extract_cards(self, data: Any) -> list[dict]:
        """Extract the card list from the API response.

        The SWU API may return cards as a top-level list or nested
        under a 'data' key. This method handles both formats.

        Args:
            data: Parsed JSON response from the API.

        Returns:
            List of raw card dictionaries from the response.

        Raises:
            TypeError: If the response structure is unexpected.
        """
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            # Try common response envelope keys
            if "data" in data:
                cards = data["data"]
                if isinstance(cards, list):
                    return cards
            # The response itself might contain card fields at root
            # but we expect a list of cards, so treat dict-with-no-data as empty
            return []
        raise TypeError(f"Unexpected response type: {type(data).__name__}")

    def _normalize_card(self, card: dict) -> dict:
        """Normalize raw card data into a consistent structure.

        Maps various possible field names from the SWU API response
        to our expected normalized format.

        Args:
            card: Raw card dictionary from the API.

        Returns:
            Normalized card data dictionary with consistent field names.
        """
        return {
            "id": card.get("id") or card.get("uuid", ""),
            "name": card.get("name", card.get("title", "")),
            "subtitle": card.get("subtitle", card.get("subTitle", "")),
            "set": card.get("set") or card.get("set_code") or card.get("setCode", ""),
            "set_name": card.get("set_name", card.get("setName", "")),
            "collector_number": card.get(
                "collector_number", card.get("collectorNumber", card.get("number", ""))
            ),
            "type": card.get("type", card.get("cardType", "")),
            "aspects": card.get("aspects", []),
            "cost": card.get("cost", None),
            "power": card.get("power", None),
            "hp": card.get("hp", card.get("health", None)),
            "rarity": card.get("rarity", ""),
            "front_image_url": card.get(
                "front_image_url",
                card.get("frontArt", card.get("image", card.get("img", ""))),
            ),
        }
