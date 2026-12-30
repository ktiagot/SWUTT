"""ml-service configuration. Every value can be overridden by an environment variable."""

import os
from pathlib import Path


def _env_bool(name: str, default: str) -> bool:
    return os.environ.get(name, default).lower() == "true"


# --- Paths: card index (built by scripts/update_card_index.py) ---
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
IMAGES_DIR = DATA_DIR / "card_images"

EMBEDDINGS_PATH = os.environ.get("EMBEDDINGS_PATH", str(DATA_DIR / "embeddings.npy"))
CARD_INDEX_PATH = os.environ.get("CARD_INDEX_PATH", str(DATA_DIR / "card_index.json"))
CATALOG_PATH = os.environ.get("CATALOG_PATH", str(DATA_DIR / "card_catalog.json"))

# Companion index of reference cards degraded like a webcam sees them. Off by
# default: on real frames the degraded references all look alike and pull
# look-alike cards (same frame colour) ahead of the right one.
LOWRES_EMBEDDINGS_PATH = os.environ.get("LOWRES_EMBEDDINGS_PATH", str(DATA_DIR / "embeddings_lowres.npy"))
USE_LOWRES_INDEX = _env_bool("USE_LOWRES_INDEX", "false")

# Printings never returned (catalog "variant"), comma separated. Serialized
# Prestige looks the same as Standard Prestige and kept winning over it.
EXCLUDED_VARIANTS = frozenset(
    v.strip() for v in os.environ.get("EXCLUDED_VARIANTS", "Serialized Prestige").split(",") if v.strip()
)

# A foil printing has the same art as its plain twin plus the foil sheen; the
# history should show the plain one. Foils are skipped only when the same card
# has the twin, so foil-only promos (Weekly Play, GG bases) are still found.
SKIP_FOIL_WITH_PLAIN = _env_bool("SKIP_FOIL_WITH_PLAIN", "true")
FOIL_TWINS = {
    "Standard Foil": "Standard",
    "Hyperspace Foil": "Hyperspace",
    "Foil Prestige": "Standard Prestige",
    "Weekly Play Foil": "Weekly Play",
}

# Companion index of the artwork region only (scripts/build_art_index.py).
# Score = (1 - ART_WEIGHT) * whole card + ART_WEIGHT * artwork. Off by default:
# on real frames it helped some cards and hurt others; SIFT verification
# separates look-alikes better.
ART_EMBEDDINGS_PATH = os.environ.get("ART_EMBEDDINGS_PATH", str(DATA_DIR / "embeddings_art.npy"))
ART_WEIGHT = float(os.environ.get("ART_WEIGHT", "0"))

# --- Classification ---
CLIP_MODEL_NAME = os.environ.get("CLIP_MODEL_NAME", "ViT-B-32")
CLIP_PRETRAINED = os.environ.get("CLIP_PRETRAINED", "openai")
EMBEDDING_DIM = {"ViT-B-32": 512, "ViT-L-14": 768}.get(CLIP_MODEL_NAME, 512)
DEVICE = os.environ.get("DEVICE", "cpu")
CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.75"))
TOP_N_MATCHES = int(os.environ.get("TOP_N_MATCHES", "5"))
# Compare each crop in all 4 orientations (cards can face any direction).
CLASSIFY_ROTATIONS = _env_bool("CLASSIFY_ROTATIONS", "true")
# Geometric verification (SIFT + homography) of the top CLIP candidates.
VERIFY_ENABLED = _env_bool("VERIFY_ENABLED", "true")
VERIFY_CANDIDATES = int(os.environ.get("VERIFY_CANDIDATES", "40"))
# When none of the top VERIFY_CANDIDATES is confirmed, keep checking CLIP's
# ranking up to this many cards. A blurry webcam crop can push the right card
# far down CLIP's list while SIFT still recognises it. 0 = off.
VERIFY_EXTENDED = int(os.environ.get("VERIFY_EXTENDED", "250"))
# Time budget (seconds, whole verification) after which the extended stage stops.
VERIFY_EXTENDED_BUDGET_S = float(os.environ.get("VERIFY_EXTENDED_BUDGET_S", "3.0"))
# A click whose best match SIFT did not confirm is reported only above this
# CLIP confidence; below it the card is "not recognised" and the player clicks
# again (measured on webcam-like crops: unconfirmed answers in 0.70-0.80 were
# wrong 39 times out of 40). 0 = always report CLIP's best guess.
UNVERIFIED_MIN_CONFIDENCE = float(os.environ.get("UNVERIFIED_MIN_CONFIDENCE", "0.85"))
# When nothing is confirmed, rank again with the crop's contrast stretched
# (washed-out exposure, foil glare) and verify that ranking too.
EXPOSURE_RETRY = _env_bool("EXPOSURE_RETRY", "true")

