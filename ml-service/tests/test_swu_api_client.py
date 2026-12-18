"""Unit tests for SWUAPIClient.

Tests cover successful API interactions, error handling (timeouts, HTTP errors,
malformed responses, network errors), and input validation.

**Validates: Requirements 2.1, 2.5**
"""

import pytest
import requests
from unittest.mock import patch, Mock

from swu_api_client import SWUAPIClient


@pytest.fixture
def client():
    """Create a SWUAPIClient instance with test defaults."""
    return SWUAPIClient(base_url="https://test.swuapi.com/cards", timeout=5.0)


def _make_mock_response(status_code=200, json_data=None, raise_for_status=None):
    """Create a mock response object."""
    mock_resp = Mock()
    mock_resp.status_code = status_code
    if json_data is not None:
        mock_resp.json.return_value = json_data
    if raise_for_status:
        mock_resp.raise_for_status.side_effect = raise_for_status
    else:
        mock_resp.raise_for_status.return_value = None
    return mock_resp


class TestSearchByNameSuccess:
    """Test successful search returning card data (mocked HTTP)."""

    @patch("swu_api_client.requests.get")
    def test_returns_normalized_card_list_from_array_response(self, mock_get, client):
        """Successful search with a top-level array response returns normalized cards."""
        api_cards = [
            {
                "id": "card-uuid-001",
                "name": "Luke Skywalker",
                "subtitle": "Faithful Friend",
                "set": "SOR",
                "set_name": "Spark of Rebellion",
                "collector_number": "001",
                "type": "Unit",
                "aspects": ["Heroism"],
                "cost": 3,
                "power": 3,
                "hp": 5,
                "rarity": "Common",
                "front_image_url": "https://images.swu.com/luke.png",
            }
        ]
        mock_get.return_value = _make_mock_response(json_data=api_cards)

        result = client.search_by_name("Luke Skywalker")

        assert len(result) == 1
        assert result[0]["id"] == "card-uuid-001"
        assert result[0]["name"] == "Luke Skywalker"
        assert result[0]["subtitle"] == "Faithful Friend"
        assert result[0]["set"] == "SOR"
        assert result[0]["set_name"] == "Spark of Rebellion"
        assert result[0]["collector_number"] == "001"
        assert result[0]["type"] == "Unit"
        assert result[0]["aspects"] == ["Heroism"]
        assert result[0]["cost"] == 3
        assert result[0]["power"] == 3
        assert result[0]["hp"] == 5
        assert result[0]["rarity"] == "Common"
        assert result[0]["front_image_url"] == "https://images.swu.com/luke.png"

    @patch("swu_api_client.requests.get")
    def test_returns_normalized_cards_from_data_envelope(self, mock_get, client):
        """Successful search with a {data: [...]} envelope returns normalized cards."""
        api_cards = {
            "data": [
                {"id": "uuid-1", "name": "Darth Vader", "subtitle": "Dark Lord"},
                {"id": "uuid-2", "name": "Darth Vader", "subtitle": "Sith Apprentice"},
            ]
        }
        mock_get.return_value = _make_mock_response(json_data=api_cards)

        result = client.search_by_name("Darth Vader")

        assert len(result) == 2
        assert result[0]["name"] == "Darth Vader"
        assert result[0]["subtitle"] == "Dark Lord"
        assert result[1]["subtitle"] == "Sith Apprentice"

    @patch("swu_api_client.requests.get")
    def test_normalizes_alternate_field_names(self, mock_get, client):
        """Card data with alternate field names is normalized correctly."""
        api_cards = [
            {
                "uuid": "alt-uuid-001",
                "title": "Han Solo",
                "subTitle": "Audacious Smuggler",
                "setCode": "TWI",
                "setName": "Twilight of the Republic",
                "collectorNumber": "042",
                "cardType": "Unit",
                "aspects": ["Cunning", "Villainy"],
                "cost": 5,
                "power": 4,
                "health": 6,
                "rarity": "Rare",
                "frontArt": "https://images.swu.com/han.png",
            }
        ]
        mock_get.return_value = _make_mock_response(json_data=api_cards)

        result = client.search_by_name("Han Solo")

        assert result[0]["id"] == "alt-uuid-001"
        assert result[0]["name"] == "Han Solo"
        assert result[0]["subtitle"] == "Audacious Smuggler"
        assert result[0]["set"] == "TWI"
        assert result[0]["set_name"] == "Twilight of the Republic"
        assert result[0]["collector_number"] == "042"
        assert result[0]["type"] == "Unit"
        assert result[0]["hp"] == 6
        assert result[0]["front_image_url"] == "https://images.swu.com/han.png"

    @patch("swu_api_client.requests.get")
    def test_passes_correct_query_params_and_timeout(self, mock_get, client):
        """Verifies the correct URL, query params, and timeout are used."""
        mock_get.return_value = _make_mock_response(json_data=[])

        client.search_by_name("Leia Organa")

        mock_get.assert_called_once_with(
            "https://test.swuapi.com/cards",
            params={"name": "Leia Organa"},
            timeout=5.0,
        )

    @patch("swu_api_client.requests.get")
    def test_strips_whitespace_from_query(self, mock_get, client):
        """Leading/trailing whitespace in name is stripped before querying."""
        mock_get.return_value = _make_mock_response(json_data=[])

        client.search_by_name("  Boba Fett  ")

        mock_get.assert_called_once_with(
            "https://test.swuapi.com/cards",
            params={"name": "Boba Fett"},
            timeout=5.0,
        )


