import { Injectable, OnDestroy } from '@angular/core';
import { Observable, of, Subject } from 'rxjs';
import { catchError, map, switchMap, debounceTime } from 'rxjs/operators';
import { CardIdentifierService, ClassificationResponse } from './card-identifier.service';
import { SWUCardService } from '../swu-card.service';
import { ISWUCard } from '../../interfaces/swu-card.interface';
import { WebRTCService } from '../webRTC/web-rtc.service';
import { GameEvent } from '../../interfaces/IGame';

/**
 * Enhanced card data with detection metadata
 */
export interface EnhancedCardData extends ISWUCard {
  detectionConfidence?: number;
  classificationConfidence: number;
  allGuesses?: ISWUCard[];
  /** Side seen by the camera ("back" = leader unit side). */
  scannedSide?: 'front' | 'back';
  boundingBox?: {
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    /** Card outline (4 [x, y] frame-pixel corners), when available. */
    quad?: number[][];
  };
}

/** Builds the on-frame card box (plus outline, when the service found one). */
export function toBoundingBox(response: ClassificationResponse): NonNullable<EnhancedCardData['boundingBox']> {
  const box: NonNullable<EnhancedCardData['boundingBox']> = {
    x1: response.bbox.x1,
    y1: response.bbox.y1,
    x2: response.bbox.x2,
    y2: response.bbox.y2,
  };
  if (Array.isArray(response.quad) && response.quad.length === 4) {
    box.quad = response.quad;
  }
  return box;
}

/**
 * Shows the side the camera saw. For a leader scanned on its unit side the
 * back image becomes the main image (front kept as the flip side).
 */
export function applyScannedSide(card: EnhancedCardData, response: ClassificationResponse): EnhancedCardData {
  const side = response.detected_side || response.top_matches?.[0]?.side || 'front';
  const anyCard = card as any;
  if (side !== 'back') {
    return { ...card, scannedSide: 'front' } as EnhancedCardData;
  }
  const back = anyCard.backImageUrl || response.top_matches?.[0]?.card_data?.front_image_url;
  if (!back) {
    return { ...card, scannedSide: 'back' } as EnhancedCardData;
  }
  const front = anyCard.frontImageUrl || card.image_uris?.normal || '';
  return {
    ...card,
    scannedSide: 'back',
    image_uris: { small: back, normal: back, large: back },
    frontImageUrl: back,
    backImageUrl: front,
  } as EnhancedCardData;
}

/**
 * Result of card detection and metadata fetching
 */
export interface CardDetectionResult {
  success: boolean;
  card?: EnhancedCardData;
  error?: string;
  usedFallback?: boolean;
}

/**
 * Service that integrates Card_Identifier detection with Signaller metadata fetching.
 * Implements caching to avoid repeated API calls for the same cards.
 */
@Injectable({
  providedIn: 'root',
})
export class CardMetadataIntegrationService implements OnDestroy {
  private detectionCache: Map<string, { card: EnhancedCardData; timestamp: number }> = new Map();
  private cacheExpiry: number = 300000; // 5 minutes in milliseconds

  // Debouncing for card detection synchronization
  private cardDetectionSubject = new Subject<EnhancedCardData>();
  private debounceTime: number = 500; // 500ms debounce to prevent spam

  constructor(
    private cardIdentifier: CardIdentifierService,
    private swuCardService: SWUCardService,
    private webRTCService: WebRTCService,
  ) {
    // Setup debounced card detection synchronization
    this.setupCardDetectionSync();
  }

  /**
   * Setup debounced card detection synchronization via WebSocket.
   * This prevents spam by debouncing rapid card detections.
   */
  private setupCardDetectionSync(): void {
    this.cardDetectionSubject.pipe(debounceTime(this.debounceTime)).subscribe((card: EnhancedCardData) => {
      this.syncCardDetection(card);
    });
  }

  /**
   * Sync detected card to other players in the room via WebSocket.
   * Emits a ShareCard event that will be broadcast to all connected players.
   *
   * @param card The detected card to sync
   */
  private syncCardDetection(card: EnhancedCardData): void {
    if (!this.webRTCService.socket) {
      console.warn('Cannot sync card detection: WebSocket not connected');
      return;
    }

    // Emit ShareCard event via WebSocket
    this.webRTCService.sendGameEvent({
      event: GameEvent.ShareCard,
      payload: card,
    });
  }

