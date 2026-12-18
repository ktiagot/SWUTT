"""Save what one /classify click saw, for debugging wrong reads.

Enabled with DEBUG_DUMP_DIR. One folder per click with:
  frame.jpg            the frame as received
  frame_annotated.jpg  click (red) and every outline/window tried (chosen in green)
  crop_NN_<kind>.jpg   each crop that was classified
  result.json          top 3 matches of every crop (name, id, side, confidence)
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def dump_click(
    out_dir: str, image: np.ndarray, x: int, y: int, trace: list, best, processing_time_ms: float
) -> Path | None:
    """Write the dump; returns its folder (None on failure, never raises)."""
    try:
        out = Path(out_dir) / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        out.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out / "frame.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 95])

        vis = image.copy()
        cv2.circle(vis, (x, y), 12, (0, 0, 255), 3)
        summary = []
        for i, (crop, det, matches) in enumerate(trace):
            chosen = best is not None and det is best[1]
            colour = (0, 255, 0) if chosen else (255, 160, 0)
            thickness = 3 if chosen else 1
            if det.get("quad"):
                cv2.polylines(vis, [np.array(det["quad"], np.int32)], True, colour, thickness)
            else:
                x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
                cv2.rectangle(vis, (x1, y1), (x2, y2), colour, thickness)
            cv2.imwrite(str(out / f"crop_{i:02d}_{det.get('class_name', 'crop')}.jpg"), crop)
            summary.append(
                {
                    "index": i,
                    "chosen": chosen,
                    "class_name": det.get("class_name"),
                    "bbox": [round(float(v), 1) for v in det["bbox"]],
                    "has_quad": bool(det.get("quad")),
                    "top": [
                        {
                            "name": (m.get("card_data") or {}).get("name"),
                            "card_id": m.get("card_id"),
                            "side": m.get("side", "front"),
                            "verified": bool(m.get("verified")),
                            "confidence": round(float(m.get("confidence", 0)), 4),
                        }
                        for m in matches[:3]
                    ],
                }
            )
        cv2.imwrite(str(out / "frame_annotated.jpg"), vis, [cv2.IMWRITE_JPEG_QUALITY, 90])

        info = {
            "click": [x, y],
            "frame": list(image.shape[:2][::-1]),
            "processing_ms": round(processing_time_ms, 1),
            "candidates": summary,
        }
        (out / "result.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Debug dump saved to %s", out)
        return out
    except Exception as e:  # debugging aid: never break a request
        logger.warning("Debug dump failed: %s", e)
        return None
