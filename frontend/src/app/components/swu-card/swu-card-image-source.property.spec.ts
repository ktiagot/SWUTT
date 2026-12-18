/**
 * Property-Based Tests for SWU Card Image Source Validation
 * Feature: star-wars-unlimited-integration
 * Property 8: Card Image Source Validation
 * 
 * Validates: Requirements 5.5
 * 
 * For any card image displayed in the UI, the image URL should originate 
 * from the configured SWU API domain (e.g., swudb.com or official API domain).
 */

import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SwuCardComponent } from './swu-card.component';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../../interfaces/swu-card.interface';
import { environment } from '../../../environments/environment';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('SwuCardComponent - Property 8: Card Image Source Validation', () => {
  let component: SwuCardComponent;
  let fixture: ComponentFixture<SwuCardComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [SwuCardComponent]
    }).compileComponents();
    
    fixture = TestBed.createComponent(SwuCardComponent);
    component = fixture.componentInstance;
  });

  /**
   * Property 8: Card Image Source Validation
   * 
   * For any card image displayed in the UI, the image URL should originate 
   * from the configured SWU API domain.
   */
  describe('Image Source Validation', () => {
    
    it('should use image URLs from the configured SWU API domain', () => {
      // Extract the domain from the configured SWU API URL
      const swuApiDomain = new URL(environment.swuApiUrl).hostname;
      
      // Test cases with different image URL configurations
      const testCases: ISWUCard[] = [
        {
          id: 'test-1',
          name: 'Test Card 1',
          type: SWUCardType.Unit,
          aspects: [SWUAspect.Heroism],
          cost: 3,
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Common,
          collector_number: '001',
          image_uris: {
            small: `https://${swuApiDomain}/images/small/test1.jpg`,
            normal: `https://${swuApiDomain}/images/normal/test1.jpg`,
            large: `https://${swuApiDomain}/images/large/test1.jpg`
          }
        },
        {
          id: 'test-2',
          name: 'Test Card 2',
          type: SWUCardType.Event,
          aspects: [SWUAspect.Villainy],
          cost: 2,
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Rare,
          collector_number: '002',
          image_uris: {
            small: `https://${swuApiDomain}/cards/small/test2.png`,
            normal: `https://${swuApiDomain}/cards/normal/test2.png`,
            large: `https://${swuApiDomain}/cards/large/test2.png`
          }
        }
      ];

      testCases.forEach((card, index) => {
        component.card = card;
        fixture.detectChanges();

        const imageUrl = component.imageUrl();
        
        // Verify image URL is not empty
        expect(imageUrl).toBeTruthy();
        expect(imageUrl.length).toBeGreaterThan(0);

        // Verify image URL is from the configured SWU API domain
        try {
          const url = new URL(imageUrl);
          expect(url.hostname).toBe(swuApiDomain);
        } catch (e) {
          fail(`Invalid image URL: ${imageUrl}`);
        }
      });
    });

    it('should prioritize normal image size over other sizes', () => {
      const card: ISWUCard = {
        id: 'test-priority',
        name: 'Priority Test Card',
        type: SWUCardType.Unit,
        aspects: [SWUAspect.Command],
        cost: 4,
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        rarity: SWURarity.Uncommon,
        collector_number: '100',
        image_uris: {
          small: 'https://api.swudb.com/images/small/test.jpg',
          normal: 'https://api.swudb.com/images/normal/test.jpg',
          large: 'https://api.swudb.com/images/large/test.jpg'
        }
      };

      component.card = card;
      const imageUrl = component.imageUrl();

      // Should use normal size by default
      expect(imageUrl).toBe(card.image_uris.normal);
    });

    it('should fallback to large then small if normal is not available', () => {
      // Test fallback to large
      const cardWithoutNormal: ISWUCard = {
        id: 'test-fallback-1',
        name: 'Fallback Test 1',
        type: SWUCardType.Unit,
        aspects: [SWUAspect.Aggression],
        cost: 5,
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        rarity: SWURarity.Legendary,
        collector_number: '200',
        image_uris: {
          small: 'https://api.swudb.com/images/small/test.jpg',
          normal: '',
          large: 'https://api.swudb.com/images/large/test.jpg'
        }
      };

      component.card = cardWithoutNormal;
      let imageUrl = component.imageUrl();
      expect(imageUrl).toBe(cardWithoutNormal.image_uris.large);

      // Test fallback to small
      const cardWithOnlySmall: ISWUCard = {
        id: 'test-fallback-2',
        name: 'Fallback Test 2',
        type: SWUCardType.Event,
        aspects: [SWUAspect.Cunning],
        cost: 1,
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        rarity: SWURarity.Common,
        collector_number: '300',
        image_uris: {
          small: 'https://api.swudb.com/images/small/test.jpg',
          normal: '',
          large: ''
        }
      };

      component.card = cardWithOnlySmall;
      imageUrl = component.imageUrl();
      expect(imageUrl).toBe(cardWithOnlySmall.image_uris.small);
    });

    it('should return empty string when card is null', () => {
      component.card = null;
      const imageUrl = component.imageUrl();
      expect(imageUrl).toBe('');
    });

    it('should return empty string when no image URIs are available', () => {
      const cardWithoutImages: ISWUCard = {
        id: 'test-no-images',
        name: 'No Images Card',
        type: SWUCardType.Unit,
        aspects: [SWUAspect.Vigilance],
        cost: 2,
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        rarity: SWURarity.Common,
        collector_number: '400',
        image_uris: {
          small: '',
          normal: '',
          large: ''
        }
      };

      component.card = cardWithoutImages;
      const imageUrl = component.imageUrl();
      expect(imageUrl).toBe('');
    });

    it('should validate all image URLs use HTTPS protocol', () => {
      const card: ISWUCard = {
        id: 'test-https',
        name: 'HTTPS Test Card',
        type: SWUCardType.Leader,
        aspects: [SWUAspect.Heroism, SWUAspect.Command],
        cost: 7,
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        rarity: SWURarity.Legendary,
        collector_number: '500',
        image_uris: {
          small: 'https://api.swudb.com/images/small/test.jpg',
          normal: 'https://api.swudb.com/images/normal/test.jpg',
          large: 'https://api.swudb.com/images/large/test.jpg'
        }
      };

      component.card = card;
      const imageUrl = component.imageUrl();

      // Verify HTTPS protocol
      expect(imageUrl).toMatch(/^https:\/\//);
    });
  });
});
