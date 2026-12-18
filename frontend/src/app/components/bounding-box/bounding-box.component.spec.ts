import { ComponentFixture, TestBed } from '@angular/core/testing';

import { BoundingBoxComponent } from './bounding-box.component';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';
import { VideoLayout } from '../../utils/video-coords';

describe('BoundingBoxComponent', () => {
  let component: BoundingBoxComponent;
  let fixture: ComponentFixture<BoundingBoxComponent>;

  // 1920x1080 frame shown object-cover in a 960x960 element: scale 0.889, 293px cropped each side.
  const cover: VideoLayout = {
    elementWidth: 960,
    elementHeight: 960,
    videoWidth: 1920,
    videoHeight: 1080,
    fit: 'cover',
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [BoundingBoxComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(BoundingBoxComponent);
    component = fixture.componentInstance;
    component.boundingBox = { x1: 0, y1: 0, x2: 10, y2: 10 };
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('maps the frame box through object-cover cropping', () => {
    component.boundingBox = { x1: 960, y1: 540, x2: 1060, y2: 680 };
    component.project(cover);
    const s = 960 / 1080;
    const off = (960 - 1920 * s) / 2;
    expect(component.box.left).toBeCloseTo(960 * s + off, 3);
    expect(component.box.top).toBeCloseTo(540 * s, 3);
    expect(component.box.width).toBeCloseTo(100 * s, 3);
    expect(component.polygonPoints).toBeNull();
  });

  it('builds an SVG polygon from the card outline', () => {
    component.boundingBox = {
      x1: 0,
      y1: 0,
      x2: 100,
      y2: 100,
      quad: [
        [10, 10],
        [110, 20],
        [100, 160],
        [0, 150],
      ],
    };
    component.project({ ...cover, fit: 'fill', videoWidth: 960, videoHeight: 960 });
    expect(component.polygonPoints).toBe('10.0,10.0 110.0,20.0 100.0,160.0 0.0,150.0');
  });
});