  /**
   * Detect and classify a card at click coordinates, then fetch full metadata.
   * Uses cache to avoid repeated fetches for the same card.
   * Automatically syncs detected card to other players via WebSocket (with debouncing).
   *
   * @param imageFile The captured frame as a File or Blob
   * @param x Normalized x coordinate (0-1)
   * @param y Normalized y coordinate (0-1)
   * @param syncToPlayers Whether to broadcast the detected card to the room. Default false:
   *   players share explicitly from the history panel.
   * @returns Observable of CardDetectionResult
   */
  detectAndFetchMetadata(
    imageFile: File | Blob,
    x: number,
    y: number,
    syncToPlayers: boolean = false,
  ): Observable<CardDetectionResult> {
    return this.cardIdentifier.classifyCard(imageFile, x, y).pipe(
      switchMap((response: ClassificationResponse) => {
        if (!response || !response.detected_card_id) {
          return of({
            success: false,
            // i18n key: shown as "card not recognised, click on the card".
            error: 'alerts.cardNotRecognized',
          });
        }

        const cardId = response.detected_card_id;

        // Check cache first
        const cached = this.getCached(cardId);
        if (cached) {
          // Update detection metadata from current detection
          const updatedCard: EnhancedCardData = applyScannedSide(
            {
              ...cached,
              detectionConfidence: response.detection_confidence,
              classificationConfidence: response.classification_confidence,
              boundingBox: toBoundingBox(response),
            },
            response,
          );

          // Sync to other players if enabled
          if (syncToPlayers) {
            this.cardDetectionSubject.next(updatedCard);
          }

          return of({
            success: true,
            card: updatedCard,
            usedFallback: false,
          });
        }

        // Fetch from Signaller
        return this.swuCardService.getCardById(cardId).pipe(
          map((cardData) => {
            if (cardData) {
              // Merge card data with detection metadata
              const baseCard: EnhancedCardData = {
                ...cardData,
                detectionConfidence: response.detection_confidence,
                classificationConfidence: response.classification_confidence,
                allGuesses: response.top_matches.map((m) => ({
                  ...m.card_data,
                  classificationConfidence: m.confidence,
                })),
                boundingBox: toBoundingBox(response),
              };

              // Cache the card as returned (front first); the scanned side is applied per detection.
              this.setCached(cardId, baseCard);
              const enhancedCard = applyScannedSide(baseCard, response);

              // Sync to other players if enabled
              if (syncToPlayers) {
                this.cardDetectionSubject.next(enhancedCard);
              }

              return {
                success: true,
                card: enhancedCard,
                usedFallback: false,
              };
            } else {
              // Fallback to card_data from Card_Identifier
              const fallbackResult = this.createFallbackResult(response);

              // Sync to other players if enabled and fallback succeeded
              if (syncToPlayers && fallbackResult.success && fallbackResult.card) {
                this.cardDetectionSubject.next(fallbackResult.card);
              }

              return fallbackResult;
            }
          }),
          catchError((error) => {
            console.error('Error fetching card metadata from Signaller:', error);
            // Fallback to card_data from Card_Identifier
            const fallbackResult = this.createFallbackResult(response);

            // Sync to other players if enabled and fallback succeeded
            if (syncToPlayers && fallbackResult.success && fallbackResult.card) {
              this.cardDetectionSubject.next(fallbackResult.card);
            }

            return of(fallbackResult);
          }),
        );
      }),
      catchError((error) => {
        console.error('Error during card detection:', error);
        return of({
          success: false,
          // Still busy after the automatic retry: say so (it is not a recognition failure)
          error: CardIdentifierService.isBusy(error) ? 'alerts.recognitionBusy' : 'alerts.cardDetectionFailed',
        });
      }),
    );
  }

  /**
   * Create a fallback result using card_data from Card_Identifier response
   */
  private createFallbackResult(response: ClassificationResponse): CardDetectionResult {
    const fallbackCard = response.top_matches[0]?.card_data;

    if (fallbackCard) {
      const enhancedCard: EnhancedCardData = applyScannedSide(
        {
          ...fallbackCard,
          id: response.detected_card_id || fallbackCard.id,
          detectionConfidence: response.detection_confidence,
          classificationConfidence: response.classification_confidence,
          allGuesses: response.top_matches.map((m) => ({
            ...m.card_data,
            classificationConfidence: m.confidence,
          })),
          boundingBox: toBoundingBox(response),
        },
        response,
      );

      return {
        success: true,
        card: enhancedCard,
        usedFallback: true,
      };
    } else {
      return {
        success: false,
        error: 'alerts.cardDetectionFailed',
      };
    }
  }

  /**
   * Get card from cache if available and not expired
   */
  private getCached(cardId: string): EnhancedCardData | null {
    const cached = this.detectionCache.get(cardId);
    if (!cached) {
      return null;
    }

    const now = Date.now();
    if (now - cached.timestamp > this.cacheExpiry) {
      this.detectionCache.delete(cardId);
      return null;
    }

    return cached.card;
  }

  /**
   * Store card in cache with timestamp
   */
  private setCached(cardId: string, card: EnhancedCardData): void {
    this.detectionCache.set(cardId, {
      card,
      timestamp: Date.now(),
    });
  }

  /**
   * Clear all cached cards
   */
  clearCache(): void {
    this.detectionCache.clear();
  }

  /**
   * Remove expired entries from cache
   */
  cleanupCache(): void {
    const now = Date.now();
    const keysToDelete: string[] = [];

    this.detectionCache.forEach((value, key) => {
      if (now - value.timestamp > this.cacheExpiry) {
        keysToDelete.push(key);
      }
    });

    keysToDelete.forEach((key) => this.detectionCache.delete(key));
  }

  /**
   * Get cache statistics
   */
  getCacheStats(): { size: number; expiry: number } {
    return {
      size: this.detectionCache.size,
      expiry: this.cacheExpiry,
    };
  }

  /**
   * Set the debounce time for card detection synchronization.
   * Lower values = more responsive but more network traffic.
   * Higher values = less network traffic but less responsive.
   *
   * @param milliseconds Debounce time in milliseconds (default: 500ms)
   */
  setDebounceTime(milliseconds: number): void {
    if (milliseconds < 0) {
      console.warn('Debounce time must be non-negative, using default 500ms');
      this.debounceTime = 500;
    } else {
      this.debounceTime = milliseconds;
    }
  }

  /**
   * Get current debounce time
   */
  getDebounceTime(): number {
    return this.debounceTime;
  }

  /**
   * Cleanup resources when service is destroyed
   */
  ngOnDestroy(): void {
    this.cardDetectionSubject.complete();
  }
}
