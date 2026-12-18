import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { CardMetadataIntegrationService } from './card-metadata-integration.service';
import { CardIdentifierService, ClassificationResponse } from './card-identifier.service';
import { SWUCardService } from '../swu-card.service';
import { WebRTCService } from '../webRTC/web-rtc.service';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../../interfaces/swu-card.interface';
import { GameEvent } from '../../interfaces/IGame';

describe('CardMetadataIntegrationService', () => {
  let service: CardMetadataIntegrationService;
  let cardIdentifierService: jasmine.SpyObj<CardIdentifierService>;
  let swuCardService: jasmine.SpyObj<SWUCardService>;
  let webRTCService: jasmine.SpyObj<WebRTCService>;

  const mockClassificationResponse: ClassificationResponse = {
    detected_card_id: 'SOR_001',
    detection_confidence: 0.95,
    classification_confidence: 0.92,
    top_matches: [
      {
        card_id: 'SOR_001',
        confidence: 0.92,
        rank: 1,
        meets_threshold: true,
        card_data: {
          id: 'SOR_001',
          name: 'Luke Skywalker',
          type: SWUCardType.Unit,
          aspects: [SWUAspect.Heroism],
          cost: 7,
          power: 6,
          hp: 7,
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Legendary,
          collector_number: '001',
          image_uris: {
            small: 'https://example.com/small.jpg',
            normal: 'https://example.com/normal.jpg',
            large: 'https://example.com/large.jpg',
          },
        },
      },
    ],
    bbox: { x1: 100, y1: 100, x2: 200, y2: 300 },
    processing_time_ms: 150,
  };

  const mockSWUCard: ISWUCard = {
    id: 'SOR_001',
    name: 'Luke Skywalker',
    subtitle: 'Jedi Knight',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Heroism],
    cost: 7,
    power: 6,
    hp: 7,
    traits: ['Jedi', 'Rebel'],
    abilities: ['When Played: Ready a resource'],
    set: 'SOR',
    set_name: 'Spark of Rebellion',
    rarity: SWURarity.Legendary,
    collector_number: '001',
    image_uris: {
      small: 'https://example.com/small.jpg',
      normal: 'https://example.com/normal.jpg',
      large: 'https://example.com/large.jpg',
    },
    unique: true,
  };

  beforeEach(() => {
    const cardIdentifierSpy = jasmine.createSpyObj('CardIdentifierService', ['classifyCard']);
    const swuCardSpy = jasmine.createSpyObj('SWUCardService', ['getCardById']);
    const webRTCSpy = jasmine.createSpyObj('WebRTCService', ['sendGameEvent'], { socket: {} });

    TestBed.configureTestingModule({
      providers: [
        CardMetadataIntegrationService,
        { provide: CardIdentifierService, useValue: cardIdentifierSpy },
        { provide: SWUCardService, useValue: swuCardSpy },
        { provide: WebRTCService, useValue: webRTCSpy },
      ],
    });

    service = TestBed.inject(CardMetadataIntegrationService);
    cardIdentifierService = TestBed.inject(CardIdentifierService) as jasmine.SpyObj<CardIdentifierService>;
    swuCardService = TestBed.inject(SWUCardService) as jasmine.SpyObj<SWUCardService>;
    webRTCService = TestBed.inject(WebRTCService) as jasmine.SpyObj<WebRTCService>;
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('should detect and fetch metadata successfully', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
    swuCardService.getCardById.and.returnValue(of(mockSWUCard));

    const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

    service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe((result) => {
      expect(result.success).toBe(true);
      expect(result.card).toBeDefined();
      expect(result.card?.name).toBe('Luke Skywalker');
      expect(result.card?.classificationConfidence).toBe(0.92);
      expect(result.card?.boundingBox).toEqual({ x1: 100, y1: 100, x2: 200, y2: 300 });
      expect(result.usedFallback).toBe(false);
      done();
    });
  });

  it('shows the scanned back side (leader unit) as the main image', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of({ ...mockClassificationResponse, detected_side: 'back' }));
    swuCardService.getCardById.and.returnValue(
      of({ ...mockSWUCard, frontImageUrl: 'front.png', backImageUrl: 'back.png' } as any),
    );

    service.detectAndFetchMetadata(new Blob(['x'], { type: 'image/jpeg' }), 0.5, 0.5).subscribe((result) => {
      const card: any = result.card;
      expect(card.scannedSide).toBe('back');
      expect(card.image_uris.normal).toBe('back.png');
      expect(card.frontImageUrl).toBe('back.png');
      expect(card.backImageUrl).toBe('front.png');
      done();
    });
  });

  it('does not broadcast detections to the room by default', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
    swuCardService.getCardById.and.returnValue(of(mockSWUCard));
    service.detectAndFetchMetadata(new Blob(['x'], { type: 'image/jpeg' }), 0.5, 0.5).subscribe(() => {
      setTimeout(() => {
        expect((service as any).webRTCService.sendGameEvent).not.toHaveBeenCalled();
        done();
      }, 600);
    });
  });

  it('should pass the card outline (quad) through to the bounding box', (done) => {
    const quad = [
      [100, 110],
      [200, 100],
      [210, 300],
      [95, 305],
    ];
    cardIdentifierService.classifyCard.and.returnValue(of({ ...mockClassificationResponse, quad }));
    swuCardService.getCardById.and.returnValue(of(mockSWUCard));

    service.detectAndFetchMetadata(new Blob(['x'], { type: 'image/jpeg' }), 0.5, 0.5).subscribe((result) => {
      expect(result.card?.boundingBox?.quad).toEqual(quad);
      done();
    });
  });

  it('should use fallback when Signaller returns null', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
    swuCardService.getCardById.and.returnValue(of(null));

    const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

    service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe((result) => {
      expect(result.success).toBe(true);
      expect(result.card).toBeDefined();
      expect(result.card?.name).toBe('Luke Skywalker');
      expect(result.usedFallback).toBe(true);
      done();
    });
  });

  it('should use fallback when Signaller throws error', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
    swuCardService.getCardById.and.returnValue(throwError(() => new Error('Network error')));

    const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

    service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe((result) => {
      expect(result.success).toBe(true);
      expect(result.card).toBeDefined();
      expect(result.usedFallback).toBe(true);
      done();
    });
  });

  it('should return error when no card detected', (done) => {
    const emptyResponse: ClassificationResponse = {
      ...mockClassificationResponse,
      detected_card_id: '',
      top_matches: [],
    };
    cardIdentifierService.classifyCard.and.returnValue(of(emptyResponse));

    const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

    service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe((result) => {
      expect(result.success).toBe(false);
      expect(result.error).toBe('alerts.cardNotRecognized');
      done();
    });
  });

  it('should cache card data', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
    swuCardService.getCardById.and.returnValue(of(mockSWUCard));

    const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

    // First call
    service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe(() => {
      expect(swuCardService.getCardById).toHaveBeenCalledTimes(1);

      // Second call - should use cache
      service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe((result) => {
        expect(result.success).toBe(true);
        expect(swuCardService.getCardById).toHaveBeenCalledTimes(1); // Still 1, not called again
        done();
      });
    });
  });

  it('should clear cache', () => {
    service.clearCache();
    const stats = service.getCacheStats();
    expect(stats.size).toBe(0);
  });

  it('should cleanup expired cache entries', (done) => {
    cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
    swuCardService.getCardById.and.returnValue(of(mockSWUCard));

    const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

    service.detectAndFetchMetadata(mockBlob, 0.5, 0.5).subscribe(() => {
      const statsBefore = service.getCacheStats();
      expect(statsBefore.size).toBe(1);

      service.cleanupCache();
      const statsAfter = service.getCacheStats();
      expect(statsAfter.size).toBe(1); // Not expired yet

      done();
    });
  });

  describe('Card Detection Synchronization', () => {
    it('should sync detected card to other players via WebSocket', (done) => {
      cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
      swuCardService.getCardById.and.returnValue(of(mockSWUCard));

      const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

      service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe((result) => {
        expect(result.success).toBe(true);

        // Wait for debounce (500ms + buffer)
        setTimeout(() => {
          expect(webRTCService.sendGameEvent).toHaveBeenCalledWith(
            jasmine.objectContaining({
              event: GameEvent.ShareCard,
              payload: jasmine.objectContaining({
                name: 'Luke Skywalker',
                id: 'SOR_001',
              }),
            }),
          );
          done();
        }, 600);
      });
    });

    it('should not sync when syncToPlayers is false', (done) => {
      cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
      swuCardService.getCardById.and.returnValue(of(mockSWUCard));

      const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

      service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, false).subscribe((result) => {
        expect(result.success).toBe(true);

        // Wait for debounce period
        setTimeout(() => {
          expect(webRTCService.sendGameEvent).not.toHaveBeenCalled();
          done();
        }, 600);
      });
    });

    it('should debounce multiple rapid detections', (done) => {
      cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
      swuCardService.getCardById.and.returnValue(of(mockSWUCard));

      const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

      // Trigger 3 rapid detections
      service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe();

      setTimeout(() => {
        service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe();
      }, 100);

      setTimeout(() => {
        service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe();
      }, 200);

      // Wait for debounce period
      setTimeout(() => {
        // Should only sync once due to debouncing
        expect(webRTCService.sendGameEvent).toHaveBeenCalledTimes(1);
        done();
      }, 800);
    });

    it('should not sync when WebSocket is not connected', (done) => {
      // Set socket to null to simulate disconnected state
      Object.defineProperty(webRTCService, 'socket', { value: null, writable: true });

      cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
      swuCardService.getCardById.and.returnValue(of(mockSWUCard));

      const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

      service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe((result) => {
        expect(result.success).toBe(true);

        // Wait for debounce period
        setTimeout(() => {
          expect(webRTCService.sendGameEvent).not.toHaveBeenCalled();
          done();
        }, 600);
      });
    });

    it('should allow configuring debounce time', () => {
      service.setDebounceTime(1000);
      expect(service.getDebounceTime()).toBe(1000);

      service.setDebounceTime(250);
      expect(service.getDebounceTime()).toBe(250);
    });

    it('should use default debounce time for negative values', () => {
      service.setDebounceTime(-100);
      expect(service.getDebounceTime()).toBe(500); // Default value
    });

    it('should sync from cache when card is cached', (done) => {
      cardIdentifierService.classifyCard.and.returnValue(of(mockClassificationResponse));
      swuCardService.getCardById.and.returnValue(of(mockSWUCard));

      const mockBlob = new Blob(['test'], { type: 'image/jpeg' });

      // First detection - caches the card
      service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe(() => {
        // Clear the spy call count
        webRTCService.sendGameEvent.calls.reset();

        // Second detection - should use cache and still sync
        service.detectAndFetchMetadata(mockBlob, 0.5, 0.5, true).subscribe((result) => {
          expect(result.success).toBe(true);
          expect(swuCardService.getCardById).toHaveBeenCalledTimes(1); // Only called once

          // Wait for debounce
          setTimeout(() => {
            expect(webRTCService.sendGameEvent).toHaveBeenCalledTimes(1);
            done();
          }, 600);
        });
      });
    });
  });
});
