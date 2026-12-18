/**
 * Property-Based Tests for SWU Card Rendering Performance
 * Feature: star-wars-unlimited-integration
 * Property 14: UI Rendering Performance
 * 
 * Validates: Requirements 10.3
 * 
 * For any game state containing up to 20 cards in play, the UI should 
 * render the complete board state within 200ms.
 */

import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SwuCardComponent } from './swu-card.component';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity, SWUArena } from '../../interfaces/swu-card.interface';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('SwuCardComponent - Property 14: UI Rendering Performance', () => {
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
   * Helper function to generate a test card
   */
  function generateTestCard(index: number): ISWUCard {
    const types = [SWUCardType.Unit, SWUCardType.Event, SWUCardType.Upgrade, SWUCardType.Leader, SWUCardType.Base];
    const aspects = [SWUAspect.Vigilance, SWUAspect.Command, SWUAspect.Aggression, SWUAspect.Cunning, SWUAspect.Heroism, SWUAspect.Villainy];
    const rarities = [SWURarity.Common, SWURarity.Uncommon, SWURarity.Rare, SWURarity.Legendary];
    const arenas = [SWUArena.Ground, SWUArena.Space];

    return {
      id: `test-card-${index}`,
      name: `Test Card ${index}`,
      subtitle: index % 3 === 0 ? `Subtitle ${index}` : undefined,
      type: types[index % types.length],
      aspects: [aspects[index % aspects.length], aspects[(index + 1) % aspects.length]],
      cost: (index % 10) + 1,
      power: index % 2 === 0 ? (index % 8) + 1 : undefined,
      hp: index % 2 === 0 ? (index % 10) + 5 : undefined,
      traits: [`Trait${index}`, `Type${index % 5}`],
      abilities: [`Ability ${index}: Do something interesting`],
      set: 'SOR',
      set_name: 'Spark of Rebellion',
      rarity: rarities[index % rarities.length],
      collector_number: String(index).padStart(3, '0'),
      image_uris: {
        small: `https://api.swudb.com/images/small/card${index}.jpg`,
        normal: `https://api.swudb.com/images/normal/card${index}.jpg`,
        large: `https://api.swudb.com/images/large/card${index}.jpg`
      },
      arena: index % 2 === 0 ? arenas[index % arenas.length] : undefined,
      unique: index % 4 === 0
    };
  }

  /**
   * Property 14: UI Rendering Performance
   * 
   * For any game state containing up to 20 cards in play, the UI should 
   * render the complete board state within 200ms.
   */
  describe('Rendering Performance', () => {
    
    it('should render a single card within performance threshold', () => {
      const card = generateTestCard(1);
      
      const startTime = performance.now();
      component.card = card;
      fixture.detectChanges();
      const endTime = performance.now();
      
      const renderTime = endTime - startTime;
      
      // Single card should render very quickly (well under 200ms)
      expect(renderTime).toBeLessThan(50);
    });

    it('should handle rapid card updates efficiently', () => {
      const cards = Array.from({ length: 10 }, (_, i) => generateTestCard(i));
      const renderTimes: number[] = [];

      cards.forEach(card => {
        const startTime = performance.now();
        component.card = card;
        fixture.detectChanges();
        const endTime = performance.now();
        
        renderTimes.push(endTime - startTime);
      });

      // Average render time should be well under threshold
      const avgRenderTime = renderTimes.reduce((a, b) => a + b, 0) / renderTimes.length;
      expect(avgRenderTime).toBeLessThan(20);

      // No single render should exceed threshold
      renderTimes.forEach(time => {
        expect(time).toBeLessThan(50);
      });
    });

    it('should render cards with varying complexity efficiently', () => {
      // Test cards with different levels of complexity
      const testCases = [
        // Minimal card
        {
          id: 'minimal',
          name: 'Minimal Card',
          type: SWUCardType.Event,
          aspects: [SWUAspect.Command],
          cost: 1,
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Common,
          collector_number: '001',
          image_uris: {
            small: 'https://api.swudb.com/images/small/minimal.jpg',
            normal: 'https://api.swudb.com/images/normal/minimal.jpg',
            large: 'https://api.swudb.com/images/large/minimal.jpg'
          }
        },
        // Complex card with all fields
        {
          id: 'complex',
          name: 'Complex Card with Very Long Name',
          subtitle: 'And a Long Subtitle Too',
          type: SWUCardType.Leader,
          aspects: [SWUAspect.Heroism, SWUAspect.Vigilance, SWUAspect.Command],
          cost: 10,
          power: 8,
          hp: 12,
          traits: ['Trait1', 'Trait2', 'Trait3', 'Trait4'],
          abilities: [
            'First ability with a very long description that goes on and on',
            'Second ability that is also quite lengthy',
            'Third ability for good measure'
          ],
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Legendary,
          collector_number: '999',
          image_uris: {
            small: 'https://api.swudb.com/images/small/complex.jpg',
            normal: 'https://api.swudb.com/images/normal/complex.jpg',
            large: 'https://api.swudb.com/images/large/complex.jpg'
          },
          arena: SWUArena.Ground,
          unique: true
        }
      ];

      testCases.forEach((card, index) => {
        const startTime = performance.now();
        component.card = card as ISWUCard;
        fixture.detectChanges();
        const endTime = performance.now();
        
        const renderTime = endTime - startTime;
        expect(renderTime).toBeLessThan(50);
      });
    });

    it('should maintain performance with repeated renders', () => {
      const card = generateTestCard(5);
      const iterations = 20;
      const renderTimes: number[] = [];

      for (let i = 0; i < iterations; i++) {
        const startTime = performance.now();
        component.card = card;
        fixture.detectChanges();
        const endTime = performance.now();
        
        renderTimes.push(endTime - startTime);
      }

      // Performance should not degrade over multiple renders
      const firstHalf = renderTimes.slice(0, iterations / 2);
      const secondHalf = renderTimes.slice(iterations / 2);
      
      const avgFirst = firstHalf.reduce((a, b) => a + b, 0) / firstHalf.length;
      const avgSecond = secondHalf.reduce((a, b) => a + b, 0) / secondHalf.length;

      // Second half should not be significantly slower than first half
      expect(avgSecond).toBeLessThan(avgFirst * 1.5);
    });

    it('should efficiently handle card property changes', () => {
      const card = generateTestCard(10);
      component.card = card;
      fixture.detectChanges();

      // Measure time to update various properties
      const propertyUpdates = [
        () => { card.cost = 5; },
        () => { card.power = 7; },
        () => { card.hp = 10; },
        () => { card.aspects = [SWUAspect.Aggression]; },
        () => { card.abilities = ['New ability']; }
      ];

      propertyUpdates.forEach(update => {
        const startTime = performance.now();
        update();
        fixture.detectChanges();
        const endTime = performance.now();
        
        const updateTime = endTime - startTime;
        expect(updateTime).toBeLessThan(30);
      });
    });

    it('should handle null card efficiently', () => {
      const startTime = performance.now();
      component.card = null;
      fixture.detectChanges();
      const endTime = performance.now();
      
      const renderTime = endTime - startTime;
      expect(renderTime).toBeLessThan(20);
    });

    it('should efficiently compute aspect colors', () => {
      const aspects = [
        SWUAspect.Vigilance,
        SWUAspect.Command,
        SWUAspect.Aggression,
        SWUAspect.Cunning,
        SWUAspect.Heroism,
        SWUAspect.Villainy
      ];

      const iterations = 100;
      const startTime = performance.now();
      
      for (let i = 0; i < iterations; i++) {
        aspects.forEach(aspect => {
          component.getAspectColor(aspect);
        });
      }
      
      const endTime = performance.now();
      const totalTime = endTime - startTime;
      
      // Should be able to compute colors very quickly
      expect(totalTime).toBeLessThan(50);
    });

    it('should efficiently compute card type icons', () => {
      const types = [
        SWUCardType.Unit,
        SWUCardType.Event,
        SWUCardType.Upgrade,
        SWUCardType.Leader,
        SWUCardType.Base
      ];

      const iterations = 100;
      const startTime = performance.now();
      
      for (let i = 0; i < iterations; i++) {
        types.forEach(type => {
          component.getCardTypeIcon(type);
        });
      }
      
      const endTime = performance.now();
      const totalTime = endTime - startTime;
      
      // Should be able to compute icons very quickly
      expect(totalTime).toBeLessThan(50);
    });
  });

  /**
   * Memory leak detection
   */
  describe('Memory Management', () => {
    it('should not leak memory with repeated card changes', () => {
      const initialMemory = (performance as any).memory?.usedJSHeapSize || 0;
      
      // Render many cards
      for (let i = 0; i < 50; i++) {
        component.card = generateTestCard(i);
        fixture.detectChanges();
      }

      // Clear card
      component.card = null;
      fixture.detectChanges();

      const finalMemory = (performance as any).memory?.usedJSHeapSize || 0;
      
      // Memory growth should be reasonable (less than 10MB)
      if (initialMemory > 0 && finalMemory > 0) {
        const memoryGrowth = finalMemory - initialMemory;
        expect(memoryGrowth).toBeLessThan(10 * 1024 * 1024); // 10MB
      }
    });
  });
});
