"""
Property-based tests for swu_config module.

**Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.6**

Property 10: Configuration Defaults
For any configuration parameter, when the corresponding environment variable is not set,
the value SHALL equal the specified default. When the environment variable is set to a
valid value, the configuration SHALL use that value.
"""

import importlib
import os
import sys

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st


def reload_swu_config():
    """Reload the swu_config module to pick up env var changes."""
    if "swu_config" in sys.modules:
        del sys.modules["swu_config"]
    import swu_config
    return swu_config


def _unset_env(var_name):
    """Remove env var if it exists, return previous value or None."""
    return os.environ.pop(var_name, None)


def _restore_env(var_name, prev_value):
    """Restore env var to previous value, or remove if it was unset."""
    if prev_value is None:
        os.environ.pop(var_name, None)
    else:
        os.environ[var_name] = prev_value


# --- Strategies for generating valid config values ---

# Valid float values for thresholds (reasonable range for confidence)
valid_float_01 = st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False)

# Valid positive integers for count parameters
valid_positive_int = st.integers(min_value=1, max_value=1000)

# Valid file paths (simple alphanumeric paths with extension)
valid_path = st.from_regex(r"[a-zA-Z][a-zA-Z0-9_/]{1,30}\.[a-z]{2,4}", fullmatch=True)

# Valid URLs
valid_url = st.from_regex(r"https://[a-z]{3,10}\.[a-z]{2,5}/[a-z]{2,10}", fullmatch=True)