class TestSearchByNameTimeout:
    """Test timeout handling returns empty list."""

    @patch("swu_api_client.requests.get")
    def test_timeout_returns_empty_list(self, mock_get, client):
        """When requests.get raises Timeout, search_by_name returns []."""
        mock_get.side_effect = requests.exceptions.Timeout("Connection timed out")

        result = client.search_by_name("Luke Skywalker")

        assert result == []

    @patch("swu_api_client.requests.get")
    def test_timeout_does_not_raise(self, mock_get, client):
        """Timeout exception is handled gracefully without propagation."""
        mock_get.side_effect = requests.exceptions.Timeout()

        # Should not raise
        result = client.search_by_name("Any Card")
        assert isinstance(result, list)


class TestSearchByNameHTTPError:
    """Test HTTP error (e.g., 500) returns empty list."""

    @patch("swu_api_client.requests.get")
    def test_http_500_returns_empty_list(self, mock_get, client):
        """When the API returns HTTP 500, search_by_name returns []."""
        mock_resp = Mock()
        mock_resp.status_code = 500
        mock_resp.raise_for_status.side_effect = requests.exceptions.HTTPError(
            response=mock_resp
        )
        mock_get.return_value = mock_resp

        result = client.search_by_name("Chewbacca")

        assert result == []

    @patch("swu_api_client.requests.get")
    def test_http_404_returns_empty_list(self, mock_get, client):
        """When the API returns HTTP 404, search_by_name returns []."""
        mock_resp = Mock()
        mock_resp.status_code = 404
        mock_resp.raise_for_status.side_effect = requests.exceptions.HTTPError(
            response=mock_resp
        )
        mock_get.return_value = mock_resp

        result = client.search_by_name("Nonexistent Card")

        assert result == []


class TestSearchByNameMalformedJSON:
    """Test malformed JSON response returns empty list."""

    @patch("swu_api_client.requests.get")
    def test_invalid_json_returns_empty_list(self, mock_get, client):
        """When response.json() raises ValueError, returns []."""
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.side_effect = ValueError("No JSON object could be decoded")
        mock_get.return_value = mock_resp

        result = client.search_by_name("Luke Skywalker")

        assert result == []

    @patch("swu_api_client.requests.get")
    def test_unexpected_response_type_returns_empty_list(self, mock_get, client):
        """When API returns an unexpected type (e.g., string), returns []."""
        mock_get.return_value = _make_mock_response(json_data="not a valid response")

        result = client.search_by_name("Luke Skywalker")

        assert result == []


class TestSearchByNameNetworkError:
    """Test network/connection error returns empty list."""

    @patch("swu_api_client.requests.get")
    def test_connection_error_returns_empty_list(self, mock_get, client):
        """When requests.get raises ConnectionError, returns []."""
        mock_get.side_effect = requests.exceptions.ConnectionError(
            "Failed to establish a connection"
        )

        result = client.search_by_name("Obi-Wan Kenobi")

        assert result == []

    @patch("swu_api_client.requests.get")
    def test_generic_request_exception_returns_empty_list(self, mock_get, client):
        """When requests.get raises a generic RequestException, returns []."""
        mock_get.side_effect = requests.exceptions.RequestException("Unknown error")

        result = client.search_by_name("Yoda")

        assert result == []


class TestSearchByNameEmptyQuery:
    """Test empty query string returns [] without making HTTP call."""

    @patch("swu_api_client.requests.get")
    def test_empty_string_returns_empty_without_http_call(self, mock_get, client):
        """Calling search_by_name('') returns [] without making an HTTP request."""
        result = client.search_by_name("")

        assert result == []
        mock_get.assert_not_called()

    @patch("swu_api_client.requests.get")
    def test_whitespace_only_returns_empty_without_http_call(self, mock_get, client):
        """Calling search_by_name('   ') returns [] without making an HTTP request."""
        result = client.search_by_name("   ")

        assert result == []
        mock_get.assert_not_called()

    @patch("swu_api_client.requests.get")
    def test_none_like_empty_returns_empty_without_http_call(self, mock_get, client):
        """Calling search_by_name with empty/blank string returns [] without HTTP call."""
        result = client.search_by_name("\t\n")

        assert result == []
        mock_get.assert_not_called()


class TestClientInitialization:
    """Test client initialization with custom and default parameters."""

    def test_custom_base_url_and_timeout(self):
        """Client respects custom base_url and timeout values."""
        client = SWUAPIClient(base_url="https://custom.api.com/search", timeout=10.0)
        assert client.base_url == "https://custom.api.com/search"
        assert client.timeout == 10.0

    def test_default_values_from_config(self):
        """Client uses swu_config defaults when no args provided."""
        client = SWUAPIClient()
        # Should use values from swu_config module
        assert client.base_url is not None
        assert client.timeout > 0
