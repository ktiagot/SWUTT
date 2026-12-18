"""
Benchmark card recognition on simulated top-down playmat scenes.

Builds synthetic frames like a webcam looking down at the table: a blurred
artwork "playmat", the target card plus a few neighbours, each small, rotated
(0/90/180/270 + a few degrees), with mild perspective, blur, lighting changes
and JPEG compression. Clicks the target card and runs the real recognition
(CLIP + embedding index) in-process.

Usage:
    python scripts/benchmark_table.py                 # 60 scenes
    python scripts/benchmark_table.py --scenes 200 --compare
    python scripts/benchmark_table.py --save-examples 5   # writes frames to data/benchmark/

`--compare` also runs the previous behaviour (fixed large windows, no card
outline search, single orientation, BGR fed as RGB) on the same scenes.
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from classify_swu import EmbeddingStore, SWUCardClassifier  # noqa: E402
from detect_swu import SWUCardDetector  # noqa: E402
from recognition import CardRecognizer  # noqa: E402
from swu_config import (  # noqa: E402
    CARD_INDEX_PATH,
    DEVICE,
    EMBEDDINGS_PATH,
    IMAGES_DIR,
    MULTI_SCALE_RATIOS,
    TOP_N_MATCHES,
)

FRAME_W, FRAME_H = 1920, 1080


def _load(path: Path):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    return img


def _playmat(rng: random.Random, art_paths, sharp: bool = False):
    art = None
    while art is None:
        art = _load(rng.choice(art_paths))
    mat = cv2.resize(art, (FRAME_W, FRAME_H))
    if sharp:
        # Busy printed playmat: sharp, saturated artwork plus zone lines.
        hsv = cv2.cvtColor(mat, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.4, 0, 255)
        mat = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        for _ in range(rng.randint(4, 9)):
            color = tuple(int(c) for c in np.random.default_rng(rng.randrange(1 << 30)).integers(60, 255, 3))
            p1 = (rng.randint(0, FRAME_W), rng.randint(0, FRAME_H))
            p2 = (rng.randint(0, FRAME_W), rng.randint(0, FRAME_H))
            cv2.line(mat, p1, p2, color, rng.randint(2, 8))
        return mat
    mat = cv2.GaussianBlur(mat, (0, 0), 6)
    mat = cv2.convertScaleAbs(mat, alpha=0.6, beta=10)
    noise = np.random.default_rng(rng.randrange(1 << 30)).normal(0, 6, mat.shape)
    return np.clip(mat.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def _place(frame, card, cx, cy, height_px, quarter_turns, tilt_deg, rng):
    """Paste `card` centred at (cx, cy) with rotation + perspective. Returns its 4 corners."""
    card = np.rot90(card, quarter_turns).copy()
    ch, cw = card.shape[:2]
    scale = height_px / max(ch, cw) * (max(ch, cw) / ch if ch >= cw else 1.0)
    w, h = cw * scale, ch * scale
    corners = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], np.float32)
    a = np.deg2rad(tilt_deg)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
    corners = corners @ rot.T + [cx, cy]
    # mild perspective: jitter each corner by up to 4% of the card size
    corners += np.array([[rng.uniform(-1, 1), rng.uniform(-1, 1)] for _ in range(4)], np.float32) * 0.04 * h
    src = np.array([[0, 0], [cw - 1, 0], [cw - 1, ch - 1], [0, ch - 1]], np.float32)
    m = cv2.getPerspectiveTransform(src, corners.astype(np.float32))
    warped = cv2.warpPerspective(card, m, (FRAME_W, FRAME_H))
    mask = cv2.warpPerspective(np.full((ch, cw), 255, np.uint8), m, (FRAME_W, FRAME_H))
    frame[mask > 0] = warped[mask > 0]
    return corners


def _camera(frame, rng):
    out = cv2.convertScaleAbs(frame, alpha=rng.uniform(0.75, 1.15), beta=rng.uniform(-20, 25))
    # uneven lighting
    gx = np.linspace(rng.uniform(0.85, 1.0), rng.uniform(1.0, 1.15), FRAME_W, dtype=np.float32)
    out = np.clip(out.astype(np.float32) * gx[None, :, None], 0, 255).astype(np.uint8)
    out = cv2.GaussianBlur(out, (0, 0), rng.uniform(0.6, 1.6))
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(65, 90)])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def _camera_tilt(frame, corners, rng, amount=0.06):
    """Whole-frame perspective, like a webcam not quite perpendicular to the table."""
    src = np.array([[0, 0], [FRAME_W, 0], [FRAME_W, FRAME_H], [0, FRAME_H]], np.float32)
    jitter = np.array([[rng.uniform(0, 1), rng.uniform(0, 1)] for _ in range(4)], np.float32)
    sign = np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]], np.float32)
    dst = src + jitter * sign * amount * np.array([FRAME_W, FRAME_H], np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    frame = cv2.warpPerspective(frame, m, (FRAME_W, FRAME_H), borderMode=cv2.BORDER_REPLICATE)
    corners = cv2.perspectiveTransform(corners.reshape(-1, 1, 2).astype(np.float32), m).reshape(-1, 2)
    return frame, corners


def build_scene(rng, card_paths, hard: bool = False):
    """Returns (frame, true_card_id, (click_x, click_y), quarter_turns, true_corners)."""
    frame = _playmat(rng, card_paths, sharp=hard)
    height = rng.uniform(0.15, 0.30) * FRAME_H
    target_path = rng.choice(card_paths)
    target = _load(target_path)
    tx, ty = FRAME_W / 2 + rng.uniform(-300, 300), FRAME_H / 2 + rng.uniform(-150, 150)

    # neighbours, roughly on a grid around the target
    for dx, dy in rng.sample([(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1)], rng.randint(2, 4)):
        other = _load(rng.choice(card_paths))
        if other is None:
            continue
        _place(
            frame,
            other,
            tx + dx * height * 0.95,
            ty + dy * height * 1.15,
            height,
            rng.choice([0, 0, 1, 2, 3]),
            rng.uniform(-8, 8),
            rng,
        )

    turns = rng.choice([0, 0, 0, 1, 2, 3])
    corners = _place(frame, target, tx, ty, height, turns, rng.uniform(-10, 10), rng)
    if hard:
        frame, corners = _camera_tilt(frame, corners, rng)
    frame = _camera(frame, rng)

    if hard:
        # click anywhere on the card, up to 10% from its edge
        u, v = rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)
        tl, tr, br, bl = corners
        click = (1 - v) * ((1 - u) * tl + u * tr) + v * ((1 - u) * bl + u * br)
    else:
        click = corners.mean(axis=0) + np.array([rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)]) * height
    return frame, target_path.stem, (int(click[0]), int(click[1])), turns, corners


def _iou(bbox, corners):
    """IoU between a predicted box and the true card's axis-aligned box."""
    tx1, ty1 = corners.min(axis=0)
    tx2, ty2 = corners.max(axis=0)
    x1, y1, x2, y2 = bbox
    iw = max(0.0, min(x2, tx2) - max(x1, tx1))
    ih = max(0.0, min(y2, ty2) - max(y1, ty1))
    inter = iw * ih
    union = (x2 - x1) * (y2 - y1) + (tx2 - tx1) * (ty2 - ty1) - inter
    return inter / union if union > 0 else 0.0


