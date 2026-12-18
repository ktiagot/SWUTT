import os
from pathlib import Path

# --- Paths ---
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
IMAGES_DIR = DATA_DIR / "card_images"

EMBEDDINGS_PATH = os.environ.get("EMBEDDINGS_PATH", str(DATA_DIR / "embeddings.npy"))
CARD_INDEX_PATH = os.environ.get("CARD_INDEX_PATH", str(DATA_DIR / "card_index.json"))
CATALOG_PATH = os.environ.get("CATALOG_PATH", str(DATA_DIR / "card_catalog.json"))
# Companion index of reference cards degraded like a webcam sees them (optional).
LOWRES_EMBEDDINGS_PATH = os.environ.get("LOWRES_EMBEDDINGS_PATH", str(DATA_DIR / "embeddings_lowres.npy"))
# Off by default: on real webcam frames the degraded references all look alike
# and pull look-alike cards (same frame colour) ahead of the right one.
USE_LOWRES_INDEX = os.environ.get("USE_LOWRES_INDEX", "false").lower() == "true"
# Companion index of the artwork region only. Cards with the
# same frame (cost, power, HP, text box) look alike as a whole; the artwork
# tells them apart. Score = (1 - ART_WEIGHT) * whole card + ART_WEIGHT * artwork.
ART_EMBEDDINGS_PATH = os.environ.get("ART_EMBEDDINGS_PATH", str(DATA_DIR / "embeddings_art.npy"))
# Off by default: on real frames it helped some cards and hurt others; the
# geometric verification below separates look-alikes better.
ART_WEIGHT = float(os.environ.get("ART_WEIGHT", "0"))
# Geometric verification (SIFT + homography) of the top CLIP candidates.
VERIFY_ENABLED = os.environ.get("VERIFY_ENABLED", "true").lower() == "true"
VERIFY_CANDIDATES = int(os.environ.get("VERIFY_CANDIDATES", "40"))

# --- Detection ---
CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.75"))
MAX_CARDS_PER_FRAME = int(os.environ.get("MAX_CARDS_PER_FRAME", "10"))
TOP_N_MATCHES = int(os.environ.get("TOP_N_MATCHES", "5"))
YOLO_CONFIDENCE = float(os.environ.get("YOLO_CONFIDENCE", "0.25"))
IOU_THRESHOLD = float(os.environ.get("IOU_THRESHOLD", "0.45"))

# --- Table (top-down camera) recognition ---
# Compare each crop in all 4 orientations (cards can face any direction on the mat).
CLASSIFY_ROTATIONS = os.environ.get("CLASSIFY_ROTATIONS", "true").lower() == "true"
# Crop sizes (fraction of frame height) tried around the click when no card
# outline is found. Small values fit a camera that sees the whole playmat.
MULTI_SCALE_RATIOS = [
    float(v) for v in os.environ.get("MULTI_SCALE_RATIOS", "0.12,0.18,0.25,0.35,0.5,0.7").split(",") if v.strip()
]
# Minimum area (fraction of the frame) for a contour to count as a card.
MIN_CARD_FRAME_AREA_RATIO = float(os.environ.get("MIN_CARD_FRAME_AREA_RATIO", "0.004"))

# --- Debug: when set, every /classify saves the frame, the candidate crops and
# their scores into this folder (one subfolder per click). Empty = off.
DEBUG_DUMP_DIR = os.environ.get("DEBUG_DUMP_DIR", "").strip()

# --- Card segmentation (FastSAM): find the card under the click ---
SEGMENTER_ENABLED = os.environ.get("SEGMENTER_ENABLED", "true").lower() == "true"
FASTSAM_WEIGHTS = os.environ.get("FASTSAM_WEIGHTS", str(BASE_DIR / "models" / "FastSAM-s.pt"))
FASTSAM_IMGSZ = int(os.environ.get("FASTSAM_IMGSZ", "640"))

# --- Aspect Ratio Heuristics ---
CARD_ASPECT_RATIO_MIN = float(os.environ.get("CARD_ASPECT_RATIO_MIN", "0.55"))
CARD_ASPECT_RATIO_MAX = float(os.environ.get("CARD_ASPECT_RATIO_MAX", "0.80"))

