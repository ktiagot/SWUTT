/**
 * Maps points between a <video> element's on-screen box and the pixels of its
 * video frame, honouring CSS `object-fit` (cover crops the frame, contain
 * letterboxes it, fill stretches it).
 *
 * The camera "flip" (scaleX(-1) on the element) is applied to both the display
 * and the captured canvas, so display coordinates and frame coordinates stay
 * aligned and no extra mirroring is needed here.
 */
export type ObjectFit = 'cover' | 'contain' | 'fill';

export interface VideoLayout {
  /** Rendered element size, CSS px. */
  elementWidth: number;
  elementHeight: number;
  /** Intrinsic frame size, px. */
  videoWidth: number;
  videoHeight: number;
  fit: ObjectFit;
}

interface Transform {
  scaleX: number;
  scaleY: number;
  offsetX: number;
  offsetY: number;
}

function transform(l: VideoLayout): Transform {
  if (l.fit === 'fill') {
    return { scaleX: l.elementWidth / l.videoWidth, scaleY: l.elementHeight / l.videoHeight, offsetX: 0, offsetY: 0 };
  }
  const sx = l.elementWidth / l.videoWidth;
  const sy = l.elementHeight / l.videoHeight;
  const scale = l.fit === 'cover' ? Math.max(sx, sy) : Math.min(sx, sy);
  return {
    scaleX: scale,
    scaleY: scale,
    offsetX: (l.elementWidth - l.videoWidth * scale) / 2,
    offsetY: (l.elementHeight - l.videoHeight * scale) / 2,
  };
}

/** Element-space point (CSS px) -> frame pixel. */
export function elementToFrame(x: number, y: number, l: VideoLayout): { x: number; y: number } {
  const t = transform(l);
  return { x: (x - t.offsetX) / t.scaleX, y: (y - t.offsetY) / t.scaleY };
}

/** Frame pixel -> element-space point (CSS px). */
export function frameToElement(x: number, y: number, l: VideoLayout): { x: number; y: number } {
  const t = transform(l);
  return { x: x * t.scaleX + t.offsetX, y: y * t.scaleY + t.offsetY };
}

function parseFit(value: string | null | undefined): ObjectFit {
  return value === 'cover' || value === 'fill' ? value : 'contain';
}

/** Reads the current layout of a live <video> element. */
export function readVideoLayout(video: HTMLVideoElement): VideoLayout {
  const rect = video.getBoundingClientRect();
  let fit: string | null = null;
  try {
    fit = getComputedStyle(video).objectFit;
  } catch {
    fit = null;
  }
  return {
    elementWidth: rect.width,
    elementHeight: rect.height,
    videoWidth: video.videoWidth,
    videoHeight: video.videoHeight,
    fit: parseFit(fit),
  };
}