# --- Finding the card ---
# FastSAM segmentation of the card under the click.
SEGMENTER_ENABLED = _env_bool("SEGMENTER_ENABLED", "true")
FASTSAM_WEIGHTS = os.environ.get("FASTSAM_WEIGHTS", str(BASE_DIR / "models" / "FastSAM-s.pt"))
FASTSAM_IMGSZ = int(os.environ.get("FASTSAM_IMGSZ", "640"))
# Card short/long side ratio accepted for contour outlines (either orientation).
CARD_ASPECT_RATIO_MIN = float(os.environ.get("CARD_ASPECT_RATIO_MIN", "0.55"))
CARD_ASPECT_RATIO_MAX = float(os.environ.get("CARD_ASPECT_RATIO_MAX", "0.80"))
# Minimum area (fraction of the frame) for a contour to count as a card.
MIN_CARD_FRAME_AREA_RATIO = float(os.environ.get("MIN_CARD_FRAME_AREA_RATIO", "0.004"))
MAX_CARDS_PER_FRAME = int(os.environ.get("MAX_CARDS_PER_FRAME", "10"))
# Window sizes (fraction of frame height) tried around the click when the
# segmenter is off and no outline is found.
MULTI_SCALE_RATIOS = [
    float(v) for v in os.environ.get("MULTI_SCALE_RATIOS", "0.12,0.18,0.25,0.35,0.5,0.7").split(",") if v.strip()
]

# --- Card data source (scripts/) ---
SWUAPI_BASE_URL = os.environ.get("SWUAPI_BASE_URL", "https://www.swuapi.com/cards")

# --- API ---
API_HOST = os.environ.get("API_HOST", "0.0.0.0")
# 5050 everywhere (5000 is often taken on dev machines, e.g. macOS AirPlay).
API_PORT = int(os.environ.get("API_PORT", "5050"))
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:4200").split(",") if o.strip()]
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
# Save frame, crops and scores of every /classify click here. Empty = off.
DEBUG_DUMP_DIR = os.environ.get("DEBUG_DUMP_DIR", "").strip()

# --- Load (see load_control.py) ---
# Recognition processes. Each loads every model (~1.2 GB, growing toward ~2.5 GB with
# the SIFT cache) and runs one click at a time, so keep it <= vCPUs and give the
# container memory for all of them. 1 = the current single process.
ML_WORKERS = max(1, int(os.environ.get("ML_WORKERS", "1")))
# Clicks one process accepts at once (running + waiting); more are answered "busy" (503).
ML_MAX_PENDING = max(1, int(os.environ.get("ML_MAX_PENDING", "6")))
# Seconds the client is told to wait before retrying after "busy".
ML_BUSY_RETRY_S = max(1, int(os.environ.get("ML_BUSY_RETRY_S", "3")))
# Torch/OpenCV threads per process. 0 = library default, except with several
# workers, where it becomes CPUs // workers so the processes do not fight for cores.
ML_THREADS = max(0, int(os.environ.get("ML_THREADS", "0")))


def get_config() -> dict:
    """Effective configuration, reported by /health."""
    return {
        "embeddings_path": EMBEDDINGS_PATH,
        "card_index_path": CARD_INDEX_PATH,
        "catalog_path": CATALOG_PATH,
        "clip_model_name": CLIP_MODEL_NAME,
        "clip_pretrained": CLIP_PRETRAINED,
        "embedding_dim": EMBEDDING_DIM,
        "device": DEVICE,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "top_n_matches": TOP_N_MATCHES,
        "classify_rotations": CLASSIFY_ROTATIONS,
        "verify_enabled": VERIFY_ENABLED,
        "verify_candidates": VERIFY_CANDIDATES,
        "verify_extended": VERIFY_EXTENDED,
        "verify_extended_budget_s": VERIFY_EXTENDED_BUDGET_S,
        "unverified_min_confidence": UNVERIFIED_MIN_CONFIDENCE,
        "exposure_retry": EXPOSURE_RETRY,
        "segmenter_enabled": SEGMENTER_ENABLED,
        "ml_workers": ML_WORKERS,
        "ml_max_pending": ML_MAX_PENDING,
        "fastsam_imgsz": FASTSAM_IMGSZ,
        "card_aspect_ratio_min": CARD_ASPECT_RATIO_MIN,
        "card_aspect_ratio_max": CARD_ASPECT_RATIO_MAX,
        "min_card_frame_area_ratio": MIN_CARD_FRAME_AREA_RATIO,
        "max_cards_per_frame": MAX_CARDS_PER_FRAME,
        "multi_scale_ratios": MULTI_SCALE_RATIOS,
        "swuapi_base_url": SWUAPI_BASE_URL,
    }
