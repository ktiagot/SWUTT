import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, of } from 'rxjs';
import { catchError, map, shareReplay } from 'rxjs/operators';

/** Rules text of one keyword in one language. */
export interface KeywordText {
  summary: string;
  rules: string[];
}

/** One entry of assets/data/keywords.json (Comprehensive Rules, keywords 5-21). */
export interface KeywordEntry {
  id: string;
  name: string;
  item: number;
  en: KeywordText;
  'pt-br': KeywordText;
  es?: KeywordText;
}

/** Languages a keyword entry can have (English is the original). */
export type KeywordLang = 'en' | 'pt-br' | 'es';

interface KeywordFile {
  source: string;
  keywords: KeywordEntry[];
}

/** "Raid 2", "Smuggle [3 resources]", "Bounty —" -> "raid" / "smuggle" / "bounty". */
export function keywordId(name: string): string {
  const first = (name || '').trim().split(/[\s[—–-]/)[0];
  return first.toLowerCase().replace(/[^a-z]/g, '');
}

/**
 * Keyword rules for the "Additional information" guide of a recognised card.
 * The card's keyword names come from the cards API (swuapi "keywords").
 */
@Injectable({ providedIn: 'root' })
export class KeywordService {
  private readonly byId$: Observable<Map<string, KeywordEntry>>;

  constructor(http: HttpClient) {
    this.byId$ = http.get<KeywordFile>('assets/data/keywords.json').pipe(
      map((file) => new Map((file?.keywords || []).map((k) => [k.id, k]))),
      catchError(() => of(new Map<string, KeywordEntry>())),
      shareReplay(1),
    );
  }

  /** Rules for the card's keywords, in the order of the rules document, without duplicates. */
  forCard(card: { keywords?: string[] } | null | undefined): Observable<KeywordEntry[]> {
    const ids = Array.from(new Set((card?.keywords || []).map(keywordId).filter(Boolean)));
    if (ids.length === 0) {
      return of([]);
    }
    return this.byId$.pipe(
      map((byId) =>
        ids
          .map((id) => byId.get(id))
          .filter((k): k is KeywordEntry => !!k)
          .sort((a, b) => a.item - b.item),
      ),
    );
  }
}
