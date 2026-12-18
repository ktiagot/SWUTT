export interface IPlayingCard {
    id: string;                          // Card UUID (swuapi)
    name: string;
    subtitle?: string;
    set?: string;                        // Set code (e.g. "SOR")
    set_name?: string;
    rarity?: string;
    type?: string;
    collector_number?: string;
    image_uris?: {
      small?: string;
      normal?: string;
      large?: string;
    };
    classificationConfidence?: number;
    card_faces?: IPlayingCard[];
    allGuesses?: IPlayingCard[];
    life_total?: number;
    /** Side seen by the camera ("back" = leader unit side). */
    scannedSide?: string;
    frontImageUrl?: string;
    backImageUrl?: string;
    sharedBy?: string;
    sharedById?: string;
}

export const slimCard = (card: IPlayingCard): IPlayingCard => {
  const slimObj: IPlayingCard = {
    id: card.id,
    name: card.name
  };

  if (card.image_uris) {
    slimObj.image_uris = {
      normal: card.image_uris?.normal
    };
  }

  if (card.card_faces) {
    slimObj.card_faces = card.card_faces.map(c => slimCard(c));
  }

  if (card.classificationConfidence > 0) {
    slimObj.classificationConfidence = card.classificationConfidence;
  }

  if (card.allGuesses) {
    slimObj.allGuesses = card.allGuesses.map(c => slimCard(c));
  }

  if (card.life_total) {
    slimObj.life_total = card.life_total;
  }

  for (const key of ['subtitle', 'scannedSide', 'frontImageUrl', 'backImageUrl', 'sharedBy', 'sharedById'] as const) {
    if (card[key]) {
      slimObj[key] = card[key];
    }
  }

  return slimObj;
};

