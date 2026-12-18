import { Injectable } from '@angular/core';
import { Observable, Subject, interval } from 'rxjs';
import { switchMap, takeUntil, catchError } from 'rxjs/operators';
import { CardIdentifierService, DetectionResponse } from './card-identifier.service';

/**
 * Service for capturing video frames and sending them to Card Identifier
 */
@Injectable({
  providedIn: 'root',
})
export class FrameCaptureService {
  private stopPolling$ = new Subject<void>();
  private canvas: HTMLCanvasElement;
  private context: CanvasRenderingContext2D;

  constructor(private cardIdentifierService: CardIdentifierService) {
    // Create off-screen canvas for frame capture
    this.canvas = document.createElement('canvas');
    this.context = this.canvas.getContext('2d')!;
  }

  /**
   * Capture a single frame from a video element
   * @param videoElement The video element to capture from
   * @param quality JPEG quality (0-1), default 0.8
   * @returns Promise<Blob> The captured frame as a Blob
   */
  public captureFrame(videoElement: HTMLVideoElement, quality: number = 0.8): Promise<Blob | null> {
    return new Promise((resolve) => {
      if (!videoElement || videoElement.readyState < 2) {
        resolve(null);
        return;
      }

      // Set canvas size to match video
      this.canvas.width = videoElement.videoWidth;
      this.canvas.height = videoElement.videoHeight;

      // Draw current video frame to canvas
      this.context.drawImage(videoElement, 0, 0, this.canvas.width, this.canvas.height);

      // Convert canvas to blob
      this.canvas.toBlob((blob) => resolve(blob), 'image/jpeg', quality);
    });
  }

  /**
   * Capture a frame from a MediaStream
   * @param stream The MediaStream to capture from
   * @param quality JPEG quality (0-1), default 0.8
   * @returns Promise<Blob> The captured frame as a Blob
   */
  public captureFrameFromStream(stream: MediaStream, quality: number = 0.8): Promise<Blob | null> {
    return new Promise((resolve) => {
      if (!stream) {
        resolve(null);
        return;
      }

      const videoTrack = stream.getVideoTracks()[0];
      if (!videoTrack) {
        resolve(null);
        return;
      }

      // Create temporary video element
      const video = document.createElement('video');
      video.srcObject = stream;
      video.muted = true;
      video.playsInline = true;

      video.onloadedmetadata = () => {
        video.play();

        // Wait a bit for the video to start
        setTimeout(() => {
          this.captureFrame(video, quality).then((blob) => {
            video.pause();
            video.srcObject = null;
            resolve(blob);
          });
        }, 100);
      };

      video.onerror = () => {
        resolve(null);
      };
    });
  }

  /**
   * Start continuous frame capture and detection
   * @param videoElement The video element to capture from
   * @param intervalMs Interval between captures in milliseconds (default: 1000ms)
   * @param quality JPEG quality (0-1), default 0.8
   * @returns Observable<DetectionResponse> Stream of detection results
   */
  public startContinuousDetection(
    videoElement: HTMLVideoElement,
    intervalMs: number = 1000,
    quality: number = 0.8,
  ): Observable<DetectionResponse> {
    return interval(intervalMs).pipe(
      takeUntil(this.stopPolling$),
      switchMap(async () => {
        const frame = await this.captureFrame(videoElement, quality);
        if (frame) {
          const result = await this.cardIdentifierService.detectCards(frame).toPromise();
          return (
            result || {
              num_detected: 0,
              detections: [],
              processing_time_ms: 0,
            }
          );
        }
        return {
          num_detected: 0,
          detections: [],
          processing_time_ms: 0,
        };
      }),
      catchError((error) => {
        console.error('Frame detection error:', error);
        return [
          {
            num_detected: 0,
            detections: [],
            processing_time_ms: 0,
          },
        ];
      }),
    );
  }

  /**
   * Start continuous frame capture from MediaStream
   * @param stream The MediaStream to capture from
   * @param intervalMs Interval between captures in milliseconds (default: 1000ms)
   * @param quality JPEG quality (0-1), default 0.8
   * @returns Observable<DetectionResponse> Stream of detection results
   */
  public startContinuousDetectionFromStream(
    stream: MediaStream,
    intervalMs: number = 1000,
    quality: number = 0.8,
  ): Observable<DetectionResponse> {
    return interval(intervalMs).pipe(
      takeUntil(this.stopPolling$),
      switchMap(async () => {
        const frame = await this.captureFrameFromStream(stream, quality);
        if (frame) {
          const result = await this.cardIdentifierService.detectCards(frame).toPromise();
          return (
            result || {
              num_detected: 0,
              detections: [],
              processing_time_ms: 0,
            }
          );
        }
        return {
          num_detected: 0,
          detections: [],
          processing_time_ms: 0,
        };
      }),
      catchError((error) => {
        console.error('Frame detection error:', error);
        return [
          {
            num_detected: 0,
            detections: [],
            processing_time_ms: 0,
          },
        ];
      }),
    );
  }

  /**
   * Stop continuous detection
   */
  public stopContinuousDetection(): void {
    this.stopPolling$.next();
  }

  /**
   * Detect and classify a card at specific coordinates
   * @param videoElement The video element to capture from
   * @param x Normalized x-coordinate (0-1)
   * @param y Normalized y-coordinate (0-1)
   * @param quality JPEG quality (0-1), default 0.8
   * @returns Promise with classification result
   */
  public async detectAndClassifyAtPoint(
    videoElement: HTMLVideoElement,
    x: number,
    y: number,
    quality: number = 0.8,
  ): Promise<any> {
    const frame = await this.captureFrame(videoElement, quality);
    if (!frame) {
      throw new Error('Failed to capture frame');
    }

    return this.cardIdentifierService.classifyCard(frame, x, y).toPromise();
  }

  /**
   * Detect and classify all cards in current frame
   * @param videoElement The video element to capture from
   * @param quality JPEG quality (0-1), default 0.8
   * @returns Promise with all detected and classified cards
   */
  public async detectAndClassifyAll(videoElement: HTMLVideoElement, quality: number = 0.8): Promise<any> {
    const frame = await this.captureFrame(videoElement, quality);
    if (!frame) {
      throw new Error('Failed to capture frame');
    }

    return this.cardIdentifierService.detectAndClassifyAll(frame).toPromise();
  }
}