# --- CLIP Model Configuration ---
CLIP_MODEL_NAME = os.environ.get("CLIP_MODEL_NAME", "ViT-B-32")
CLIP_PRETRAINED = os.environ.get("CLIP_PRETRAINED", "openai")

# Derive embedding dimension from model name
_CLIP_DIM_MAP = {"ViT-B-32": 512, "ViT-L-14": 768}
EMBEDDING_DIM = _CLIP_DIM_MAP.get(CLIP_MODEL_NAME, 512)

# CLIP-specific preprocessing sizes
_CLIP_INPUT_SIZE_MAP = {"ViT-B-32": 224, "ViT-L-14": 336}
CLASSIFIER_INPUT_SIZE = _CLIP_INPUT_SIZE_MAP.get(CLIP_MODEL_NAME, 224)

# Legacy normalization constants (used by EfficientNet code paths until fully migrated)
NORMALIZE_MEAN = [0.485, 0.456, 0.406]
NORMALIZE_STD = [0.229, 0.224, 0.225]

DEVICE = os.environ.get("DEVICE", "cpu")

# --- CLI ---
SWUAPI_BASE_URL = os.environ.get("SWUAPI_BASE_URL", "https://www.swuapi.com/cards")

# --- OCR Configuration ---
# Off by default: with a top-down camera card titles are too small to read;
# recognition is done by artwork. Set OCR_ENABLED=true for close-up scanning.
OCR_ENABLED = os.environ.get("OCR_ENABLED", "false").lower() == "true"
OCR_TITLE_REGION_RATIO = float(os.environ.get("OCR_TITLE_REGION_RATIO", "0.20"))
OCR_MIN_CONFIDENCE = float(os.environ.get("OCR_MIN_CONFIDENCE", "0.30"))
OCR_LANGUAGES = os.environ.get("OCR_LANGUAGES", "en").split(",")
OCR_GPU = os.environ.get("OCR_GPU", "false").lower() == "true"
SWUAPI_SEARCH_URL = os.environ.get("SWUAPI_SEARCH_URL", "https://www.swuapi.com/cards")
SWUAPI_TIMEOUT = float(os.environ.get("SWUAPI_TIMEOUT", "5.0"))

# --- API ---
API_HOST = os.environ.get("API_HOST", "0.0.0.0")
# Local dev default is 5050 (5000 is often taken on dev machines); Docker sets API_PORT=5000.
API_PORT = int(os.environ.get("API_PORT", "5050"))
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
DEBUG_MODE = os.environ.get("DEBUG_MODE", "false").lower() == "true"


def get_config() -> dict:
    """Return full config as a dict for health endpoint."""
    return {
        "embeddings_path": EMBEDDINGS_PATH,
        "card_index_path": CARD_INDEX_PATH,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "max_cards_per_frame": MAX_CARDS_PER_FRAME,
        "top_n_matches": TOP_N_MATCHES,
        "card_aspect_ratio_min": CARD_ASPECT_RATIO_MIN,
        "card_aspect_ratio_max": CARD_ASPECT_RATIO_MAX,
        "catalog_path": CATALOG_PATH,
        "classify_rotations": CLASSIFY_ROTATIONS,
        "segmenter_enabled": SEGMENTER_ENABLED,
        "fastsam_imgsz": FASTSAM_IMGSZ,
        "multi_scale_ratios": MULTI_SCALE_RATIOS,
        "min_card_frame_area_ratio": MIN_CARD_FRAME_AREA_RATIO,
        "clip_model_name": CLIP_MODEL_NAME,
        "clip_pretrained": CLIP_PRETRAINED,
        "embedding_dim": EMBEDDING_DIM,
        "classifier_input_size": CLASSIFIER_INPUT_SIZE,
        "device": DEVICE,
        "swuapi_base_url": SWUAPI_BASE_URL,
        "ocr_enabled": OCR_ENABLED,
        "ocr_title_region_ratio": OCR_TITLE_REGION_RATIO,
        "ocr_min_confidence": OCR_MIN_CONFIDENCE,
        "ocr_languages": OCR_LANGUAGES,
        "ocr_gpu": OCR_GPU,
        "swuapi_search_url": SWUAPI_SEARCH_URL,
        "swuapi_timeout": SWUAPI_TIMEOUT,
    }
