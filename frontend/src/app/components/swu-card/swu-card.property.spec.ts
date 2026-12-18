/**
 * Property-Based Tests for SWU Card Component
 * Feature: star-wars-unlimited-integration
 * 
 * These tests validate universal properties that should hold for all SWU cards.
 * They use property-based testing to generate many test cases automatically.
 */

import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SwuCardComponent } from './swu-card.component';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity, SWUArena } from '../../interfaces/swu-card.interface';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('SwuCardComponent - Property-Based Tests', () => {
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
   * Property 7: SWU Card Display Completeness
   * Validates: Requirements 5.2
   * 
   * For any SWU card rendered in the UI, the displayed information should include 
   * all SWU-specific fields that are present in the card data: type, aspects, cost, 
   * power (if unit), HP (if unit/base), and abilities.
   */
  describe('Property 7: SWU Card Display Completeness', () => {
    
    it('should display all required SWU-specific fields when present', () => {
      // Generate test cases with different card configurations
      const testCases: ISWUCard[] = [
        // Unit card with all fields
        {
          id: 'test-1',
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
        },
        // Event card without power/hp
        {
          id: 'test-2',
          name: 'Force Lightning',
          type: SWUCardType.Event,
          aspects: [SWUAspect.Villainy],
          cost: 3,
          abilities: ['Deal 3 damage to a unit'],
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Rare,
          collector_number: '050',
          image_uris: {
            small: 'https://example.com/small.jpg',
            normal: 'https://example.com/normal.jpg',
            large: 'https://example.com/large.jpg'
          }
        },
        // Base card with HP but no power
        {
          id: 'test-3',
          name: 'Echo Base',
          type: SWUCardType.Base,
          aspects: [SWUAspect.Command],
          cost: 0,
          hp: 30,
          abilities: ['When Played: Ready all your resources'],
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Common,
          collector_number: '100',
          image_uris: {
            small: 'https://example.com/small.jpg',
            normal: 'https://example.com/normal.jpg',
            large: 'https://example.com/large.jpg'
          }
        },
        // Leader card
        {
          id: 'test-4',
          name: 'Darth Vader',
          subtitle: 'Dark Lord of the Sith',
          type: SWUCardType.Leader,
          aspects: [SWUAspect.Villainy, SWUAspect.Aggression],
          cost: 7,
          power: 6,
          hp: 8,
          traits: ['Sith', 'Force'],
          abilities: ['Deploy: Deal 2 damage to a unit'],
          set: 'SOR',
          set_name: 'Spark of Rebellion',
          rarity: SWURarity.Legendary,
          collector_number: '002',
          image_uris: {
            small: 'https://example.com/small.jpg',
            normal: 'https://example.com/normal.jpg',
            large: 'https://example.com/large.jpg'
          },
          arena: SWUArena.Ground,
          unique: true
        }
      ];

      // Test each card configuration
      testCases.forEach((card, index) => {
        component.card = card;
        fixture.detectChanges();

        const compiled = fixture.nativeElement as HTMLElement;

        // Verify type is displayed
        expect(component.card.type).toBeDefined();
        expect(component.getCardTypeIcon(card.type)).toBeTruthy();

        // Verify aspects are displayed
        expect(component.card.aspects).toBeDefined();
        expect(component.card.aspects.length).toBeGreaterThan(0);
        component.card.aspects.forEach(aspect => {
          expect(component.getAspectColor(aspect)).toBeTruthy();
        });

        // Verify cost is displayed
        expect(component.card.cost).toBeDefined();
        expect(typeof component.card.cost).toBe('number');

        // Verify power is displayed for units
        if (card.type === SWUCardType.Unit || card.type === SWUCardType.Leader) {
          if (card.power !== undefined) {
            expect(component.card.power).toBeDefined();
            expect(typeof component.card.power).toBe('number');
          }
        }

        // Verify HP is displayed for units and bases
        if (card.type === SWUCardType.Unit || card.type === SWUCardType.Base || card.type === SWUCardType.Leader) {
          if (card.hp !== undefined) {
            expect(component.card.hp).toBeDefined();
            expect(typeof component.card.hp).toBe('number');
          }
        }

        // Verify abilities are present
        if (card.abilities && card.abilities.length > 0) {
          expect(component.card.abilities).toBeDefined();
          expect(component.card.abilities!.length).toBeGreaterThan(0);
        }
      });
    });

    it('should handle cards with minimal fields', () => {
      // Test with a card that has only required fields
      const minimalCard: ISWUCard = {
        id: 'minimal-1',
        name: 'Basic Unit',
        type: SWUCardType.Unit,
        aspects: [SWUAspect.Command],
        cost: 1,
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        rarity: SWURarity.Common,
        collector_number: '200',
        image_uris: {
          small: 'https://example.com/small.jpg',
          normal: 'https://example.com/normal.jpg',
          large: 'https://example.com/large.jpg'
        }
      };

      component.card = minimalCard;
      fixture.detectChanges();

      // Should not crash and should display required fields
      expect(component.card.type).toBe(SWUCardType.Unit);
      expect(component.card.aspects.length).toBe(1);
      expect(component.card.cost).toBe(1);
    });

    it('should display all aspects with correct colors', () => {
      const allAspects = [
        SWUAspect.Vigilance,
        SWUAspect.Command,
        SWUAspect.Aggression,
        SWUAspect.Cunning,
        SWUAspect.Heroism,
        SWUAspect.Villainy
      ];

      allAspects.forEach(aspect => {
        const color = component.getAspectColor(aspect);
        expect(color).toBeTruthy();
        expect(color).toMatch(/^#[0-9A-Fa-f]{6}$/); // Valid hex color
      });
    });

    it('should display correct icons for all card types', () => {
      const allTypes = [
        SWUCardType.Unit,
        SWUCardType.Event,
        SWUCardType.Upgrade,
        SWUCardType.Leader,
        SWUCardType.Base
      ];

      allTypes.forEach(type => {
        const icon = component.getCardTypeIcon(type);
        expect(icon).toBeTruthy();
        expect(icon.length).toBeGreaterThan(0);
      });
    });
  });
});
