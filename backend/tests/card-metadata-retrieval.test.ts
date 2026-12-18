/**
 * Property-Based Test: Card Metadata Retrieval
 * Feature: star-wars-unlimited-integration
 * Property 3: Card Metadata Retrieval
 * Validates: Requirements 3.4
 * 
 * For any detected card with a valid card ID, the system should successfully 
 * fetch and return card metadata from the SWU API (or cache) including at 
 * minimum: name, type, cost, and image URIs.
 */

import * as fc from 'fast-check';
import swuCardService from '../src/services/swu-card-service';
import { ISWUCard, SWUCardType, SWURarity } from '../src/domain/interfaces/ISWUCard';

// Known valid SWU cards for testing (from Spark of Rebellion set)
const KNOWN_VALID_CARDS = [
  { set: 'SOR', cardNumber: '001', expectedName: 'Luke Skywalker' },
  { set: 'SOR', cardNumber: '002', expectedName: 'Darth Vader' },
  { set: 'SOR', cardNumber: '003', expectedName: 'Leia Organa' },
  { set: 'SOR', cardNumber: '004', expectedName: 'Han Solo' },
  { set: 'SOR', cardNumber: '005', expectedName: 'Chewbacca' }
];

/**
 * Arbitrary generator for valid card IDs
 */
const validCardIdArbitrary = fc.constantFrom(...KNOWN_VALID_CARDS);

/**
 * Check if card has all required metadata fields
 */
function hasRequiredMetadata(card: ISWUCard): boolean {
  return (
    typeof card.name === 'string' && card.name.length > 0 &&
    typeof card.type === 'string' && Object.values(SWUCardType).includes(card.type as SWUCardType) &&
    typeof card.cost === 'number' && card.cost >= 0 &&
    Array.isArray(card.images) && card.images.length > 0
  );
}

/**
 * Check if card has valid image URIs
 */
function hasValidImageUris(card: ISWUCard): boolean {
  if (!card.images || card.images.length === 0) {
    return false;
  }

  return card.images.every(img => 
    typeof img.url === 'string' && 
    img.url.length > 0 &&
    (img.url.startsWith('http://') || img.url.startsWith('https://'))
  );
}

