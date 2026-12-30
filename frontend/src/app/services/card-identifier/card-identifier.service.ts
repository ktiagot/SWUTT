import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, interval, Subject, throwError, timer } from 'rxjs';
import { retry, switchMap, takeUntil } from 'rxjs/operators';
import { environment } from '../../../environments/environment';

export interface BoundingBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface Detection {
  bbox: BoundingBox;
  confidence: number;
  class_id: number;
  class_name: string;
}

export interface DetectionResponse {
  num_detected: number;
  detections: Detection[];
  processing_time_ms: number;
}

export interface ClassificationMatch {
  card_id: string;
  confidence: number;
  rank: number;
  meets_threshold: boolean;
  card_data: any;
  side?: 'front' | 'back';
}

export interface ClassificationResponse {
  detected_card_id: string;
  detection_confidence: number;
  classification_confidence: number;
  top_matches: ClassificationMatch[];
  bbox: BoundingBox;
  /** Card outline as 4 [x, y] frame-pixel corners when the card shape was found. */
  quad?: number[][] | null;
  processing_time_ms: number;
  warning?: string;
  /** "artwork_verified" when SIFT feature matching confirmed the card, else "artwork". */
  method?: 'artwork' | 'artwork_verified';
  /** Side of the card that was scanned: "back" = leader unit side. */
  detected_side?: 'front' | 'back';
}

@Injectable({
  providedIn: 'root',
})
export class CardIdentifierService {
  private pollingSubject = new Subject<void>();

  constructor(private http: HttpClient) {}

  /**
   * Detect all cards in an image frame
   */
  public detectCards(imageFile: File | Blob): Observable<DetectionResponse> {
    const formData = new FormData();
    formData.append('file', imageFile);

    const url = `${environment.cardIdentifierUrl}/detect`;
    return this.http.post<DetectionResponse>(url, formData);
  }

  /**
   * Classify a specific card based on click coordinates
   */
  public classifyCard(imageFile: File | Blob, x: number, y: number): Observable<ClassificationResponse> {
    const formData = new FormData();
    formData.append('file', imageFile);
    formData.append('x', x.toString());
    formData.append('y', y.toString());

    const url = `${environment.cardIdentifierUrl}/classify`;
    // "Busy" (503 detail "busy"): the server is recognising other cards; try once more
    // after the wait it suggests (Retry-After), then give up with the busy error.
    return this.http.post<ClassificationResponse>(url, formData).pipe(
      retry({
        count: 1,
        delay: (error: unknown) => {
          if (!CardIdentifierService.isBusy(error)) {
            return throwError(() => error);
          }
          const seconds = Number((error as HttpErrorResponse).headers?.get('Retry-After')) || 3;
          return timer(Math.min(10, Math.max(1, seconds)) * 1000);
        },
      }),
    );
  }

  /** The recognition server refused the click because it is full ("busy", 503). */
  static isBusy(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 503 && error.error?.detail === 'busy';
  }

  /**
   * Detect and classify all cards in an image
   */
  public detectAndClassifyAll(imageFile: File | Blob): Observable<any> {
    const formData = new FormData();
    formData.append('file', imageFile);

    const url = `${environment.cardIdentifierUrl}/detect-and-classify-all`;
    return this.http.post<any>(url, formData);
  }

  /**
   * Check if the Card Identifier service is healthy
   */
  public healthCheck(): Observable<any> {
    const url = `${environment.cardIdentifierUrl}/health`;
    return this.http.get<any>(url);
  }

  /**
   * Start polling for card detection from camera frames
   * @param getFrameFn Function that returns the current camera frame as Blob
   * @param intervalMs Polling interval in milliseconds (default: 1000ms)
   * @returns Observable that emits detection results
   */
  public startFramePolling(getFrameFn: () => Blob | null, intervalMs: number = 1000): Observable<DetectionResponse> {
    return interval(intervalMs).pipe(
      takeUntil(this.pollingSubject),
      switchMap(() => {
        const frame = getFrameFn();
        if (frame) {
          return this.detectCards(frame);
        }
        // Return empty result if no frame available
        return new Observable<DetectionResponse>((observer) => {
          observer.next({
            num_detected: 0,
            detections: [],
            processing_time_ms: 0,
          });
          observer.complete();
        });
      }),
    );
  }

  /**
   * Stop frame polling
   */
  public stopFramePolling(): void {
    this.pollingSubject.next();
  }

  /**
   * Transcribe audio (existing method)
   */
  public transcribe(audioBlob: Blob): Observable<any> {
    const formData = new FormData();
    formData.append('audio', audioBlob);

    return this.http.post<{ transcript: string }>(`${environment.socketUrl}/transcribe`, formData);
  }
}
