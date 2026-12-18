import { elementToFrame, frameToElement, VideoLayout } from './video-coords';

describe('video-coords', () => {
  const base = { elementWidth: 800, elementHeight: 800, videoWidth: 1600, videoHeight: 900 };

  it('cover: the element center is the frame center and edges are cropped', () => {
    const l: VideoLayout = { ...base, fit: 'cover' };
    const c = elementToFrame(400, 400, l);
    expect(c.x).toBeCloseTo(800, 6);
    expect(c.y).toBeCloseTo(450, 6);
    // Left edge of the element is well inside the frame (crop), not x=0.
    expect(elementToFrame(0, 400, l).x).toBeGreaterThan(300);
  });

  it('contain: letterbox bars map outside the frame', () => {
    const l: VideoLayout = { ...base, fit: 'contain' };
    expect(elementToFrame(400, 0, l).y).toBeLessThan(0);
    expect(elementToFrame(0, 400, l).x).toBeCloseTo(0, 6);
  });

  it('round-trips for every fit', () => {
    for (const fit of ['cover', 'contain', 'fill'] as const) {
      const l: VideoLayout = { ...base, fit };
      const e = frameToElement(1234, 567, l);
      const f = elementToFrame(e.x, e.y, l);
      expect(f.x).toBeCloseTo(1234, 6);
      expect(f.y).toBeCloseTo(567, 6);
    }
  });
});
