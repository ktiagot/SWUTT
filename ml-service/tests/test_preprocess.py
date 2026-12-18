"""Tests for card crop normalization (preprocess.py)."""

import numpy as np
import pytest

from preprocess import (
    CANONICAL_HEIGHT,
    CANONICAL_WIDTH,
    _order_quad_points,
    find_card_quad,
    normalize_card_crop,
    warp_card,
    warp_detected_quad,
)


def _card_on_dark(h=200, w=160, top=20, bottom=180, left=30, right=130):
    """A bright card-shaped rectangle on a dark background."""
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[top:bottom, left:right] = 255
    return img


class TestOrderQuadPoints:
    def test_orders_corners_clockwise_from_top_left(self):
        pts = np.array([[90, 100], [10, 10], [10, 100], [90, 10]], dtype=np.float32)
        ordered = _order_quad_points(pts)
        assert ordered.tolist() == [[10, 10], [90, 10], [90, 100], [10, 100]]


class TestFindCardQuad:
    def test_finds_rectangle(self):
        quad = find_card_quad(_card_on_dark())
        assert quad is not None
        assert quad.shape == (4, 2)

    @pytest.mark.parametrize(
        "image",
        [
            None,
            np.zeros((0, 0, 3), dtype=np.uint8),
            np.zeros((10, 10, 3), dtype=np.uint8),  # too small
            np.zeros((200, 160, 3), dtype=np.uint8),  # blank, no contour
        ],
    )
    def test_returns_none_when_no_card(self, image):
        assert find_card_quad(image) is None

    def test_ignores_tiny_rectangles(self):
        img = np.zeros((400, 400, 3), dtype=np.uint8)
        img[10:30, 10:25] = 255  # far below the minimum area ratio
        assert find_card_quad(img) is None


class TestWarpCard:
    def test_output_has_canonical_size(self):
        img = _card_on_dark()
        quad = find_card_quad(img)
        warped = warp_card(img, quad)
        assert warped.shape == (CANONICAL_HEIGHT, CANONICAL_WIDTH, 3)


class TestNormalizeCardCrop:
    def test_detected_card_is_warped_to_canonical_portrait(self):
        out = normalize_card_crop(_card_on_dark())
        assert out.shape == (CANONICAL_HEIGHT, CANONICAL_WIDTH, 3)

    def test_landscape_card_keeps_landscape_orientation(self):
        img = np.zeros((200, 260, 3), dtype=np.uint8)
        img[40:160, 30:200] = 255  # 170 x 120, a sideways card
        out = normalize_card_crop(img)
        assert out.shape == (CANONICAL_WIDTH, CANONICAL_HEIGHT, 3)

    def test_without_contour_crop_is_returned_unchanged(self):
        blank = np.zeros((100, 200, 3), dtype=np.uint8)
        assert normalize_card_crop(blank) is blank

    @pytest.mark.parametrize("bad", [None, np.zeros((0, 0, 3), dtype=np.uint8)])
    def test_invalid_input_is_returned_untouched(self, bad):
        assert normalize_card_crop(bad) is bad


class TestWarpDetectedQuad:
    def test_accepts_points_in_any_order(self):
        img = _card_on_dark()
        pts = [[130, 180], [30, 20], [130, 20], [30, 180]]  # shuffled corners
        out = warp_detected_quad(img, pts)
        assert out.shape == (CANONICAL_HEIGHT, CANONICAL_WIDTH, 3)
        assert out.mean() > 200  # the white card fills the output
