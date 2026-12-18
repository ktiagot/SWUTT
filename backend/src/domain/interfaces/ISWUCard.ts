/**
 * Star Wars Unlimited Card Interface
 * Based on SWU-DB API structure
 */

export interface ISWUCard {
  // Core identification
  id: string;                           // Unique card identifier (set + cardNumber)
  name: string;                         // Card name
  title?: string;                       // Card subtitle (for unique characters)
  
  // SWU-specific properties
  type: SWUCardType;                    // Unit, Event, Upgrade, Leader, Base
  aspects: SWUAspect[];                 // Card aspects (Vigilance, Command, etc.)
  cost: number;                         // Resource cost to play
  power?: number;                       // Attack power (for units)
  hitPoints?: number;                   // Health points (for units/bases)
  
  // Card text and abilities
  traits?: string[];                    // e.g., ["Vehicle", "Transport"]
  frontText?: string;                   // Front face ability text
  backText?: string;                    // Back face ability text (for double-sided cards)
  epicActionText?: string;              // Epic action text (for leaders)
  
  // Set information
  set: string;                          // Set code (e.g., "SOR" for Spark of Rebellion)
  setName?: string;                     // Full set name
  cardNumber: string;                   // Card number in set
  rarity: SWURarity;                    // Common, Uncommon, Rare, Legendary, Special
  
  // Images
  images?: ISWUCardImage[];             // Array of image objects (front/back)
  
  // Arena and uniqueness
  arena?: SWUArena;                     // Ground, Space (for units)
  unique?: boolean;                     // Whether card is unique
  
  // Double-sided cards
  doubleSided?: boolean;                // Whether card has two sides
  frontLandscape?: boolean;             // Whether front is landscape orientation
  backLandscape?: boolean;              // Whether back is landscape orientation
  
  // Additional metadata
  artist?: string;                      // Card artist name
  spoilerSourceUrl?: string;            // URL where card was first revealed
  
  // Detection metadata (added by Card_Identifier)
  classificationConfidence?: number;    // Confidence score from ML model
  allGuesses?: ISWUCard[];              // Alternative card matches
}

export interface ISWUCardImage {
  face: 'front' | 'back';               // Which face of the card
  url: string;                          // CDN URL to card image
}

export enum SWUCardType {
  Unit = 'Unit',
  Event = 'Event',
  Upgrade = 'Upgrade',
  Leader = 'Leader',
  Base = 'Base'
}

export enum SWUAspect {
  Vigilance = 'Vigilance',
  Command = 'Command',
  Aggression = 'Aggression',
  Cunning = 'Cunning',
  Heroism = 'Heroism',
  Villainy = 'Villainy'
}

export enum SWURarity {
  Common = 'Common',
  Uncommon = 'Uncommon',
  Rare = 'Rare',
  Legendary = 'Legendary',
  Special = 'Special'
}

export enum SWUArena {
  Ground = 'Ground',
  Space = 'Space'
}

/**
 * Creates a slim version of an SWU card with only essential fields
 * Used to reduce payload size when transmitting cards over WebSocket
 */
export const slimSWUCard = (card: ISWUCard): ISWUCard => {
  const slimObj: ISWUCard = {
    id: card.id,
    name: card.name,
    type: card.type,
    aspects: card.aspects,
    cost: card.cost,
    set: card.set,
    cardNumber: card.cardNumber,
    rarity: card.rarity
  };

  // Include title if present
  if (card.title) {
    slimObj.title = card.title;
  }

  // Include power and HP for units/bases
  if (card.power !== undefined) {
    slimObj.power = card.power;
  }
  if (card.hitPoints !== undefined) {
    slimObj.hitPoints = card.hitPoints;
  }

  // Include arena for units
  if (card.arena) {
    slimObj.arena = card.arena;
  }

  // Include unique flag
  if (card.unique) {
    slimObj.unique = card.unique;
  }

  // Include only normal image URL (front face)
  if (card.images && card.images.length > 0) {
    const frontImage = card.images.find(img => img.face === 'front');
    if (frontImage) {
      slimObj.images = [{ face: 'front', url: frontImage.url }];
    }
  }

  // Include classification confidence if present
  if (card.classificationConfidence !== undefined && card.classificationConfidence > 0) {
    slimObj.classificationConfidence = card.classificationConfidence;
  }

  // Include alternative guesses (also slimmed)
  if (card.allGuesses && card.allGuesses.length > 0) {
    slimObj.allGuesses = card.allGuesses.map(guess => slimSWUCard(guess));
  }

  return slimObj;
};

/**
 * Type guard to check if a card is an SWU card
 */
export const isSWUCard = (card: any): card is ISWUCard => {
  return (
    card &&
    typeof card.id === 'string' &&
    typeof card.name === 'string' &&
    typeof card.type === 'string' &&
    Array.isArray(card.aspects) &&
    typeof card.cost === 'number' &&
    typeof card.set === 'string' &&
    typeof card.cardNumber === 'string' &&
    typeof card.rarity === 'string'
  );
};