def _legacy_identify(classifier, image, abs_x, abs_y):
    """Previous behaviour: 3 large windows, one orientation, BGR passed as RGB."""
    h, w = image.shape[:2]
    best, best_conf = None, -1.0
    for scale in (0.25, 0.35, 0.50):
        ch = int(h * scale)
        cw = int(ch * 0.72)
        x1, y1 = max(0, abs_x - cw // 2), max(0, abs_y - ch // 2)
        crop = image[y1 : min(h, y1 + ch), x1 : min(w, x1 + cw)]
        if crop.size == 0:
            continue
        q = classifier.compute_embedding(crop, bgr=False)[None, :]
        sims = (classifier.store.embeddings @ q.T)[:, 0]
        order = np.argsort(sims)[::-1][:TOP_N_MATCHES]
        if sims[order[0]] > best_conf:
            best_conf = float(sims[order[0]])
            best = [classifier.store.card_ids[i] for i in order]
    return best or []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", type=int, default=60)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--save-examples", type=int, default=0)
    ap.add_argument(
        "--hard", action="store_true", help="Busy sharp playmat, click anywhere on the card, tilted camera."
    )
    ap.add_argument("--no-segmenter", action="store_true", help="Disable FastSAM (classic outline search only).")
    args = ap.parse_args(argv)

    store = EmbeddingStore(EMBEDDINGS_PATH, CARD_INDEX_PATH)
    classifier = SWUCardClassifier(store, device=DEVICE)
    catalog = classifier.catalog
    indexed = set(store.card_ids)
    card_paths = [p for p in sorted(Path(IMAGES_DIR).glob("*.jpg")) if p.stem in indexed]
    print(f"index: {store.num_cards} cards, catalog: {len(catalog.cards)}, images: {len(card_paths)}")

    segmenter = None
    if not args.no_segmenter:
        try:
            from card_segmenter import CardSegmenter

            segmenter = CardSegmenter()
        except Exception as e:  # pragma: no cover
            print(f"segmenter unavailable: {e}")
    recognizer = CardRecognizer(
        classifier=classifier,
        detector=SWUCardDetector(),
        segmenter=segmenter,
        top_n=TOP_N_MATCHES,
        multi_scale_ratios=MULTI_SCALE_RATIOS,
    )
    print(f"segmenter: {'FastSAM' if segmenter is not None else 'off'}, hard={args.hard}")

    def same_card(a, b):
        if catalog.canonical_id(a) == catalog.canonical_id(b):
            return True
        ca, cb = catalog.get(a), catalog.get(b)
        return bool(ca) and (ca.get("name"), ca.get("subtitle")) == (cb.get("name"), cb.get("subtitle"))

    rng = random.Random(args.seed)
    out_dir = Path(IMAGES_DIR).parent / "benchmark"
    stats = {
        "new": {"top1": 0, "top5": 0, "time": 0.0, "iou": 0.0, "tight": 0},
        "old": {"top1": 0, "top5": 0, "time": 0.0},
    }
    by_turn = {}
    failures = []

    for i in range(args.scenes):
        frame, truth, (cx, cy), turns, corners = build_scene(rng, card_paths, hard=args.hard)

        t0 = time.time()
        best = recognizer.identify(frame, cx, cy)
        stats["new"]["time"] += time.time() - t0
        ids = [m["card_id"] for m in best[0]] if best else []
        hit1 = bool(ids) and same_card(ids[0], truth)
        hit5 = any(same_card(c, truth) for c in ids)
        iou = float(_iou(best[1]["bbox"], corners)) if best else 0.0
        stats["new"]["iou"] += iou
        stats["new"]["tight"] += iou >= 0.8
        stats["new"]["top1"] += hit1
        stats["new"]["top5"] += hit5
        by_turn.setdefault(turns * 90, [0, 0])
        by_turn[turns * 90][0] += hit1
        by_turn[turns * 90][1] += 1
        if not hit1:
            failures.append(
                {
                    "truth": catalog.get(truth).get("name", truth),
                    "got": catalog.get(ids[0]).get("name", ids[0]) if ids else None,
                    "rotation": turns * 90,
                }
            )

        if args.compare:
            t0 = time.time()
            old_ids = _legacy_identify(classifier, frame, cx, cy)
            stats["old"]["time"] += time.time() - t0
            stats["old"]["top1"] += bool(old_ids) and same_card(old_ids[0], truth)
            stats["old"]["top5"] += any(same_card(c, truth) for c in old_ids)

        if i < args.save_examples:
            out_dir.mkdir(parents=True, exist_ok=True)
            vis = frame.copy()
            cv2.circle(vis, (cx, cy), 12, (0, 0, 255), 3)
            if best:
                x1, y1, x2, y2 = [int(v) for v in best[1]["bbox"]]
                cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 2)
                if best[1].get("quad"):
                    cv2.polylines(vis, [np.array(best[1]["quad"], np.int32)], True, (255, 0, 255), 2)
            cv2.imwrite(str(out_dir / f"scene_{i:02d}_{'ok' if hit1 else 'miss'}.jpg"), vis)

        if (i + 1) % 10 == 0:
            print(f"{i + 1}/{args.scenes} top1={stats['new']['top1'] / (i + 1):.0%}")

    n = args.scenes
    report = {
        "scenes": n,
        "new": {
            "top1": stats["new"]["top1"] / n,
            "top5": stats["new"]["top5"] / n,
            "avg_seconds": stats["new"]["time"] / n,
            "card_box_iou": stats["new"]["iou"] / n,
            "box_fits_card(iou>=0.8)": stats["new"]["tight"] / n,
        },
        "by_rotation_top1": {k: v[0] / v[1] for k, v in sorted(by_turn.items())},
        "failures": failures[:15],
    }
    if args.compare:
        report["old"] = {
            "top1": stats["old"]["top1"] / n,
            "top5": stats["old"]["top5"] / n,
            "avg_seconds": stats["old"]["time"] / n,
        }
    print(json.dumps(report, indent=2, ensure_ascii=False, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
