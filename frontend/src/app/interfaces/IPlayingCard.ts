export interface IPlayingCard {
    id: string;                         // Card UUID (swuapi)
    name: string;
    subtitle?: string;
    set?: string;                       // Set code (e.g. "SOR")
    set_name?: string;
    rarity?: string;
    type?: string;
    collector_number?: string;
    image_uris?: {
      small?: string;
      normal?: string;
      large?: string;
    };
    prices?: {
      usd?: string;                     // TCGplayer market price
    };
    purchase_uris?: {
      tcgplayer?: string;
    };
    classificationConfidence: number;
    card_faces?: IPlayingCard[];
    selected?: boolean;
  }
