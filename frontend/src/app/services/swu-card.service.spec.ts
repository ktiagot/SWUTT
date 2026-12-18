import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';
import { SWUCardService } from './swu-card.service';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity, SWUArena } from '../interfaces/swu-card.interface';
import { environment } from '../../environments/environment';

describe('SWUCardService', () => {
  let service: SWUCardService;
  let httpMock: HttpTestingController;

  const mockCard: ISWUCard = {
    id: 'test-card-1',
    name: 'Luke Skywalker',
    subtitle: 'Jedi Knight',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Heroism, SWUAspect.Vigilance],
    cost: 5,
    power: 4,
    hp: 5,
    traits: ['Jedi', 'Force'],
    abilities: ['When Played: Draw a card'],
    set: 'SOR',
    set_name: 'Spark of Rebellion',
    rarity: SWURarity.Legendary,
    collector_number: '001',
    image_uris: {
      small: 'https://example.com/small.jpg',
      normal: 'https://example.com/normal.jpg',
      large: 'https://example.com/large.jpg'
    },
    arena: SWUArena.Ground,
    unique: true
  };

  const mockCards: ISWUCard[] = [
    mockCard,
    {
      id: 'test-card-2',
      name: 'Darth Vader',
      subtitle: 'Dark Lord of the Sith',
      type: SWUCardType.Leader,
      aspects: [SWUAspect.Villainy, SWUAspect.Aggression],
      cost: 7,
      power: 6,
      hp: 8,
      traits: ['Sith', 'Force'],
      abilities: ['When Played: Deal 3 damage'],
      set: 'SOR',
      set_name: 'Spark of Rebellion',
      rarity: SWURarity.Legendary,
      collector_number: '002',
      image_uris: {
        small: 'https://example.com/vader-small.jpg',
        normal: 'https://example.com/vader-normal.jpg',
        large: 'https://example.com/vader-large.jpg'
      },
      arena: SWUArena.Ground,
      unique: true
    }
  ];

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [SWUCardService]
    });
    service = TestBed.inject(SWUCardService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  describe('searchCardByName', () => {
    it('should return empty array for empty name', (done) => {
      service.searchCardByName('').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });
    });

    it('should return empty array for whitespace-only name', (done) => {
      service.searchCardByName('   ').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });
    });

    it('should search cards by name successfully', (done) => {
      const searchName = 'Luke';
      
      service.searchCardByName(searchName).subscribe(cards => {
        expect(cards).toEqual(mockCards);
        expect(cards.length).toBe(2);
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/search?name=${searchName}`
      );
      expect(req.request.method).toBe('GET');
      req.flush(mockCards);
    });

    it('should trim search name', (done) => {
      const searchName = '  Luke  ';
      
      service.searchCardByName(searchName).subscribe(() => {
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/search?name=Luke`
      );
      req.flush(mockCards);
    });

    it('should handle search error gracefully', (done) => {
      service.searchCardByName('Luke').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/search?name=Luke`
      );
      req.error(new ProgressEvent('error'));
    });

    it('should return empty array when API returns null', (done) => {
      service.searchCardByName('Luke').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/search?name=Luke`
      );
      req.flush(null);
    });
  });

  describe('getCardById', () => {
    it('should fetch card by ID successfully', (done) => {
      const cardId = 'test-card-1';
      
      service.getCardById(cardId).subscribe(card => {
        expect(card).toEqual(mockCard);
        done();
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      expect(req.request.method).toBe('GET');
      req.flush(mockCard);
    });

    it('should cache fetched card', (done) => {
      const cardId = 'test-card-1';
      
      // First call - should hit API
      service.getCardById(cardId).subscribe(card => {
        expect(card).toEqual(mockCard);
        
        // Second call - should use cache
        service.getCardById(cardId).subscribe(cachedCard => {
          expect(cachedCard).toEqual(mockCard);
          done();
        });
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      req.flush(mockCard);
      
      // No second request should be made
      httpMock.expectNone(`${environment.socketUrl}/swu-cards/${cardId}`);
    });

    it('should handle fetch error gracefully', (done) => {
      const cardId = 'invalid-id';
      
      service.getCardById(cardId).subscribe(card => {
        expect(card).toBeNull();
        done();
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      req.error(new ProgressEvent('error'));
    });

    it('should not cache null responses', (done) => {
      const cardId = 'test-card-1';
      
      service.getCardById(cardId).subscribe(card => {
        expect(card).toBeNull();
        done();
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      req.flush(null);
    });
  });

  describe('getCardsBySet', () => {
    it('should return empty array for empty set code', (done) => {
      service.getCardsBySet('').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });
    });

    it('should return empty array for whitespace-only set code', (done) => {
      service.getCardsBySet('   ').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });
    });

    it('should fetch cards by set successfully', (done) => {
      const setCode = 'SOR';
      
      service.getCardsBySet(setCode).subscribe(cards => {
        expect(cards).toEqual(mockCards);
        expect(cards.length).toBe(2);
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/set?set=${setCode}`
      );
      expect(req.request.method).toBe('GET');
      req.flush(mockCards);
    });

    it('should trim set code', (done) => {
      const setCode = '  SOR  ';
      
      service.getCardsBySet(setCode).subscribe(() => {
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/set?set=SOR`
      );
      req.flush(mockCards);
    });

    it('should handle fetch error gracefully', (done) => {
      service.getCardsBySet('SOR').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/set?set=SOR`
      );
      req.error(new ProgressEvent('error'));
    });

    it('should return empty array when API returns null', (done) => {
      service.getCardsBySet('SOR').subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });

      const req = httpMock.expectOne(
        `${environment.socketUrl}/swu-cards/set?set=SOR`
      );
      req.flush(null);
    });
  });

  describe('getAllCards', () => {
    it('should fetch all cards successfully', (done) => {
      service.getAllCards().subscribe(cards => {
        expect(cards).toEqual(mockCards);
        expect(cards.length).toBe(2);
        done();
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards`);
      expect(req.request.method).toBe('GET');
      req.flush(mockCards);
    });

    it('should handle fetch error gracefully', (done) => {
      service.getAllCards().subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards`);
      req.error(new ProgressEvent('error'));
    });

    it('should return empty array when API returns null', (done) => {
      service.getAllCards().subscribe(cards => {
        expect(cards).toEqual([]);
        done();
      });

      const req = httpMock.expectOne(`${environment.socketUrl}/swu-cards`);
      req.flush(null);
    });
  });

  describe('cache management', () => {
    it('should clear all cached cards', (done) => {
      const cardId = 'test-card-1';
      
      // Cache a card
      service.getCardById(cardId).subscribe(() => {
        // Clear cache
        service.clearCache();
        
        // Next call should hit API again
        service.getCardById(cardId).subscribe(() => {
          done();
        });
        
        const req2 = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
        req2.flush(mockCard);
      });

      const req1 = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      req1.flush(mockCard);
    });

    it('should cleanup expired cache entries', (done) => {
      const cardId = 'test-card-1';
      
      // Cache a card
      service.getCardById(cardId).subscribe(() => {
        // Manually expire the cache by manipulating time
        const cache = (service as any).cache;
        const entry = cache.get(cardId);
        if (entry) {
          entry.timestamp = Date.now() - 3700000; // 1 hour + 100 seconds ago
        }
        
        // Cleanup should remove expired entry
        service.cleanupCache();
        
        // Next call should hit API again
        service.getCardById(cardId).subscribe(() => {
          done();
        });
        
        const req2 = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
        req2.flush(mockCard);
      });

      const req1 = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      req1.flush(mockCard);
    });

    it('should not return expired cached cards', (done) => {
      const cardId = 'test-card-1';
      
      // Cache a card
      service.getCardById(cardId).subscribe(() => {
        // Manually expire the cache
        const cache = (service as any).cache;
        const entry = cache.get(cardId);
        if (entry) {
          entry.timestamp = Date.now() - 3700000; // 1 hour + 100 seconds ago
        }
        
        // Next call should hit API because cache is expired
        service.getCardById(cardId).subscribe(() => {
          done();
        });
        
        const req2 = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
        req2.flush(mockCard);
      });

      const req1 = httpMock.expectOne(`${environment.socketUrl}/swu-cards/${cardId}`);
      req1.flush(mockCard);
    });
  });
});
