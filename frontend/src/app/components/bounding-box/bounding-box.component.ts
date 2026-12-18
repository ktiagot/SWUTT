import { NgIf, NgStyle } from '@angular/common';
import { Component, Input, OnChanges, OnDestroy, SimpleChanges } from '@angular/core';
import { frameToElement, readVideoLayout, VideoLayout } from '../../utils/video-coords';

/** Card location in frame pixels, as returned by the card identifier. */
export interface FrameBoundingBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  /** Optional card outline: 4 [x, y] corners (follows rotation/tilt). */
  quad?: number[][];
}

/**
 * Briefly outlines the identified card on top of the video. Coordinates come
 * in frame pixels and are mapped to the element, honouring object-fit.
 */
@Component({
  selector: 'app-bounding-box',
  standalone: true,
  imports: [NgIf, NgStyle],
  templateUrl: './bounding-box.component.html',
  styleUrl: './bounding-box.component.css',
})
export class BoundingBoxComponent implements OnChanges, OnDestroy {
  @Input() boundingBox!: FrameBoundingBox;
  @Input() videoElement!: HTMLVideoElement;

  boundingBoxVisible = true;
  boxOpacity = 1;

  /** Axis-aligned box in element px (used when no outline is available). */
  box = { top: 0, left: 0, width: 0, height: 0 };
  /** SVG polygon points in element px, or null. */
  polygonPoints: string | null = null;
  overlaySize = { width: 0, height: 0 };

  private timers: ReturnType<typeof setTimeout>[] = [];

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['boundingBox'] && this.boundingBox && this.videoElement) {
      const layout = readVideoLayout(this.videoElement);
      if (!layout.videoWidth || !layout.videoHeight) {
        return;
      }
      this.project(layout);
      this.showBoundingBox();
    }
  }

  ngOnDestroy(): void {
    this.timers.forEach(clearTimeout);
  }

  /** Maps the frame-space box/outline to element space. */
  project(layout: VideoLayout): void {
    const b = this.boundingBox;
    const p1 = frameToElement(b.x1, b.y1, layout);
    const p2 = frameToElement(b.x2, b.y2, layout);
    this.box = { top: p1.y, left: p1.x, width: p2.x - p1.x, height: p2.y - p1.y };
    this.overlaySize = { width: layout.elementWidth, height: layout.elementHeight };

    const quad = b.quad;
    this.polygonPoints =
      Array.isArray(quad) && quad.length === 4
        ? quad
            .map(([x, y]) => frameToElement(x, y, layout))
            .map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`)
            .join(' ')
        : null;
  }

  private showBoundingBox() {
    this.timers.forEach(clearTimeout);
    this.boundingBoxVisible = true;
    this.boxOpacity = 1;
    this.timers = [
      setTimeout(() => {
        this.boxOpacity = 0;
      }, 2000),
      setTimeout(() => {
        this.boundingBoxVisible = false;
      }, 2500),
    ];
  }
}
