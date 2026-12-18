"""
SWU Card Recognition API.

FastAPI application exposing card detection and classification endpoints.
Models and embedding store are loaded at startup.
"""

import logging
import time
from typing import Optional

import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from classify_swu import EmbeddingStore, SWUCardClassifier
from card_segmenter import load_segmenter
from detect_swu import SWUCardDetector
from ocr_engine import OCREngine
from ocr_pipeline import OCRRecognitionPipeline
from preprocess import normalize_card_crop, warp_detected_quad
from swu_api_client import SWUAPIClient
from swu_config import (
    API_HOST,
    API_PORT,
    CARD_INDEX_PATH,
    CLIP_MODEL_NAME,
    DEBUG_DUMP_DIR,
    DEVICE,
    EMBEDDINGS_PATH,
    IOU_THRESHOLD,
    LOG_LEVEL,
    MAX_CARDS_PER_FRAME,
    MULTI_SCALE_RATIOS,
    OCR_ENABLED,
    OCR_GPU,
    OCR_LANGUAGES,
    OCR_TITLE_REGION_RATIO,
    SEGMENTER_ENABLED,
    SWUAPI_SEARCH_URL,
    SWUAPI_TIMEOUT,
    TOP_N_MATCHES,
    VERIFY_ENABLED,
    YOLO_CONFIDENCE,
    get_config,
)

# Configure logging
logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI(title="SWU Card Recognition API")


# Global exception handler to log unhandled errors
@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    import traceback
    logger.error("Unhandled exception on %s %s:\n%s", request.method, request.url.path, traceback.format_exc())
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=500, content={"detail": str(exc)})


# CORS — allow frontend dev server and production origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200", "https://cantina-swu.com", "https://www.cantina-swu.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global model references — populated at startup
detector: Optional[SWUCardDetector] = None
classifier: Optional[SWUCardClassifier] = None
embedding_store: Optional[EmbeddingStore] = None
ocr_pipeline: Optional[OCRRecognitionPipeline] = None
segmenter = None  # FastSAM card segmenter (card_segmenter.CardSegmenter)


@app.on_event("startup")
async def startup_event():
    """Load models and embedding store at startup."""
    global detector, classifier, embedding_store, ocr_pipeline, segmenter

    # Load embedding store
    try:
        embedding_store = EmbeddingStore(EMBEDDINGS_PATH, CARD_INDEX_PATH)
        if not embedding_store.is_available:
            logger.error(
                "Embedding store not available — classifier will be unavailable"
            )
    except Exception as e:
        logger.error("Failed to load embedding store: %s", e)
        embedding_store = None

    # Load classifier (uses embedding store)
    try:
        if embedding_store is not None and embedding_store.is_available:
            classifier = SWUCardClassifier(embedding_store, device=DEVICE)
        else:
            logger.error(
                "Classifier unavailable — embedding store not loaded"
            )
            classifier = None
    except Exception as e:
        logger.error("Failed to load classifier: %s", e)
        classifier = None

    # Load detector (COCO YOLOv5s)
    try:
        detector = SWUCardDetector(
            conf_thres=YOLO_CONFIDENCE,
            iou_thres=IOU_THRESHOLD,
            device=DEVICE,
        )
    except Exception as e:
        logger.error("Failed to load detector: %s", e)
        detector = None

    # Card segmenter (click anywhere on a card -> its outline)
    segmenter = load_segmenter() if SEGMENTER_ENABLED else None

    # Geometric verification of the CLIP candidates (look-alike cards)
    if classifier is not None and VERIFY_ENABLED:
        from card_verifier import load_verifier
        from swu_config import IMAGES_DIR

        classifier.verifier = load_verifier(IMAGES_DIR)

    # Log loaded embeddings count
    num_cards = embedding_store.num_cards if embedding_store else 0
    logger.info("Loaded %d card embeddings", num_cards)

    # Load OCR pipeline (hybrid recognition)
    if OCR_ENABLED and classifier is not None:
        try:
            ocr_engine = OCREngine(languages=OCR_LANGUAGES, gpu=OCR_GPU)
            swu_api_client = SWUAPIClient(base_url=SWUAPI_SEARCH_URL, timeout=SWUAPI_TIMEOUT)
            if ocr_engine.is_available:
                ocr_pipeline = OCRRecognitionPipeline(
                    ocr_engine=ocr_engine,
                    classifier=classifier,
                    swu_api_client=swu_api_client,
                    title_region_ratio=OCR_TITLE_REGION_RATIO,
                )
                logger.info("OCR pipeline initialized successfully")
            else:
                logger.warning("OCR engine not available — using embedding-only")
                ocr_pipeline = None
        except Exception as e:
            logger.error("Failed to initialize OCR pipeline: %s", e)
            ocr_pipeline = None
    else:
        ocr_pipeline = None


