"""
SWU Card Classification using Embedding Similarity.

This module provides card classification functionality for Star Wars Unlimited cards
using an embedding-similarity pipeline. CLIP (via open_clip_torch) is used as a feature
extractor and cosine similarity against pre-computed embeddings identifies cards.
"""

import json
import logging
import time
from collections.abc import Callable

import numpy as np
import open_clip
import torch
from PIL import Image

from preprocess import stretch_contrast
from swu_config import (
    ART_EMBEDDINGS_PATH,
    ART_WEIGHT,
    CATALOG_PATH,
    CLASSIFY_ROTATIONS,
    CLIP_MODEL_NAME,
    CLIP_PRETRAINED,
    CONFIDENCE_THRESHOLD,
    EMBEDDING_DIM,
    EXCLUDED_VARIANTS,
    EXPOSURE_RETRY,
    FOIL_TWINS,
    LOWRES_EMBEDDINGS_PATH,
    SKIP_FOIL_WITH_PLAIN,
    USE_LOWRES_INDEX,
    VERIFY_CANDIDATES,
    VERIFY_EXTENDED,
    VERIFY_EXTENDED_BUDGET_S,
)

logger = logging.getLogger(__name__)

# Confidence reported for a card confirmed by geometric verification.
VERIFIED_CONFIDENCE = 0.90


class EmbeddingStore:
    """In-memory store for pre-computed card embeddings."""

    SUPPORTED_DIMS = {512, 768, 1280}

    def __init__(self, embeddings_path: str, card_index_path: str):
        """
        Load pre-computed embeddings and card index into memory.

        Args:
            embeddings_path: Path to the .npy file containing the embedding matrix.
            card_index_path: Path to the JSON file mapping row indices to card IDs.
        """
        self.embeddings: np.ndarray | None = None
        self.card_ids: list[str] = []
        self._load(embeddings_path, card_index_path)

    def _load(self, embeddings_path: str, card_index_path: str) -> None:
        """
        Load and validate embedding matrix.

        Validates:
        - Matrix must be 2D
        - Column count must be in SUPPORTED_DIMS
        - Row count must equal len(card_index)

        On any validation failure, logs error, sets is_available to False
        and num_cards to 0.
        """
        try:
            self.embeddings = np.load(embeddings_path)
        except FileNotFoundError:
            logger.error(
                "Embedding file not found at %s. Classifier will be unavailable.",
                embeddings_path,
            )
            self.embeddings = None
            self.card_ids = []
            return
        except Exception as e:
            logger.error("Failed to load embeddings from %s: %s", embeddings_path, e)
            self.embeddings = None
            self.card_ids = []
            return

        try:
            with open(card_index_path) as f:
                self.card_ids = json.load(f)
        except FileNotFoundError:
            logger.error(
                "Card index file not found at %s. Classifier will be unavailable.",
                card_index_path,
            )
            self.embeddings = None
            self.card_ids = []
            return
        except Exception as e:
            logger.error("Failed to load card index from %s: %s", card_index_path, e)
            self.embeddings = None
            self.card_ids = []
            return

        # Validate matrix is 2D
        if self.embeddings.ndim != 2:
            logger.error(
                "Embedding matrix must be 2D, got %dD. Classifier will be unavailable.",
                self.embeddings.ndim,
            )
            self.embeddings = None
            self.card_ids = []
            return

        # Validate column count is a supported embedding dimension
        dim = self.embeddings.shape[1]
        if dim not in self.SUPPORTED_DIMS:
            logger.error(
                "Unsupported embedding dimension %d. Supported dimensions: %s. Classifier will be unavailable.",
                dim,
                sorted(self.SUPPORTED_DIMS),
            )
            self.embeddings = None
            self.card_ids = []
            return

        # Validate row count matches card index length
        if self.embeddings.shape[0] != len(self.card_ids):
            logger.error(
                "Embedding matrix row count (%d) does not match card index length (%d). "
                "Classifier will be unavailable.",
                self.embeddings.shape[0],
                len(self.card_ids),
            )
            self.embeddings = None
            self.card_ids = []

    def load_companion(self, path: str | None) -> np.ndarray | None:
        """Load an optional companion matrix row-aligned with this store.

        Returns None (and logs) if missing or not aligned; the store keeps working.
        """
        if not path or self.embeddings is None:
            return None
        try:
            companion = np.load(path)
        except FileNotFoundError:
            return None
        except Exception as e:
            logger.warning("Could not load companion embeddings %s: %s", path, e)
            return None
        if companion.shape != self.embeddings.shape:
            logger.warning(
                "Companion embeddings %s ignored: shape %s does not match index %s "
                "(regenerate with scripts/build_lowres_index.py).",
                path,
                companion.shape,
                self.embeddings.shape,
            )
            return None
        logger.info("Loaded companion embeddings %s %s", path, companion.shape)
        return companion.astype(np.float32, copy=False)

    @property
    def embedding_dim(self) -> int:
        """Return the detected embedding dimension from loaded matrix."""
        if self.embeddings is not None:
            return self.embeddings.shape[1]
        return 0

    def validate_query_dim(self, query: np.ndarray) -> bool:
        """Check that query vector matches stored embedding dimension."""
        return query.shape[0] == self.embedding_dim

    @property
    def num_cards(self) -> int:
        """Return the number of cards in the store."""
        return len(self.card_ids)

    @property
    def is_available(self) -> bool:
        """Check if the store has been loaded successfully and is ready for queries."""
        return self.embeddings is not None and len(self.card_ids) > 0


