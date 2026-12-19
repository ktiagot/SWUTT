"""SWU card recognition API (FastAPI).

Routes and model loading only; the recognition logic lives in recognition.py.
Models are module globals so tests can patch them (api_swu.classifier, ...).
"""

import logging
import time

import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from card_segmenter import load_segmenter
from card_verifier import CardVerifier
from classify_swu import EmbeddingStore, SWUCardClassifier
from debug_dump import dump_click
from detect_swu import SWUCardDetector
from preprocess import normalize_card_crop, warp_detected_quad
from recognition import NO_DETECTION, CardRecognizer, build_classify_response
from swu_config import (
    API_HOST,
    API_PORT,
    CARD_INDEX_PATH,
    CLIP_MODEL_NAME,
    CORS_ORIGINS,
    DEBUG_DUMP_DIR,
    DEVICE,
    EMBEDDINGS_PATH,
    IMAGES_DIR,
    LOG_LEVEL,
    MAX_CARDS_PER_FRAME,
    MULTI_SCALE_RATIOS,
    SEGMENTER_ENABLED,
    TOP_N_MATCHES,
    UNVERIFIED_MIN_CONFIDENCE,
    VERIFY_ENABLED,
    get_config,
)

logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI(title="Cantina SWU card recognition")
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": str(exc)})


# Populated at startup
detector: SWUCardDetector | None = None
classifier: SWUCardClassifier | None = None
embedding_store: EmbeddingStore | None = None
segmenter = None  # card_segmenter.CardSegmenter


@app.on_event("startup")
async def startup_event():
    """Load the card index, CLIP, FastSAM and the SIFT verifier."""
    global detector, classifier, embedding_store, segmenter

    try:
        embedding_store = EmbeddingStore(EMBEDDINGS_PATH, CARD_INDEX_PATH)
    except Exception as e:
        logger.error("Failed to load embedding store: %s", e)
        embedding_store = None

    classifier = None
    if embedding_store is not None and embedding_store.is_available:
        try:
            classifier = SWUCardClassifier(embedding_store, device=DEVICE)
        except Exception as e:
            logger.error("Failed to load classifier: %s", e)
    else:
        logger.error("Card index not loaded; classifier unavailable (run scripts/update_card_index.py)")

    detector = SWUCardDetector()
    segmenter = load_segmenter() if SEGMENTER_ENABLED else None

    if classifier is not None and VERIFY_ENABLED:
        from card_verifier import load_verifier

        classifier.verifier = load_verifier(IMAGES_DIR)

    logger.info("Loaded %d card embeddings", embedding_store.num_cards if embedding_store else 0)


def _classifier_ready() -> bool:
    return classifier is not None and classifier.is_available


def decode_image(contents: bytes) -> np.ndarray:
    """Decode uploaded bytes into a BGR image (400 if not an image)."""
    image = cv2.imdecode(np.frombuffer(contents, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid image file")
    return image


def _elapsed_ms(start: float) -> float:
    return (time.time() - start) * 1000


@app.get("/health")
async def health():
    """Service status, model availability and configuration."""
    ready = _classifier_ready()
    return {
        "status": "ok",
        "models": {
            "detector": detector is not None,
            "classifier": ready,
            "segmenter": segmenter is not None,
            "verifier": getattr(classifier, "verifier", None) is not None,
        },
        "embedding_model": f"clip-{CLIP_MODEL_NAME.lower()}",
        "operational_mode": "ready" if ready else "degraded",
        "num_embeddings": embedding_store.num_cards if embedding_store else 0,
        "config": get_config(),
    }


@app.post("/detect")
async def detect(file: UploadFile = File(...)):
    """Card outlines in the uploaded image."""
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector unavailable")
    image = decode_image(await file.read())

    start = time.time()
    detections = detector.detect(image, max_det=MAX_CARDS_PER_FRAME)
    return {
        "num_detected": len(detections),
        "detections": detections,
        "processing_time_ms": round(_elapsed_ms(start), 2),
    }


@app.post("/classify")
async def classify(
    file: UploadFile = File(...),
    x: float = Form(...),
    y: float = Form(...),
):
    """Identify the card at (x, y), given as fractions (0..1) of the frame size."""
    if not _classifier_ready():
        raise HTTPException(status_code=503, detail="Classifier unavailable")
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector unavailable")
    image = decode_image(await file.read())

    start = time.time()
    h, w = image.shape[:2]
    abs_x, abs_y = int(x * w), int(y * h)
    detections = detector.detect(image, max_det=MAX_CARDS_PER_FRAME)

    recognizer = CardRecognizer(
        classifier=classifier,
        detector=detector,
        segmenter=segmenter,
        top_n=TOP_N_MATCHES,
        multi_scale_ratios=MULTI_SCALE_RATIOS,
        # Only meaningful when SIFT verification is actually loaded.
        unverified_min_confidence=(
            UNVERIFIED_MIN_CONFIDENCE if isinstance(getattr(classifier, "verifier", None), CardVerifier) else 0.0
        ),
    )
    trace = [] if DEBUG_DUMP_DIR else None
    best = recognizer.identify(image, abs_x, abs_y, detections=detections, trace=trace)
    elapsed = _elapsed_ms(start)
    if trace is not None:
        dump_click(DEBUG_DUMP_DIR, image, abs_x, abs_y, trace, best, elapsed)

    if best is None:
        return build_classify_response([], NO_DETECTION, elapsed)
    matches, det = best
    return build_classify_response(matches, det, elapsed)


@app.post("/detect-and-classify-all")
async def detect_and_classify_all(file: UploadFile = File(...)):
    """Detect every card outline in the image and classify each one."""
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector unavailable")
    if not _classifier_ready():
        raise HTTPException(status_code=503, detail="Classifier unavailable")
    image = decode_image(await file.read())

    start = time.time()
    results = []
    for det in detector.detect(image, max_det=MAX_CARDS_PER_FRAME):
        x1, y1, x2, y2 = [int(c) for c in det["bbox"]]
        crop = image[max(0, y1) : y2, max(0, x1) : x2]
        if crop.size == 0:
            continue
        crop = warp_detected_quad(image, det["quad"]) if det.get("quad") else normalize_card_crop(crop)
        results.append({"detection": det, "matches": classifier.classify(crop, top_n=TOP_N_MATCHES)})

    return {
        "num_detected": len(results),
        "results": results,
        "processing_time_ms": round(_elapsed_ms(start), 2),
    }


if __name__ == "__main__":
    uvicorn.run("api_swu:app", host=API_HOST, port=API_PORT, log_level=LOG_LEVEL.lower())
