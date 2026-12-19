"""Geometric verification of CLIP candidates (SIFT + RANSAC homography).

CLIP ranks the whole index by overall look, which a webcam (washed-out
exposure, blur, colour cast) can fool: cards with the same frame colour end up
close. Local features are matched between the crop and each candidate image,
and the number of matches consistent with one homography (a flat card seen in
perspective) is counted. The right printing typically gets 100+ inliers, a
wrong card well under 30, regardless of exposure or colour.
"""

from __future__ import annotations

import logging
import os
import threading
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

LONG_SIDE = 400  # images are resized to this long side before SIFT
N_FEATURES = 800
RATIO = 0.8  # Lowe ratio test
RANSAC_PX = 6.0
# Inliers above which a candidate is accepted and the scan stops early.
ACCEPT_INLIERS = 60
# Inliers needed to override the CLIP order at all.
MIN_INLIERS = 30
# Candidates checked in parallel per batch.
BATCH = 8


class CardVerifier:
    def __init__(self, image_path: Callable[[str], Path], cache_size: int = 4000):
        self._path = image_path
        cv2.SIFT_create(nfeatures=N_FEATURES)  # fail early if SIFT is unavailable
        self._local = threading.local()  # one SIFT/CLAHE/matcher per thread
        self._cache: OrderedDict[str, tuple] = OrderedDict()
        self._cache_size = cache_size
        self._lock = threading.Lock()
        workers = max(1, min(BATCH, (os.cpu_count() or 2) - 1))
        self._pool = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None

    def _tools(self):
        t = self._local
        if not hasattr(t, "sift"):
            t.sift = cv2.SIFT_create(nfeatures=N_FEATURES)
            t.clahe = cv2.createCLAHE(2.0, (8, 8))
            t.matcher = cv2.BFMatcher(cv2.NORM_L2)
        return t

    def _features(self, bgr: np.ndarray):
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
        h, w = g.shape[:2]
        s = LONG_SIDE / max(h, w)
        g = cv2.resize(
            g, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC
        )
        # CLAHE evens out exposure/glare differences between webcam and scan.
        t = self._tools()
        return t.sift.detectAndCompute(t.clahe.apply(g), None)

    @staticmethod
    def _compact(feats):
        """(points N x 2 float32, descriptors uint8) - about 4x smaller to cache.

        OpenCV's SIFT descriptors are float32 holding integers in 0..255, so
        uint8 storage is lossless.
        """
        kps, desc = feats
        pts = np.float32([k.pt for k in kps]).reshape(-1, 2)
        return pts, (None if desc is None else np.clip(desc, 0, 255).astype(np.uint8))

    def _reference(self, card_id: str):
        with self._lock:
            if card_id in self._cache:
                self._cache.move_to_end(card_id)
                return self._cache[card_id]
        img = cv2.imread(str(self._path(card_id)), cv2.IMREAD_COLOR)
        feats = self._compact(self._features(img)) if img is not None else (np.zeros((0, 2), np.float32), None)
        with self._lock:
            self._cache[card_id] = feats
            if len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return feats

    def inliers(self, query, card_id: str) -> int:
        """Matches between ``query`` (from _features) and a reference consistent with one homography."""
        kq, dq = query
        pq = kq if isinstance(kq, np.ndarray) else np.float32([k.pt for k in kq]).reshape(-1, 2)
        pr, dr = self._reference(card_id)
        if dq is None or dr is None or len(pq) < 8 or len(pr) < 8:
            return 0
        good = [
            p[0]
            for p in self._tools().matcher.knnMatch(np.float32(dq), np.float32(dr), k=2)
            if len(p) == 2 and p[0].distance < RATIO * p[1].distance
        ]
        if len(good) < 8:
            return 0
        src = pq[[m.queryIdx for m in good]]
        dst = pr[[m.trainIdx for m in good]]
        _, mask = cv2.findHomography(src, dst, cv2.RANSAC, RANSAC_PX)
        return int(mask.sum()) if mask is not None else 0

    def verify(self, crop: np.ndarray, card_ids: list[str]) -> list[tuple[str, int]]:
        """Inliers per candidate, in the given order. Stops after a clear match.

        Candidates are checked in parallel batches (OpenCV releases the GIL),
        in order, stopping after the batch that contains a clear match.
        """
        if crop is None or crop.size == 0 or min(crop.shape[:2]) < 32:
            return []
        query = self._compact(self._features(crop))
        out = []
        for start in range(0, len(card_ids), BATCH):
            batch = card_ids[start : start + BATCH]
            if self._pool is None or len(batch) == 1:
                scores = [self.inliers(query, cid) for cid in batch]
            else:
                scores = list(self._pool.map(lambda cid: self.inliers(query, cid), batch))
            for cid, n in zip(batch, scores, strict=True):
                out.append((cid, n))
                if n >= ACCEPT_INLIERS:
                    return out
        return out


def load_verifier(images_dir) -> CardVerifier | None:
    try:
        return CardVerifier(lambda cid: Path(images_dir) / f"{cid}.jpg")
    except Exception as e:  # pragma: no cover - cv2 without SIFT
        logger.warning("Card verifier unavailable: %s", e)
        return None