@app.get("/health")
async def health():
    """Return service status, model availability, and configuration."""
    ocr_available = ocr_pipeline is not None
    classifier_available = (
        classifier is not None
        and classifier.is_available
    )

    if ocr_available and classifier_available:
        operational_mode = "full_hybrid"
    elif classifier_available:
        operational_mode = "embedding_only"
    else:
        operational_mode = "degraded"

    # Format embedding model identifier: "ViT-B-32" → "clip-vit-b-32"
    embedding_model = f"clip-{CLIP_MODEL_NAME.lower()}"

    return {
        "status": "ok",
        "models": {
            "detector": detector is not None,
            "classifier": classifier_available,
            "ocr_pipeline": ocr_available,
            "segmenter": segmenter is not None,
            "verifier": getattr(classifier, "verifier", None) is not None,
        },
        "embedding_model": embedding_model,
        "ocr_available": ocr_available,
        "operational_mode": operational_mode,
        "num_embeddings": embedding_store.num_cards if embedding_store else 0,
        "config": get_config(),
    }


def decode_image(contents: bytes) -> np.ndarray:
    """Decode raw image bytes into a NumPy array (BGR format).

    Args:
        contents: Raw bytes of the uploaded image file.

    Returns:
        Image as a NumPy array in BGR color space (H, W, C).

    Raises:
        HTTPException: If the image cannot be decoded.
    """
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid image file")
    return image


@app.post("/detect")
async def detect(file: UploadFile = File(...)):
    """Detect card-shaped regions in the uploaded image."""
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector unavailable")

    contents = await file.read()
    image = decode_image(contents)

    start_time = time.time()
    detections = detector.detect(image, max_det=MAX_CARDS_PER_FRAME)
    processing_time = (time.time() - start_time) * 1000

    return {
        "num_detected": len(detections),
        "detections": detections,
        "processing_time_ms": round(processing_time, 2),
    }