class TestConfigurationDefaults:
    """
    Property 10: Configuration Defaults

    **Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.6**
    """

    def test_confidence_threshold_default(self):
        """Requirement 8.1: CONFIDENCE_THRESHOLD defaults to 0.75 when env var is unset."""
        prev = _unset_env("CONFIDENCE_THRESHOLD")
        try:
            config = reload_swu_config()
            assert config.CONFIDENCE_THRESHOLD == 0.75
        finally:
            _restore_env("CONFIDENCE_THRESHOLD", prev)

    def test_embeddings_path_default(self):
        """Requirement 8.2: EMBEDDINGS_PATH defaults to ./data/embeddings.npy when env var is unset."""
        prev = _unset_env("EMBEDDINGS_PATH")
        try:
            config = reload_swu_config()
            assert config.EMBEDDINGS_PATH.endswith("embeddings.npy")
            assert "data" in config.EMBEDDINGS_PATH
        finally:
            _restore_env("EMBEDDINGS_PATH", prev)

    def test_card_index_path_default(self):
        """Requirement 8.3: CARD_INDEX_PATH defaults to ./data/card_index.json when env var is unset."""
        prev = _unset_env("CARD_INDEX_PATH")
        try:
            config = reload_swu_config()
            assert config.CARD_INDEX_PATH.endswith("card_index.json")
            assert "data" in config.CARD_INDEX_PATH
        finally:
            _restore_env("CARD_INDEX_PATH", prev)

    def test_max_cards_per_frame_default(self):
        """Requirement 8.4: MAX_CARDS_PER_FRAME defaults to 10 when env var is unset."""
        prev = _unset_env("MAX_CARDS_PER_FRAME")
        try:
            config = reload_swu_config()
            assert config.MAX_CARDS_PER_FRAME == 10
        finally:
            _restore_env("MAX_CARDS_PER_FRAME", prev)

    def test_top_n_matches_default(self):
        """Requirement 8.5: TOP_N_MATCHES defaults to 5 when env var is unset."""
        prev = _unset_env("TOP_N_MATCHES")
        try:
            config = reload_swu_config()
            assert config.TOP_N_MATCHES == 5
        finally:
            _restore_env("TOP_N_MATCHES", prev)

    def test_swuapi_base_url_default(self):
        """Requirement 8.6: SWUAPI_BASE_URL defaults to https://www.swuapi.com/cards when env var is unset."""
        prev = _unset_env("SWUAPI_BASE_URL")
        try:
            config = reload_swu_config()
            assert config.SWUAPI_BASE_URL == "https://www.swuapi.com/cards"
        finally:
            _restore_env("SWUAPI_BASE_URL", prev)

    @given(value=valid_float_01)
    @settings(max_examples=50)
    def test_confidence_threshold_uses_env_value(self, value):
        """
        Requirement 8.1: When CONFIDENCE_THRESHOLD env var is set to a valid float,
        the config uses that value.

        **Validates: Requirements 8.1**
        """
        prev = os.environ.get("CONFIDENCE_THRESHOLD")
        try:
            os.environ["CONFIDENCE_THRESHOLD"] = str(value)
            config = reload_swu_config()
            assert abs(config.CONFIDENCE_THRESHOLD - value) < 1e-6
        finally:
            _restore_env("CONFIDENCE_THRESHOLD", prev)

    @given(value=valid_path)
    @settings(max_examples=50)
    def test_embeddings_path_uses_env_value(self, value):
        """
        Requirement 8.2: When EMBEDDINGS_PATH env var is set to a valid path,
        the config uses that value.

        **Validates: Requirements 8.2**
        """
        prev = os.environ.get("EMBEDDINGS_PATH")
        try:
            os.environ["EMBEDDINGS_PATH"] = value
            config = reload_swu_config()
            assert config.EMBEDDINGS_PATH == value
        finally:
            _restore_env("EMBEDDINGS_PATH", prev)

    @given(value=valid_path)
    @settings(max_examples=50)
    def test_card_index_path_uses_env_value(self, value):
        """
        Requirement 8.3: When CARD_INDEX_PATH env var is set to a valid path,
        the config uses that value.

        **Validates: Requirements 8.3**
        """
        prev = os.environ.get("CARD_INDEX_PATH")
        try:
            os.environ["CARD_INDEX_PATH"] = value
            config = reload_swu_config()
            assert config.CARD_INDEX_PATH == value
        finally:
            _restore_env("CARD_INDEX_PATH", prev)

    @given(value=valid_positive_int)
    @settings(max_examples=50)
    def test_max_cards_per_frame_uses_env_value(self, value):
        """
        Requirement 8.4: When MAX_CARDS_PER_FRAME env var is set to a valid integer,
        the config uses that value.

        **Validates: Requirements 8.4**
        """
        prev = os.environ.get("MAX_CARDS_PER_FRAME")
        try:
            os.environ["MAX_CARDS_PER_FRAME"] = str(value)
            config = reload_swu_config()
            assert config.MAX_CARDS_PER_FRAME == value
        finally:
            _restore_env("MAX_CARDS_PER_FRAME", prev)

    @given(value=valid_positive_int)
    @settings(max_examples=50)
    def test_top_n_matches_uses_env_value(self, value):
        """
        Requirement 8.5: When TOP_N_MATCHES env var is set to a valid integer,
        the config uses that value.

        **Validates: Requirements 8.5**
        """
        prev = os.environ.get("TOP_N_MATCHES")
        try:
            os.environ["TOP_N_MATCHES"] = str(value)
            config = reload_swu_config()
            assert config.TOP_N_MATCHES == value
        finally:
            _restore_env("TOP_N_MATCHES", prev)

    @given(value=valid_url)
    @settings(max_examples=50)
    def test_swuapi_base_url_uses_env_value(self, value):
        """
        Requirement 8.6: When SWUAPI_BASE_URL env var is set to a valid URL,
        the config uses that value.

        **Validates: Requirements 8.6**
        """
        prev = os.environ.get("SWUAPI_BASE_URL")
        try:
            os.environ["SWUAPI_BASE_URL"] = value
            config = reload_swu_config()
            assert config.SWUAPI_BASE_URL == value
        finally:
            _restore_env("SWUAPI_BASE_URL", prev)