class CardCatalog:
    """Card metadata keyed by card id (one entry per printing/variant).

    Loaded from data/card_catalog.json (written by scripts/update_card_index.py).
    Used to attach name/set/number to matches and to group printings of the same
    card (Standard, Hyperspace, Prestige, foils...) under one canonical id.
    Missing or unreadable catalog -> empty catalog (ids are returned without metadata).
    """

    def __init__(self, path: str | None = None):
        self.cards: dict[str, dict] = {}
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.cards = data
            logger.info("Loaded card catalog with %d entries", len(self.cards))
        except FileNotFoundError:
            logger.warning("Card catalog not found at %s; matches will have no metadata.", path)
        except Exception as e:
            logger.warning("Failed to load card catalog from %s: %s", path, e)

    def get(self, card_id: str) -> dict:
        return self.cards.get(card_id, {})

    def canonical_id(self, card_id: str) -> str:
        """All printings of a card share the id of the base printing."""
        return self.cards.get(card_id, {}).get("canonical_id") or card_id


def _interleave(a: list, b: list, per_b: int = 2) -> list:
    """``per_b`` items of a, then one of b, repeated; then the rest of the longer list."""
    out, i, j = [], 0, 0
    while i < len(a) or j < len(b):
        out.extend(a[i : i + per_b])
        i += per_b
        if j < len(b):
            out.append(b[j])
            j += 1
    return out


