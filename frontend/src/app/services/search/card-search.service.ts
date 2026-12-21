import { Injectable } from '@angular/core';
import { Observable, of, map, catchError } from 'rxjs';
import { HttpClient, HttpParams } from '@angular/common/http';
import { IPlayingCard } from '../../interfaces/IPlayingCard';
import { ITableCard } from '../../interfaces/ITableCard';
import { environment } from '../../../environments/environment';
import { Game } from '../../classes/game/game';

/** Printing shown for a card that has several (the plain one, then the most common alternatives). */
const VARIANT_ORDER = ['Standard', 'Hyperspace', 'Standard Foil', 'Hyperspace Foil', 'Showcase'];

/** Card as returned by the backend /swu-cards search (fields used here). */
interface SearchResultCard {
  id: string;
  name: string;
  subtitle?: string;
  type?: string;
  hp?: number | null;
  set?: string;
  collector_number?: string;
  variant?: string;
  aspects?: string[];
  frontImageUrl?: string;
  backImageUrl?: string;
  image_uris?: { normal?: string };
}

@Injectable({
  providedIn: 'root',
})
export class CardSearchService {
  constructor(private http: HttpClient) {}

  searchCards(query: string, _fuzzy: boolean = true, _game: Game, _options: any): Observable<any> {
    if (!query || query.length < 2) {
      return of({ data: [] });
    }
    const params = new HttpParams().set('name', query);
    // One result per card: the same card in Foil, Hyperspace, Showcase... looked like duplicates
    return this.http
      .get<SearchResultCard[]>(environment.socketUrl + '/swu-cards', { params })
      .pipe(map((cards) => ({ data: CardSearchService.firstPrintings(cards || []) })));
  }

  /**
   * Leaders or bases by name, one entry per card (printings collapsed, the
   * Standard one preferred), as slim table cards.
   */
  searchTableCards(query: string, type: 'Leader' | 'Base'): Observable<ITableCard[]> {
    if (!query || query.trim().length < 2) {
      return of([]);
    }
    const params = new HttpParams().set('name', query.trim()).set('type', type);
    return this.http.get<SearchResultCard[]>(environment.socketUrl + '/swu-cards', { params }).pipe(
      map((cards) => CardSearchService.collapsePrintings((cards || []).filter((c) => c?.type === type))),
      catchError(() => of([])),
    );
  }

  private static collapsePrintings(cards: SearchResultCard[]): ITableCard[] {
    return CardSearchService.firstPrintings(cards).map((c) => CardSearchService.toTableCard(c));
  }

  /**
   * One printing per card (same name and subtitle), the Standard one preferred,
   * keeping the order in which the cards first appear.
   */
  static firstPrintings<T extends SearchResultCard>(cards: T[]): T[] {
    const rank = (v: string | undefined) => {
      const i = VARIANT_ORDER.indexOf(v || '');
      return i < 0 ? VARIANT_ORDER.length : i;
    };
    const best = new Map<string, T>();
    for (const card of cards) {
      const key = `${card.name}|${card.subtitle || ''}`;
      const current = best.get(key);
      if (!current || rank(card.variant) < rank(current.variant)) {
        best.set(key, card);
      }
    }
    return Array.from(best.values());
  }

  /** Only what the header and the other players need. */
  static toTableCard(card: SearchResultCard): ITableCard {
    const front = card.frontImageUrl || card.image_uris?.normal || '';
    const out: ITableCard = {
      id: card.id,
      name: card.name,
      subtitle: card.subtitle || undefined,
      type: card.type === 'Base' ? 'Base' : 'Leader',
      hp: typeof card.hp === 'number' ? card.hp : undefined,
      set: card.set || undefined,
      collector_number: card.collector_number || undefined,
      variant: card.variant || undefined,
      aspects: card.aspects?.length ? card.aspects : undefined,
      frontImageUrl: front,
      backImageUrl: card.backImageUrl || undefined,
    };
    (Object.keys(out) as (keyof ITableCard)[]).forEach((k) => out[k] === undefined && delete out[k]);
    return out;
  }

  searchByOracleId(_oracleId: string): Observable<IPlayingCard> {
    return of({} as IPlayingCard);
  }
}