describe('Property 3: Card Metadata Retrieval', () => {
  // Clear cache before each test to ensure fresh API calls
  beforeEach(() => {
    swuCardService.clearCache();
  });

  test('fetches complete metadata for any valid card ID', async () => {
    await fc.assert(
      fc.asyncProperty(
        validCardIdArbitrary,
        async (cardInfo) => {
          try {
            const card = await swuCardService.getCardById(cardInfo.set, cardInfo.cardNumber);
            
            // Verify card has all required fields
            const hasMetadata = hasRequiredMetadata(card);
            
            if (!hasMetadata) {
              console.error(`Card ${cardInfo.set}/${cardInfo.cardNumber} missing required metadata:`, {
                hasName: !!card.name,
                hasType: !!card.type,
                hasCost: card.cost !== undefined,
                hasImages: !!card.images && card.images.length > 0
              });
            }
            
            return hasMetadata;
          } catch (error) {
            console.error(`Failed to fetch card ${cardInfo.set}/${cardInfo.cardNumber}:`, error);
            return false;
          }
        }
      ),
      { 
        numRuns: 100,
        verbose: true
      }
    );
  }, 30000); // 30 second timeout for API calls

  test('returns valid image URIs for any valid card', async () => {
    await fc.assert(
      fc.asyncProperty(
        validCardIdArbitrary,
        async (cardInfo) => {
          try {
            const card = await swuCardService.getCardById(cardInfo.set, cardInfo.cardNumber);
            
            const hasValidImages = hasValidImageUris(card);
            
            if (!hasValidImages) {
              console.error(`Card ${cardInfo.set}/${cardInfo.cardNumber} has invalid image URIs:`, card.images);
            }
            
            return hasValidImages;
          } catch (error) {
            console.error(`Failed to fetch card ${cardInfo.set}/${cardInfo.cardNumber}:`, error);
            return false;
          }
        }
      ),
      { 
        numRuns: 100,
        verbose: true
      }
    );
  }, 30000);

  test('card metadata includes all SWU-specific fields', async () => {
    await fc.assert(
      fc.asyncProperty(
        validCardIdArbitrary,
        async (cardInfo) => {
          try {
            const card = await swuCardService.getCardById(cardInfo.set, cardInfo.cardNumber);
            
            // Check for SWU-specific fields
            const hasId = typeof card.id === 'string' && card.id.length > 0;
            const hasSet = typeof card.set === 'string' && card.set.length > 0;
            const hasCardNumber = typeof card.cardNumber === 'string' && card.cardNumber.length > 0;
            const hasRarity = typeof card.rarity === 'string' && Object.values(SWURarity).includes(card.rarity as SWURarity);
            const hasAspects = Array.isArray(card.aspects);
            
            const isComplete = hasId && hasSet && hasCardNumber && hasRarity && hasAspects;
            
            if (!isComplete) {
              console.error(`Card ${cardInfo.set}/${cardInfo.cardNumber} missing SWU fields:`, {
                hasId,
                hasSet,
                hasCardNumber,
                hasRarity,
                hasAspects
              });
            }
            
            return isComplete;
          } catch (error) {
            console.error(`Failed to fetch card ${cardInfo.set}/${cardInfo.cardNumber}:`, error);
            return false;
          }
        }
      ),
      { 
        numRuns: 100,
        verbose: true
      }
    );
  }, 30000);

  test('searchCardByName returns cards with complete metadata', async () => {
    const searchTerms = ['Luke', 'Vader', 'Leia', 'Han', 'Chewbacca'];
    
    await fc.assert(
      fc.asyncProperty(
        fc.constantFrom(...searchTerms),
        async (searchTerm) => {
          try {
            const cards = await swuCardService.searchCardByName(searchTerm);
            
            // Should return at least one card
            if (cards.length === 0) {
              console.error(`No cards found for search term: ${searchTerm}`);
              return false;
            }
            
            // All returned cards should have complete metadata
            const allHaveMetadata = cards.every(card => hasRequiredMetadata(card));
            
            if (!allHaveMetadata) {
              console.error(`Some cards from search "${searchTerm}" missing metadata`);
            }
            
            return allHaveMetadata;
          } catch (error) {
            console.error(`Failed to search for "${searchTerm}":`, error);
            return false;
          }
        }
      ),
      { 
        numRuns: 50, // Fewer runs for search to avoid rate limiting
        verbose: true
      }
    );
  }, 30000);

  test('cached cards return same complete metadata', async () => {
    await fc.assert(
      fc.asyncProperty(
        validCardIdArbitrary,
        async (cardInfo) => {
          try {
            // First fetch (should hit API)
            const card1 = await swuCardService.getCardById(cardInfo.set, cardInfo.cardNumber);
            
            // Second fetch (should hit cache)
            const card2 = await swuCardService.getCardById(cardInfo.set, cardInfo.cardNumber);
            
            // Both should have complete metadata
            const firstHasMetadata = hasRequiredMetadata(card1);
            const secondHasMetadata = hasRequiredMetadata(card2);
            
            // Both should be identical
            const areIdentical = JSON.stringify(card1) === JSON.stringify(card2);
            
            if (!firstHasMetadata || !secondHasMetadata || !areIdentical) {
              console.error(`Cache inconsistency for ${cardInfo.set}/${cardInfo.cardNumber}:`, {
                firstHasMetadata,
                secondHasMetadata,
                areIdentical
              });
            }
            
            return firstHasMetadata && secondHasMetadata && areIdentical;
          } catch (error) {
            console.error(`Failed to fetch card ${cardInfo.set}/${cardInfo.cardNumber}:`, error);
            return false;
          }
        }
      ),
      { 
        numRuns: 50, // Fewer runs to test caching
        verbose: true
      }
    );
  }, 30000);

  test('unit test: specific card has expected metadata structure', async () => {
    // This is a concrete example test to complement property tests
    const card = await swuCardService.getCardById('SOR', '001');
    
    // Verify structure
    expect(card).toBeDefined();
    expect(card.id).toBeDefined();
    expect(card.name).toBeDefined();
    expect(typeof card.name).toBe('string');
    expect(card.name.length).toBeGreaterThan(0);
    
    expect(card.type).toBeDefined();
    expect(Object.values(SWUCardType)).toContain(card.type);
    
    expect(card.cost).toBeDefined();
    expect(typeof card.cost).toBe('number');
    expect(card.cost).toBeGreaterThanOrEqual(0);
    
    expect(card.images).toBeDefined();
    expect(Array.isArray(card.images)).toBe(true);
    expect(card.images!.length).toBeGreaterThan(0);
    
    // Verify image URIs
    card.images!.forEach(img => {
      expect(img.url).toBeDefined();
      expect(typeof img.url).toBe('string');
      expect(img.url).toMatch(/^https?:\/\//);
    });
    
    // Verify SWU-specific fields
    expect(card.set).toBeDefined();
    expect(card.cardNumber).toBeDefined();
    expect(card.rarity).toBeDefined();
    expect(Array.isArray(card.aspects)).toBe(true);
  }, 10000);
});