class SWUCardClassifier:
    """Classify card images via CLIP embedding cosine similarity."""

    def __init__(
        self,
        embedding_store: EmbeddingStore,
        device: str = "cpu",
        catalog: CardCatalog | None = None,
    ):
        """
        Initialize classifier with CLIP model and embedding store.

        Loads the CLIP model specified by CLIP_MODEL_NAME config.
        Sets self._available = False if model fails to load or if
        a dimension mismatch is detected between the model and store.

        Args:
            embedding_store: Pre-loaded EmbeddingStore with card embeddings.
            device: Torch device string ('cpu' or 'cuda').
        """
        self.store = embedding_store
        self.device = device
        self.catalog = catalog if catalog is not None else CardCatalog(CATALOG_PATH)
        self.lowres_embeddings = (
            embedding_store.load_companion(LOWRES_EMBEDDINGS_PATH)
            if USE_LOWRES_INDEX and hasattr(embedding_store, "load_companion")
            else None
        )
        self.art_embeddings = (
            embedding_store.load_companion(ART_EMBEDDINGS_PATH)
            if ART_WEIGHT > 0 and hasattr(embedding_store, "load_companion")
            else None
        )
        # Optional card_verifier.CardVerifier (set by the API at startup).
        self.verifier = None
        self._available = True
        self.model, self.preprocess = self._load_clip_model()

        # Check for dimension mismatch between CLIP model and embedding store
        if self._available and self.store.is_available:
            store_dim = self.store.embedding_dim
            if store_dim != EMBEDDING_DIM:
                logger.error(
                    "Dimension mismatch: CLIP model expects %d-dim embeddings "
                    "(CLIP_MODEL_NAME=%s) but embedding store has %d-dim vectors. "
                    "Regenerate embeddings or update CLIP_MODEL_NAME. "
                    "Classifier will be unavailable.",
                    EMBEDDING_DIM,
                    CLIP_MODEL_NAME,
                    store_dim,
                )
                self._available = False

    @property
    def is_available(self) -> bool:
        """Whether the classifier is ready to process images.

        Returns False if:
        - The CLIP model failed to load
        - The embedding store is unavailable
        - A dimension mismatch was detected between model and store
        """
        return self._available and self.store.is_available

    def _load_clip_model(self) -> tuple:
        """
        Load CLIP model via open_clip.create_model_and_transforms().

        Returns:
            (model, preprocess_transform) tuple.
            Sets self._available = False on failure.
        """
        try:
            model, _, preprocess = open_clip.create_model_and_transforms(
                model_name=CLIP_MODEL_NAME,
                pretrained=CLIP_PRETRAINED,
                device=self.device,
            )
            model.eval()
            logger.info(
                "CLIP model loaded: %s (pretrained=%s) on %s",
                CLIP_MODEL_NAME,
                CLIP_PRETRAINED,
                self.device,
            )
            return model, preprocess
        except Exception as e:
            logger.error(
                "Failed to load CLIP model '%s' (pretrained=%s): %s. Classifier will be unavailable.",
                CLIP_MODEL_NAME,
                CLIP_PRETRAINED,
                e,
            )
            self._available = False
            return None, None

    def compute_embedding(self, image: np.ndarray, bgr: bool = False) -> np.ndarray:
        """
        Extract an embedding from a single image using the CLIP vision encoder.

        Args:
            image: Input image as a NumPy array (H, W, C).
            bgr: True if the array is in OpenCV BGR order (converted to RGB).

        Returns:
            Unit-normalized embedding vector of the configured dimension.
            Returns zero vector if image is None, empty, or too small (< 10px
            in either dimension).

        Raises:
            ValueError: If the computed embedding dimension does not match
                the embedding store's dimension.
        """
        # Guard: return zero vector for invalid inputs
        if image is None:
            return np.zeros(self.store.embedding_dim or EMBEDDING_DIM, dtype=np.float32)

        if not isinstance(image, np.ndarray) or image.size == 0:
            return np.zeros(self.store.embedding_dim or EMBEDDING_DIM, dtype=np.float32)

        if image.ndim < 2 or image.shape[0] < 10 or image.shape[1] < 10:
            return np.zeros(self.store.embedding_dim or EMBEDDING_DIM, dtype=np.float32)

        # OpenCV frames are BGR; CLIP and the reference embeddings expect RGB.
        if bgr and image.ndim == 3 and image.shape[2] >= 3:
            image = np.ascontiguousarray(image[:, :, 2::-1])

        # Convert numpy array to PIL Image for CLIP transforms
        pil_image = Image.fromarray(image)
        if pil_image.mode != "RGB":
            pil_image = pil_image.convert("RGB")

        # Apply CLIP preprocessing and add batch dimension
        tensor = self.preprocess(pil_image).unsqueeze(0).to(self.device)

        # Extract features (no gradient needed for inference)
        with torch.no_grad():
            features = self.model.encode_image(tensor)

        # Convert to numpy and flatten
        embedding = features.cpu().numpy().flatten().astype(np.float32)

        # L2-normalize to unit vector
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        # Validate query dimension matches store before returning
        if self.store.is_available and not self.store.validate_query_dim(embedding):
            raise ValueError(
                f"Embedding dimension mismatch: query has {embedding.shape[0]} dims, "
                f"store expects {self.store.embedding_dim} dims."
            )

        return embedding

    def embed_batch(self, images: list[np.ndarray], bgr: bool = True) -> np.ndarray:
        """Embed several crops in a single CLIP forward pass.

        Equivalent to stacking compute_embedding() for each image, but much
        faster on CPU. Invalid/tiny images get a zero vector.
        """
        dim = self.store.embedding_dim or EMBEDDING_DIM
        out = np.zeros((len(images), dim), dtype=np.float32)
        tensors, rows = [], []
        for i, image in enumerate(images):
            if not isinstance(image, np.ndarray) or image.ndim < 2 or image.shape[0] < 10 or image.shape[1] < 10:
                continue
            if bgr and image.ndim == 3 and image.shape[2] >= 3:
                image = np.ascontiguousarray(image[:, :, 2::-1])
            pil_image = Image.fromarray(image)
            if pil_image.mode != "RGB":
                pil_image = pil_image.convert("RGB")
            tensors.append(self.preprocess(pil_image))
            rows.append(i)
        if not tensors:
            return out
        with torch.no_grad():
            features = self.model.encode_image(torch.stack(tensors).to(self.device))
        feats = features.cpu().numpy().astype(np.float32)
        feats /= np.maximum(np.linalg.norm(feats, axis=1, keepdims=True), 1e-8)
        out[rows] = feats
        return out

    def _embed_views(self, views: list[np.ndarray]) -> np.ndarray:
        # Tests (and callers) may patch compute_embedding on the instance; honour
        # that so behaviour stays observable. Otherwise use the batched path.
        if "compute_embedding" in self.__dict__ or len(views) == 1:
            return np.stack([self.compute_embedding(view, bgr=True) for view in views])
        return self.embed_batch(views, bgr=True)

    def _verify(
        self,
        image: np.ndarray,
        similarities: np.ndarray,
        order: np.ndarray,
        extra_order: Callable[[], np.ndarray | None] | None = None,
    ):
        """Re-rank the top CLIP candidates by geometric verification.

        For each candidate card, its best-scoring printing and its base
        printing are matched (printings can have different art). A clear
        winner (enough inliers, well ahead of the runner-up card) is moved to
        the top. Returns (order, {index: inliers} of the winner).

        Stage 1: CLIP's top VERIFY_CANDIDATES. Stage 2, only when stage 1
        confirms nothing and under VERIFY_EXTENDED_BUDGET_S: the rest of CLIP's
        top VERIFY_EXTENDED (a blurry crop pushes the right card down while
        SIFT still recognises it), interleaved with ``extra_order()`` - CLIP's
        ranking of the contrast-stretched crop (washed-out / foil crops).
        """
        index_of = getattr(self, "_index_of", None)
        if index_of is None:
            index_of = self._index_of = {cid: i for i, cid in enumerate(self.store.card_ids)}

        candidates = self._verify_candidates(order, max(VERIFY_CANDIDATES, VERIFY_EXTENDED), index_of)
        stage1 = [cid for cid, card_rank in candidates if card_rank <= VERIFY_CANDIDATES]
        scores: list[tuple[str, int]] = []
        started = time.monotonic()

        def check(chunk: list[str]):
            nonlocal scores
            scores += self.verifier.verify(image, chunk)
            winner = self._verified_winner(scores)
            if winner is None:
                return None
            cid, inliers, runner_up = winner
            win = index_of[cid]
            logger.info("Verified %s with %d inliers (runner-up %d, checked %d)", cid, inliers, runner_up, len(scores))
            return np.concatenate([[win], order[order != win]]), {win: inliers}

        try:
            found = check(stage1)
            if found is not None:
                return found
            rest = [cid for cid, card_rank in candidates if card_rank > VERIFY_CANDIDATES]
            alt = extra_order() if extra_order is not None else None
            if alt is not None:
                alt_ids = [cid for cid, _ in self._verify_candidates(alt, VERIFY_EXTENDED, index_of)]
                rest = _interleave(alt_ids, rest)
            checked = set(stage1)
            rest = [cid for cid in rest if not (cid in checked or checked.add(cid))]
            # In chunks under a time budget: on a small CPU with a cold
            # reference cache, a few hundred cards can take many seconds.
            for i in range(0, len(rest), 32):
                if time.monotonic() - started > VERIFY_EXTENDED_BUDGET_S:
                    logger.info("Extended verification stopped by time budget after %d candidates", len(scores))
                    break
                found = check(rest[i : i + 32])
                if found is not None:
                    return found
        except Exception as e:  # pragma: no cover - defensive
            logger.warning("Verification failed: %s", e)
        return order, {}

    def _verify_candidates(self, order: np.ndarray, limit: int, index_of: dict) -> list[tuple[str, int]]:
        """(image id, card rank) for the best printing of CLIP's top ``limit`` cards.

        Each card's base printing is added too (printings can have different art).
        """
        candidates, seen = [], set()
        for idx in order:
            cid = self.store.card_ids[idx]
            canonical = self.catalog.canonical_id(cid)
            if canonical in seen:
                continue
            seen.add(canonical)
            candidates.append((cid, len(seen)))
            if canonical != cid and canonical in index_of:
                candidates.append((canonical, len(seen)))
            if len(seen) >= limit:
                break
        return candidates

    def _verified_winner(self, scores: list[tuple[str, int]]) -> tuple[str, int, int] | None:
        """(image id, inliers, runner-up inliers) of a clear winner, or None.

        Clear = at least MIN_INLIERS and 1.5x the best other card.
        """
        from card_verifier import MIN_INLIERS

        best_per_card: dict[str, tuple[str, int]] = {}
        for cid, n in scores:
            canonical = self.catalog.canonical_id(cid)
            if n > best_per_card.get(canonical, (None, -1))[1]:
                best_per_card[canonical] = (cid, n)
        ranked = sorted(best_per_card.values(), key=lambda t: -t[1])
        if not ranked or ranked[0][1] < MIN_INLIERS:
            return None
        runner_up = ranked[1][1] if len(ranked) > 1 else 0
        if ranked[0][1] < 1.5 * runner_up:
            return None
        return ranked[0][0], ranked[0][1], runner_up

    @staticmethod
    def _rotations(image: np.ndarray) -> list[np.ndarray]:
        """The crop at 0/90/180/270 degrees.

        Cards on a table can face any direction (opponent's side, exhausted
        units turned sideways, landscape leaders/bases), so the query is
        compared in every orientation and the best one wins.
        """
        return [np.ascontiguousarray(np.rot90(image, k)) for k in range(4)]

    def _similarities(self, image: np.ndarray, use_rotations: bool) -> np.ndarray:
        """Best cosine similarity of the crop (over its orientations) with every indexed card. (N,)"""
        views = (
            self._rotations(image) if use_rotations and isinstance(image, np.ndarray) and image.ndim >= 2 else [image]
        )
        queries = self._embed_views(views)  # (R, D)

        # Cosine similarity per orientation, best orientation per card
        similarities = (self.store.embeddings @ queries.T).max(axis=1)  # (N,)
        lowres = getattr(self, "lowres_embeddings", None)
        if lowres is not None:
            # Also compare against references degraded like a webcam frame.
            similarities = np.maximum(similarities, (lowres @ queries.T).max(axis=1))
        art = getattr(self, "art_embeddings", None)
        if art is not None and len(views) > 0 and isinstance(views[0], np.ndarray):
            # Artwork window of each orientation vs the references' artwork:
            # separates cards that share the same frame.
            from card_regions import art_region

            art_queries = self._embed_views([art_region(v) for v in views])
            art_sims = (art @ art_queries.T).max(axis=1)
            similarities = (1.0 - ART_WEIGHT) * similarities + ART_WEIGHT * art_sims
        excluded = self._excluded_mask()
        if excluded is not None:
            similarities = np.where(excluded, -1.0, similarities)
        return similarities

    def _excluded_mask(self) -> np.ndarray | None:
        """Rows of printings never returned, or None.

        - Variants in EXCLUDED_VARIANTS (Serialized Prestige: the Standard Prestige
          art plus a "000/250" stamp, so it scored the same and often won).
        - With SKIP_FOIL_WITH_PLAIN, a foil printing when the same card also has
          the same art without the foil (FOIL_TWINS). Foil-only cards (many Weekly
          Play promos) stay, so no card disappears.
        The card itself is still found through its other printings.
        """
        if not hasattr(self, "_excluded"):
            self._excluded = None
            if not self.store.card_ids:
                return None
            variants_of: dict[str, set[str]] = {}
            for card in self.catalog.cards.values():
                canonical = card.get("canonical_id") or card.get("id")
                variants_of.setdefault(canonical, set()).add(card.get("variant", ""))

            def excluded(cid: str) -> bool:
                card = self.catalog.get(cid.removesuffix("_back"))
                variant = card.get("variant")
                if variant in EXCLUDED_VARIANTS:
                    return True
                twin = FOIL_TWINS.get(variant) if SKIP_FOIL_WITH_PLAIN else None
                canonical = card.get("canonical_id") or card.get("id")
                return twin is not None and twin in variants_of.get(canonical, set())

            mask = np.array([excluded(cid) for cid in self.store.card_ids])
            if mask.any() and not mask.all():
                self._excluded = mask
                logger.info(
                    "Ignoring %d printings (variants %s; foils with a plain twin: %s)",
                    int(mask.sum()),
                    sorted(EXCLUDED_VARIANTS),
                    SKIP_FOIL_WITH_PLAIN,
                )
        return self._excluded

    def classify(
        self,
        image: np.ndarray,
        top_n: int = 5,
        rotations: bool | None = None,
    ) -> list[dict]:
        """
        Identify a card crop by its artwork against the embedding store.

        The crop is embedded in each orientation (see _rotations); a card's
        score is its best cosine similarity over the orientations. Printings
        of the same card are grouped so the top-N are N different cards, each
        represented by its best-matching printing.

        Args:
            image: Card crop as a NumPy array (H, W, C), OpenCV BGR order.
            top_n: Number of distinct cards to return.
            rotations: Try all 4 orientations (default: CLASSIFY_ROTATIONS).

        Returns:
            List of dicts sorted by descending confidence:
                [{"card_id": str, "canonical_id": str, "confidence": float,
                  "rank": int, "meets_threshold": bool, "card_data": dict}, ...]
            Returns empty list if the classifier is unavailable.
        """
        if not self.is_available:
            logger.warning("Classifier is not available. Cannot classify.")
            return []

        use_rotations = CLASSIFY_ROTATIONS if rotations is None else rotations
        similarities = self._similarities(image, use_rotations)

        order = np.argsort(similarities)[::-1]
        verified = {}
        if getattr(self, "verifier", None) is not None and isinstance(image, np.ndarray):
            # Washed-out / foil crops push the right card far down CLIP's
            # ranking; the contrast-stretched ranking is computed only when
            # CLIP's top cards confirm nothing, so normal clicks pay nothing.
            def stretched_order() -> np.ndarray | None:
                if not EXPOSURE_RETRY or image.ndim != 3:
                    return None
                return np.argsort(self._similarities(stretch_contrast(image), use_rotations))[::-1]

            order, verified = self._verify(image, similarities, order, extra_order=stretched_order)

        results: list[dict] = []
        seen = set()
        for idx in order:
            card_id = self.store.card_ids[idx]
            canonical = self.catalog.canonical_id(card_id)
            if canonical in seen:
                continue
            seen.add(canonical)
            confidence = float(similarities[idx])
            if idx in verified and len(results) == 0:
                # Geometrically confirmed: the CLIP score understates it.
                confidence = max(confidence, VERIFIED_CONFIDENCE)
            results.append(
                {
                    # Back-side images ("<id>_back", leader unit side) report the real card.
                    "card_id": self.catalog.get(card_id).get("front_id") or card_id,
                    "canonical_id": canonical,
                    "confidence": confidence,
                    "rank": len(results) + 1,
                    "meets_threshold": confidence >= CONFIDENCE_THRESHOLD,
                    # Confirmed by SIFT feature matching (card_verifier)
                    "verified": idx in verified,
                    # Side that was on the table ("back" = leader unit side); card_data
                    # is that side's entry, so its front_image_url is the scanned image.
                    "side": self.catalog.get(card_id).get("side")
                    or ("back" if self.catalog.get(card_id).get("front_id") else "front"),
                    "card_data": dict(self.catalog.get(card_id)),
                }
            )
            if len(results) >= top_n:
                break

        return results