@app.post("/classify")
async def classify(
    file: UploadFile = File(...),
    x: float = Form(...),
    y: float = Form(...),
):
    """Classify the card closest to the given (x, y) coordinates.

    Detects all card regions in the image, finds the detection whose center
    is closest to the provided (x, y) point, crops that region, and runs
    classification against the embedding store.

    When the OCR pipeline is available, uses hybrid recognition (OCR + embeddings).
    Falls back to embedding-only classification when OCR is unavailable.

    Returns top-N matches with card_id, confidence, rank, meets_threshold,
    and card_data fields, plus OCR-specific fields when applicable.
    """
    if classifier is None or not classifier.is_available:
        raise HTTPException(status_code=503, detail="Classifier unavailable")
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector unavailable")

    contents = await file.read()
    image = decode_image(contents)

    start_time = time.time()

    # Detect card regions
    detections = detector.detect(image, max_det=MAX_CARDS_PER_FRAME)

    h, w = image.shape[:2]
    abs_x, abs_y = int(x * w), int(y * h)

    if ocr_pipeline is None:
        # Default: identify the card by its artwork (works at table distance,
        # for any layout/variant that is in the index).
        trace = [] if DEBUG_DUMP_DIR else None
        best = _identify_by_artwork(image, detections, abs_x, abs_y, trace=trace)
        processing_time = (time.time() - start_time) * 1000
        if trace is not None:
            _dump_debug(image, abs_x, abs_y, trace, best, processing_time)
        if best is None:
            return _build_classify_response(
                [], {"bbox": [0, 0, 0, 0], "confidence": 0}, processing_time
            )
        matches, det = best
        return _build_classify_response(matches, det, processing_time)

    if not detections:
        # No YOLO detection — behavior depends on OCR pipeline availability
        if ocr_pipeline is not None:
            # OCR pipeline handles multi-scale internally
            # Use a center-scale crop as the primary card_crop input
            crop_h = int(h * 0.35)
            crop_w = int(crop_h * 0.72)
            cx1 = max(0, abs_x - crop_w // 2)
            cy1 = max(0, abs_y - crop_h // 2)
            cx2 = min(w, cx1 + crop_w)
            cy2 = min(h, cy1 + crop_h)
            crop = image[cy1:cy2, cx1:cx2]

            if crop.size == 0:
                processing_time = (time.time() - start_time) * 1000
                return _build_classify_response(
                    [], {"bbox": [0, 0, 0, 0], "confidence": 0}, processing_time
                )

            result = ocr_pipeline.recognize(
                card_crop=crop,
                frame=image,
                click_x=abs_x,
                click_y=abs_y,
                yolo_detected=False,
            )
            processing_time = (time.time() - start_time) * 1000
            return _build_ocr_response(result, det_confidence=0.0, bbox=[cx1, cy1, cx2, cy2], processing_time_ms=processing_time)
        else:  # pragma: no cover - unreachable, handled by _identify_by_artwork
            # Embedding-only fallback: multi-scale around click point
            scales = [0.25, 0.35, 0.50]
            best_matches = []
            best_conf = -1.0
            best_bbox = [0, 0, 0, 0]

            for scale in scales:
                crop_h = int(h * scale)
                crop_w = int(crop_h * 0.72)

                cx1 = max(0, abs_x - crop_w // 2)
                cy1 = max(0, abs_y - crop_h // 2)
                cx2 = min(w, cx1 + crop_w)
                cy2 = min(h, cy1 + crop_h)

                crop = image[cy1:cy2, cx1:cx2]
                if crop.size == 0:
                    continue

                crop = normalize_card_crop(crop)
                matches = classifier.classify(crop, top_n=TOP_N_MATCHES)
                if matches and matches[0]["confidence"] > best_conf:
                    best_conf = matches[0]["confidence"]
                    best_matches = matches
                    best_bbox = [float(cx1), float(cy1), float(cx2), float(cy2)]

            processing_time = (time.time() - start_time) * 1000

            if not best_matches:
                return _build_classify_response(
                    [], {"bbox": [0, 0, 0, 0], "confidence": 0}, processing_time
                )

            fallback_det = {
                "bbox": best_bbox,
                "confidence": 0.0,
                "class_name": "card_fallback",
            }
            return _build_classify_response(best_matches, fallback_det, processing_time)

    # Find detection closest to (x, y) in pixel space
    def distance_to_center(det):
        bbox = det["bbox"]
        cx = (bbox[0] + bbox[2]) / 2
        cy = (bbox[1] + bbox[3]) / 2
        return ((cx - abs_x) ** 2 + (cy - abs_y) ** 2) ** 0.5

    closest = min(detections, key=distance_to_center)

    # Crop card region
    bbox = closest["bbox"]
    x1, y1, x2, y2 = [int(c) for c in bbox]
    crop = image[y1:y2, x1:x2]

    if crop.size == 0:
        processing_time = (time.time() - start_time) * 1000
        return _build_classify_response([], closest, processing_time)

    # If OCR pipeline is available, use hybrid recognition
    if ocr_pipeline is not None:
        result = ocr_pipeline.recognize(
            card_crop=crop,
            frame=image,
            click_x=abs_x,
            click_y=abs_y,
            yolo_detected=True,
        )
        processing_time = (time.time() - start_time) * 1000
        return _build_ocr_response(
            result,
            det_confidence=closest.get("confidence", 0.0),
            bbox=bbox,
            processing_time_ms=processing_time,
        )

    # Embedding-only classification (OCR unavailable)
    norm_crop = normalize_card_crop(crop)
    matches = classifier.classify(norm_crop, top_n=TOP_N_MATCHES)
    processing_time = (time.time() - start_time) * 1000

    return _build_classify_response(matches, closest, processing_time)


OUTLINE_BONUS = 0.03
# A card outline matching this well is accepted without trying blind windows.
OUTLINE_ACCEPT = 0.85


def _click_inside(bbox, x, y, margin: float = 0.0) -> bool:
    x1, y1, x2, y2 = bbox
    mx, my = (x2 - x1) * margin, (y2 - y1) * margin
    return x1 - mx <= x <= x2 + mx and y1 - my <= y <= y2 + my


def _click_inside_quad(quad, x, y, margin_px: float = 4.0) -> bool:
    """True when there is no outline, or the click lies inside it (a tilted
    neighbour's bounding box can cover a click that misses the card)."""
    if not quad or len(quad) < 3:
        return True
    poly = np.asarray(quad, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(poly, (float(x), float(y)), True) >= -margin_px


def _candidate_crops(image: np.ndarray, detections: list, abs_x: int, abs_y: int) -> list:
    """Possible crops of the clicked card, most specific first.

    1. Card outlines (contours) that contain the click, perspective-corrected.
    2. The detector box closest to the click.
    3. Windows of several sizes centred on the click, in portrait and landscape,
       for when the card outline is not visible (busy playmat, sleeves, glare).
    """
    h, w = image.shape[:2]
    candidates = []

    contour_dets = []
    finders = []
    if segmenter is not None:
        finders.append(lambda: segmenter.find_cards_at(image, abs_x, abs_y))
    if detector is not None:
        finders += [lambda: detector.find_card_at(image, abs_x, abs_y), lambda: detector.detect_by_contour(image)]
    segmented = False
    for i, finder in enumerate(finders):
        try:
            found = finder()
            found = [d for d in (found if isinstance(found, list) else []) if isinstance(d, dict)]
        except Exception as e:  # pragma: no cover - defensive
            logger.debug("Card outline search failed: %s", e)
            continue
        contour_dets.extend(found)
        if i == 0 and segmenter is not None and found:
            # The segmenter found the card's real shape: trust it and skip the
            # classic edge search and the blind windows (a window larger than
            # the card is what picks up neighbouring cards/playmat).
            segmented = True
            break

    containing = [
        d for d in contour_dets + list(detections or [])
        if isinstance(d, dict) and "bbox" in d and _click_inside(d["bbox"], abs_x, abs_y)
        and _click_inside_quad(d.get("quad"), abs_x, abs_y)
    ]
    for det in containing[:4]:
        if det.get("quad"):
            crop = warp_detected_quad(image, det["quad"])
        else:
            x1, y1, x2, y2 = [int(c) for c in det["bbox"]]
            crop = normalize_card_crop(image[max(0, y1):y2, max(0, x1):x2])
        if crop is not None and crop.size:
            candidates.append((crop, det))

    # With the segmenter loaded, "no card outline under the click" means the
    # click missed the card: answer "not recognised" quickly instead of trying
    # the nearest box / blind windows, which take seconds and return a
    # neighbouring card. Without it, the windows are the only fallback.
    blind_search = segmenter is None
    if detections and not containing and blind_search:
        def distance(det):
            bx1, by1, bx2, by2 = det["bbox"]
            return ((bx1 + bx2) / 2 - abs_x) ** 2 + ((by1 + by2) / 2 - abs_y) ** 2
        closest = min(detections, key=distance)
        x1, y1, x2, y2 = [int(c) for c in closest["bbox"]]
        crop = image[max(0, y1):y2, max(0, x1):x2]
        if crop.size:
            candidates.append((normalize_card_crop(crop), closest))

    if blind_search and not segmented and 0 <= abs_x < w and 0 <= abs_y < h:
        for scale in MULTI_SCALE_RATIOS:
            card_long = int(h * scale)
            card_short = int(card_long * 0.716)
            for crop_w, crop_h in ((card_short, card_long), (card_long, card_short)):
                cx1 = max(0, abs_x - crop_w // 2)
                cy1 = max(0, abs_y - crop_h // 2)
                cx2 = min(w, cx1 + crop_w)
                cy2 = min(h, cy1 + crop_h)
                crop = image[cy1:cy2, cx1:cx2]
                if crop.size == 0 or min(crop.shape[:2]) < 16:
                    continue
                det = {"bbox": [float(cx1), float(cy1), float(cx2), float(cy2)], "confidence": 0.0, "class_name": "card_window"}
                candidates.append((crop, det))

    return candidates


def _identify_by_artwork(image: np.ndarray, detections: list, abs_x: int, abs_y: int,
                         trace: Optional[list] = None):
    """Classify every candidate crop and keep the one whose best match is strongest.

    Returns (matches, detection) or None when nothing could be classified.
    When ``trace`` is a list, every (crop, detection, matches) tried is appended.
    """
    best = None
    best_score = -1.0
    for crop, det in _candidate_crops(image, detections, abs_x, abs_y):
        matches = classifier.classify(crop, top_n=TOP_N_MATCHES)
        if trace is not None:
            trace.append((crop, det, matches or []))
        if not matches:
            continue
        # A perspective-corrected card outline is a much cleaner crop than a
        # blind window, so it wins unless a window matches clearly better.
        score = matches[0]["confidence"] + (OUTLINE_BONUS if det.get("quad") else 0.0)
        if score > best_score:
            best_score = score
            best = (matches, det)
        if det.get("quad") and matches[0]["confidence"] >= OUTLINE_ACCEPT:
            break  # clean, confident outline match: no need to try windows
    return best


def _dump_debug(image: np.ndarray, abs_x: int, abs_y: int, trace: list, best, processing_time_ms: float) -> None:
    """Save what one click saw (DEBUG_DUMP_DIR): frame, candidate crops, scores."""
    import json
    from datetime import datetime
    from pathlib import Path

    try:
        out = Path(DEBUG_DUMP_DIR) / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        out.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out / "frame.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 95])
        vis = image.copy()
        cv2.circle(vis, (abs_x, abs_y), 12, (0, 0, 255), 3)
        summary = []
        for i, (crop, det, matches) in enumerate(trace):
            chosen = best is not None and det is best[1]
            colour = (0, 255, 0) if chosen else (255, 160, 0)
            if det.get("quad"):
                cv2.polylines(vis, [np.array(det["quad"], np.int32)], True, colour, 3 if chosen else 1)
            else:
                x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
                cv2.rectangle(vis, (x1, y1), (x2, y2), colour, 3 if chosen else 1)
            cv2.imwrite(str(out / f"crop_{i:02d}_{det.get('class_name', 'crop')}.jpg"), crop)
            summary.append({
                "index": i,
                "chosen": chosen,
                "class_name": det.get("class_name"),
                "bbox": [round(float(v), 1) for v in det["bbox"]],
                "has_quad": bool(det.get("quad")),
                "top": [
                    {"name": (m.get("card_data") or {}).get("name"), "card_id": m.get("card_id"),
                     "side": m.get("side", "front"),
                     "confidence": round(float(m.get("confidence", 0)), 4)}
                    for m in matches[:3]
                ],
            })
        cv2.imwrite(str(out / "frame_annotated.jpg"), vis, [cv2.IMWRITE_JPEG_QUALITY, 90])
        info = {"click": [abs_x, abs_y], "frame": list(image.shape[:2][::-1]),
                "processing_ms": round(processing_time_ms, 1), "candidates": summary}
        (out / "result.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Debug dump saved to %s", out)
    except Exception as e:  # pragma: no cover - debugging aid only
        logger.warning("Debug dump failed: %s", e)


def _build_classify_response(matches: list, detection: dict, processing_time_ms: float = 0.0) -> dict:
    """Build a response in the format the frontend expects (embedding-only path)."""
    bbox = detection["bbox"]
    det_confidence = detection.get("confidence", 0.0)

    if not matches:
        return {
            "detected_card_id": None,
            "detection_confidence": det_confidence,
            "classification_confidence": 0.0,
            "top_matches": [],
            "bbox": {"x1": bbox[0], "y1": bbox[1], "x2": bbox[2], "y2": bbox[3]},
            "processing_time_ms": round(processing_time_ms, 2),
            "method": "embedding_fallback",
            "ocr_text": None,
            "ocr_candidates": None,
        }

    top_match = matches[0]
    return {
        "detected_card_id": top_match["card_id"],
        "detection_confidence": det_confidence,
        "classification_confidence": top_match["confidence"],
        "top_matches": [
            {
                "card_id": m["card_id"],
                "confidence": m["confidence"],
                "rank": m["rank"],
                "meets_threshold": m["meets_threshold"],
                "card_data": m.get("card_data", {}),
                "canonical_id": m.get("canonical_id", m["card_id"]),
                "side": m.get("side", "front"),
            }
            for m in matches
        ],
        # Side of the card that was scanned: "back" = leader unit side.
        "detected_side": top_match.get("side", "front"),
        "bbox": {"x1": bbox[0], "y1": bbox[1], "x2": bbox[2], "y2": bbox[3]},
        "quad": detection.get("quad"),
        "processing_time_ms": round(processing_time_ms, 2),
        "method": "embedding_fallback",
        "ocr_text": None,
        "ocr_candidates": None,
    }


def _build_ocr_response(
    result,
    det_confidence: float,
    bbox: list,
    processing_time_ms: float,
) -> dict:
    """Build a response from an OCRRecognitionPipeline RecognitionResult.

    Preserves backward-compatible fields and adds OCR-specific fields.
    """
    # Build top_matches for backward compatibility
    top_matches = []
    if result.card_data:
        top_matches.append({
            "card_id": result.card_id,
            "confidence": result.confidence,
            "rank": 1,
            "meets_threshold": result.confidence >= 0.75,
            "card_data": result.card_data,
        })
    # Include tiebreak candidates as additional matches if available
    if result.candidates:
        for i, candidate in enumerate(result.candidates):
            card = candidate.get("card", {})
            similarity = candidate.get("similarity", 0.0)
            cid = card.get("id", "")
            # Skip the top match already added
            if cid == result.card_id:
                continue
            top_matches.append({
                "card_id": cid,
                "confidence": similarity,
                "rank": len(top_matches) + 1,
                "meets_threshold": similarity >= 0.75,
                "card_data": card,
            })

    # Format ocr_candidates for the response
    ocr_candidates = None
    if result.candidates:
        ocr_candidates = [
            {
                "card_id": c.get("card", {}).get("id", ""),
                "name": c.get("card", {}).get("name", ""),
                "subtitle": c.get("card", {}).get("subtitle", ""),
                "similarity": c.get("similarity", 0.0),
            }
            for c in result.candidates
        ]

    return {
        "detected_card_id": result.card_id,
        "detection_confidence": det_confidence,
        "classification_confidence": result.confidence,
        "top_matches": top_matches,
        "bbox": {"x1": bbox[0], "y1": bbox[1], "x2": bbox[2], "y2": bbox[3]},
        "processing_time_ms": round(processing_time_ms, 2),
        "method": result.method,
        "ocr_text": result.ocr_text,
        "ocr_candidates": ocr_candidates,
    }


@app.post("/detect-and-classify-all")
async def detect_and_classify_all(file: UploadFile = File(...)):
    """Detect all cards and classify each one."""
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector unavailable")
    if classifier is None or not classifier.is_available:
        raise HTTPException(status_code=503, detail="Classifier unavailable")

    # Read and decode image
    contents = await file.read()
    image = decode_image(contents)

    start_time = time.time()

    # Detect cards
    detections = detector.detect(image, max_det=MAX_CARDS_PER_FRAME)

    # Classify each detection
    results = []
    for det in detections:
        bbox = det["bbox"]
        x1, y1, x2, y2 = [int(c) for c in bbox]
        crop = image[y1:y2, x1:x2]
        if crop.size == 0:
            continue
        crop = warp_detected_quad(image, det["quad"]) if det.get("quad") else normalize_card_crop(crop)
        matches = classifier.classify(crop, top_n=TOP_N_MATCHES)
        results.append({
            "detection": det,
            "matches": matches,
        })

    processing_time = (time.time() - start_time) * 1000

    return {
        "num_detected": len(results),
        "results": results,
        "processing_time_ms": round(processing_time, 2),
    }


if __name__ == "__main__":
    uvicorn.run(
        "api_swu:app",
        host=API_HOST,
        port=API_PORT,
        log_level=LOG_LEVEL.lower(),
    )
