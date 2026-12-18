export interface ISWUCard {
  id: string;                    // Unique card identifier
  name: string;                  // Card name
  subtitle?: string;             // Card subtitle (for unique characters)
  
  // SWU-specific properties
  type: SWUCardType;            // Unit, Event, Upgrade, Leader, Base
  aspects: SWUAspect[];         // Vigilance, Command, Aggression, Cunning, Heroism, Villainy
  cost: number;                 // Resource cost to play
  power?: number;               // Attack power (for units)
  hp?: number;                  // Health points (for units/bases)
  
  // Card text
  traits?: string[];            // e.g., ["Vehicle", "Transport"]
  abilities?: string[];         // Card abilities text
  
  // Set information
  set: string;                  // Set code (e.g., "SOR" for Spark of Rebellion)
  set_name: string;             // Full set name
  rarity: SWURarity;            // Common, Uncommon, Rare, Legendary, Special
  collector_number: string;     // Card number in set
  
  // Images
  image_uris: {
    small: string;
    normal: string;
    large: string;
  };
  
  // Arena-specific
  arena?: SWUArena;             // Ground, Space (for units)
  unique?: boolean;             // Whether card is unique
  
  // Detection metadata
  classificationConfidence?: number;
  allGuesses?: ISWUCard[];
}

export enum SWUCardType {
  Unit = "Unit",
  Event = "Event", 
  Upgrade = "Upgrade",
  Leader = "Leader",
  Base = "Base"
}

export enum SWUAspect {
  Vigilance = "Vigilance",
  Command = "Command",
  Aggression = "Aggression",
  Cunning = "Cunning",
  Heroism = "Heroism",
  Villainy = "Villainy"
}

export enum SWURarity {
  Common = "Common",
  Uncommon = "Uncommon",
  Rare = "Rare",
  Legendary = "Legendary",
  Special = "Special"
}

export enum SWUArena {
  Ground = "Ground",
  Space = "Space"
}
