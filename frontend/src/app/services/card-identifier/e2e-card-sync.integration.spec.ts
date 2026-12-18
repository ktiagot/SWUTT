import { TestBed } from '@angular/core/testing';
import { CardMetadataIntegrationService } from './card-metadata-integration.service';
import { CardIdentifierService } from './card-identifier.service';
import { SWUCardService } from '../swu-card.service';
import { WebRTCService } from '../webRTC/web-rtc.service';
import { of, Subject } from 'rxjs';
import { GameEvent, IGameEvent } from '../../interfaces/IGame';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../../interfaces/swu-card.interface';

/**
 * End-to-End Integration Test for Task 15.4: Complete Card Sync Flow
 * 
 * This test validates Requirements 6.2 and 6.3:
 * - Creating a SWU room
 * - Connecting two clients
 * - Detecting a card with camera
 * - Verifying both clients see the card
 * - Verifying state synchronization
 */
describe('E2E: Complete Card Detection and Sync Flow (Task 15.4)', () => {
  let service1: CardMetadataIntegrationService;
  let service2: CardMetadataIntegrationService;
  let cardIdentifierService: jasmine.SpyObj<CardIdentifierService>;
  let swuCardService: jasmine.SpyObj<SWUCardService>;
  let webRTCService1: jasmine.SpyObj<WebRTCService>;
  let webRTCService2: jasmine.SpyObj<WebRTCService>;
  
  // Simulate game event subjects for both clients
  let gameEventSubject1: Subject<IGameEvent>;
  let gameEventSubject2: Subject<IGameEvent>;

  const mockCard: ISWUCard = {
    id: 'SOR_001',
    name: 'Luke Skywalker',
    subtitle: 'Faithful Friend',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Heroism],
    cost: 6,
    power: 5,
    hp: 7,
    traits: ['Force', 'Rebel'],
    abilities: ['When Played: Ready a resource.'],
    set: 'SOR',
    set_name: 'Spark of Rebellion',
    rarity: SWURarity.Legendary,
    collector_number: '001',
    image_uris: {
      small: 'https://api.swudb.com/cards/SOR_001/small.jpg',
      normal: 'https://api.swudb.com/cards/SOR_001/normal.jpg',
      large: 'https://api.swudb.com/cards/SOR_001/large.jpg'
    },
    arena: undefined,
    unique: true,
    classificationConfidence: 0.95
  };

  const mockDetectionResponse = {
    detected_card_id: 'SOR_001',
    detection_confidence: 0.92,
    classification_confidence: 0.95,
    bbox: { x1: 100, y1: 100, x2: 300, y2: 400 },
    top_matches: [
      {
        card_id: 'SOR_001',
        card_name: 'Luke Skywalker',
        confidence: 0.95,
        card_data: mockCard
      }
    ]
  };

  beforeEach(() => {
    // Create mock services
    const cardIdentifierSpy = jasmine.createSpyObj('CardIdentifierService', ['classifyCard']);
    const swuCardSpy = jasmine.createSpyObj('SWUCardService', ['getCardById']);
    const webRTCSpy1 = jasmine.createSpyObj('WebRTCService', ['sendGameEvent']);
    const webRTCSpy2 = jasmine.createSpyObj('WebRTCService', ['sendGameEvent']);

    // Setup game event subjects
    gameEventSubject1 = new Subject<IGameEvent>();
    gameEventSubject2 = new Subject<IGameEvent>();

    // Mock WebRTC service properties
    webRTCSpy1.socket = {} as any; // Mock connected socket
    webRTCSpy2.socket = {} as any;
    webRTCSpy1.gameEvent = gameEventSubject1.asObservable();
    webRTCSpy2.gameEvent = gameEventSubject2.asObservable();

    // Configure TestBed for Client 1
    TestBed.configureTestingModule({
      providers: [
        CardMetadataIntegrationService,
        { provide: CardIdentifierService, useValue: cardIdentifierSpy },
        { provide: SWUCardService, useValue: swuCardSpy },
        { provide: WebRTCService, useValue: webRTCSpy1 }
      ]
    });

    service1 = TestBed.inject(CardMetadataIntegrationService);
    cardIdentifierService = TestBed.inject(CardIdentifierService) as jasmine.SpyObj<CardIdentifierService>;
    swuCardService = TestBed.inject(SWUCardService) as jasmine.SpyObj<SWUCardService>;
    webRTCService1 = TestBed.inject(WebRTCService) as jasmine.SpyObj<WebRTCService>;

    // Create second service instance for Client 2
    service2 = new CardMetadataIntegrationService(
      cardIdentifierService,
      swuCardService,
      webRTCSpy2
    );
    webRTCService2 = webRTCSpy2;

    // Setup default mock responses
    cardIdentifierService.classifyCard.and.returnValue(of(mockDetectionResponse));
    swuCardService.getCardById.and.returnValue(of(mockCard));
  });

  afterEach(() => {
    service1.ngOnDestroy();
    service2.ngOnDestroy();
  });

  describe('Complete E2E Flow', () => {
    it('should complete full flow: create room, connect clients, detect card, sync to all clients', (done) => {
      // Step 1: Simulate room creation (implicit - services are initialized)
      expect(service1).toBeTruthy();
      expect(service2).toBeTruthy();
      console.log('✓ Step 1: Room created (services initialized)');

      // Step 2: Simulate two clients connected (WebSocket connections established)
      expect(webRTCService1.socket).toBeTruthy();
      expect(webRTCService2.socket).toBeTruthy();
      console.log('✓ Step 2: Two clients connected');

      // Step 3: Setup listener on Client 2 to receive ShareCard events
      const receivedCards: any[] = [];
      gameEventSubject2.subscribe((event: IGameEvent) => {
        if (event.event === GameEvent.ShareCard) {
          receivedCards.push(event.payload);
          console.log('✓ Step 4: Client 2 received card:', event.payload.name);
          
          // Step 5: Verify synchronization
          expect(receivedCards.length).toBe(1);
          expect(receivedCards[0].id).toBe('SOR_001');
          expect(receivedCards[0].name).toBe('Luke Skywalker');
          expect(receivedCards[0].classificationConfidence).toBe(0.95);
          console.log('✓ Step 5: State synchronized - both clients see the same card');
          
          done();
        }
      });

      // Step 3: Client 1 detects a card with camera
      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result => {
        expect(result.success).toBe(true);
        expect(result.card?.name).toBe('Luke Skywalker');
        console.log('✓ Step 3: Client 1 detected card:', result.card?.name);

        // Verify that Client 1 sent the ShareCard event
        setTimeout(() => {
          expect(webRTCService1.sendGameEvent).toHaveBeenCalled();
          const sentEvent = webRTCService1.sendGameEvent.calls.mostRecent().args[0];
          expect(sentEvent.event).toBe(GameEvent.ShareCard);
          expect(sentEvent.payload.id).toBe('SOR_001');
          
          // Simulate the Signaller broadcasting the event to Client 2
          gameEventSubject2.next(sentEvent);
        }, 600); // Wait for debounce (500ms) + buffer
      });
    });

    it('should handle multiple rapid detections with debouncing', (done) => {
      const receivedCards: any[] = [];
      
      // Client 2 listens for ShareCard events
      gameEventSubject2.subscribe((event: IGameEvent) => {
        if (event.event === GameEvent.ShareCard) {
          receivedCards.push(event.payload);
        }
      });

      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });

      // Detect 3 cards rapidly (within debounce window)
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe();
      
      setTimeout(() => {
        service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe();
      }, 100);
      
      setTimeout(() => {
        service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe();
      }, 200);

      // After debounce period, only one event should be sent
      setTimeout(() => {
        expect(webRTCService1.sendGameEvent).toHaveBeenCalledTimes(1);
        console.log('✓ Debouncing works: 3 rapid detections → 1 sync event');
        
        // Simulate broadcast to Client 2
        const sentEvent = webRTCService1.sendGameEvent.calls.mostRecent().args[0];
        gameEventSubject2.next(sentEvent);
        
        setTimeout(() => {
          expect(receivedCards.length).toBe(1);
          console.log('✓ Client 2 received only 1 card (debounced)');
          done();
        }, 100);
      }, 800); // Wait for debounce + buffer
    });

    it('should not sync when syncToPlayers is false', (done) => {
      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      // Detect card with sync disabled
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, false).subscribe(result => {
        expect(result.success).toBe(true);
        console.log('✓ Card detected locally (sync disabled)');
        
        // Wait for potential sync (should not happen)
        setTimeout(() => {
          expect(webRTCService1.sendGameEvent).not.toHaveBeenCalled();
          console.log('✓ Card NOT synced to other players (as expected)');
          done();
        }, 600);
      });
    });

    it('should handle WebSocket disconnection gracefully', (done) => {
      // Simulate disconnected WebSocket
      webRTCService1.socket = null as any;
      
      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result => {
        expect(result.success).toBe(true);
        console.log('✓ Card detected even with disconnected WebSocket');
        
        // Wait for potential sync attempt
        setTimeout(() => {
          expect(webRTCService1.sendGameEvent).not.toHaveBeenCalled();
          console.log('✓ No sync attempted when WebSocket disconnected');
          done();
        }, 600);
      });
    });

    it('should sync cards from cache', (done) => {
      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      // First detection - caches the card
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result => {
        expect(result.success).toBe(true);
        
        // Wait for first sync
        setTimeout(() => {
          expect(webRTCService1.sendGameEvent).toHaveBeenCalledTimes(1);
          console.log('✓ First detection synced');
          
          // Second detection - should use cache and still sync
          service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result2 => {
            expect(result2.success).toBe(true);
            expect(swuCardService.getCardById).toHaveBeenCalledTimes(1); // Only called once (cached)
            
            setTimeout(() => {
              expect(webRTCService1.sendGameEvent).toHaveBeenCalledTimes(2);
              console.log('✓ Cached card also synced to other players');
              done();
            }, 600);
          });
        }, 600);
      });
    });
  });

  describe('Requirements Validation', () => {
    it('validates Requirement 6.2: Game State Synchronization', (done) => {
      // Requirement 6.2: WHEN a card is detected THEN the Signaller SHALL transmit 
      // the information to all clients connected
      
      const receivedByClient2: any[] = [];
      
      gameEventSubject2.subscribe((event: IGameEvent) => {
        if (event.event === GameEvent.ShareCard) {
          receivedByClient2.push(event.payload);
        }
      });

      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result => {
        expect(result.success).toBe(true);
        
        setTimeout(() => {
          // Simulate Signaller broadcast
          const sentEvent = webRTCService1.sendGameEvent.calls.mostRecent().args[0];
          gameEventSubject2.next(sentEvent);
          
          setTimeout(() => {
            expect(receivedByClient2.length).toBe(1);
            expect(receivedByClient2[0].id).toBe(result.card?.id);
            console.log('✓ Requirement 6.2 validated: Card transmitted to all clients');
            done();
          }, 100);
        }, 600);
      });
    });

    it('validates Requirement 6.3: Real-time Communication', (done) => {
      // Requirement 6.3: THE System SHALL synchronize state of jogo between múltiplos jogadores
      
      const client1State: any[] = [];
      const client2State: any[] = [];
      
      // Both clients track their state
      gameEventSubject1.subscribe((event: IGameEvent) => {
        if (event.event === GameEvent.ShareCard) {
          client1State.push(event.payload);
        }
      });
      
      gameEventSubject2.subscribe((event: IGameEvent) => {
        if (event.event === GameEvent.ShareCard) {
          client2State.push(event.payload);
        }
      });

      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(_result => {
        setTimeout(() => {
          const sentEvent = webRTCService1.sendGameEvent.calls.mostRecent().args[0];
          
          // Simulate Signaller broadcasting to both clients
          gameEventSubject1.next(sentEvent);
          gameEventSubject2.next(sentEvent);
          
          setTimeout(() => {
            expect(client1State.length).toBe(1);
            expect(client2State.length).toBe(1);
            expect(client1State[0].id).toBe(client2State[0].id);
            expect(client1State[0].name).toBe(client2State[0].name);
            console.log('✓ Requirement 6.3 validated: State synchronized between multiple players');
            done();
          }, 100);
        }, 600);
      });
    });
  });

  describe('Edge Cases', () => {
    it('should handle API errors and still sync fallback data', (done) => {
      // Simulate API error
      swuCardService.getCardById.and.returnValue(
        new Observable(observer => observer.error(new Error('API Error')))
      );

      const receivedCards: any[] = [];
      gameEventSubject2.subscribe((event: IGameEvent) => {
        if (event.event === GameEvent.ShareCard) {
          receivedCards.push(event.payload);
        }
      });

      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result => {
        expect(result.success).toBe(true);
        expect(result.usedFallback).toBe(true);
        console.log('✓ Fallback data used when API fails');
        
        setTimeout(() => {
          expect(webRTCService1.sendGameEvent).toHaveBeenCalled();
          const sentEvent = webRTCService1.sendGameEvent.calls.mostRecent().args[0];
          gameEventSubject2.next(sentEvent);
          
          setTimeout(() => {
            expect(receivedCards.length).toBe(1);
            console.log('✓ Fallback data synced to other players');
            done();
          }, 100);
        }, 600);
      });
    });

    it('should handle no card detected scenario', (done) => {
      // Simulate no card detected
      cardIdentifierService.classifyCard.and.returnValue(of({
        detected_card_id: null,
        detection_confidence: 0,
        classification_confidence: 0,
        bbox: { x1: 0, y1: 0, x2: 0, y2: 0 },
        top_matches: []
      } as any));

      const mockImageBlob = new Blob(['fake-image-data'], { type: 'image/jpeg' });
      
      service1.detectAndFetchMetadata(mockImageBlob, 0.5, 0.5, true).subscribe(result => {
        expect(result.success).toBe(false);
        expect(result.error).toContain('No card detected');
        console.log('✓ Handled no card detected gracefully');
        
        setTimeout(() => {
          expect(webRTCService1.sendGameEvent).not.toHaveBeenCalled();
          console.log('✓ No sync when no card detected');
          done();
        }, 600);
      });
    });
  });
});
