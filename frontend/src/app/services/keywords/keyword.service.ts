import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, of } from 'rxjs';
import { catchError, map, shareReplay } from 'rxjs/operators';

/** Rules text of one keyword in one language. */
export interface KeywordText {
  summary: string;
  rules: string[];
}

/** One entry of assets/data/keywords.json (Comprehensive Rules: keywords 5-21, tokens 3.7). */
export interface KeywordEntry {
  id: string;
  name: string;
  item: number;
  en: KeywordText;
  'pt-br': KeywordText;
  es?: KeywordText;
}

/** A token of rule 3.7; "match" is a case-insensitive regex for the card text that names it. */
export interface TokenEntry extends KeywordEntry {
  match?: string;
}

/** Languages a keyword entry can have (English is the original). */
export type KeywordLang = 'en' | 'pt-br' | 'es';

interface KeywordFile {
  source: string;
  keywords: KeywordEntry[];
  tokens?: TokenEntry[];
  /** Triggers (7.6) and terms (8.33-8.38) found in the card text, same shape as tokens. */
  terms?: TokenEntry[];
}

/** Card fields used to pick the rules: API keyword names and the ability text (both sides). */
export interface GuideCard {
  keywords?: string[];
  text?: string;
}

/** "Raid 2", "Smuggle [3 resources]", "Bounty —" -> "raid" / "smuggle" / "bounty". */
export function keywordId(name: string): string {
  const first = (name || '').trim().split(/[\s[—–-]/)[0];
  return first.toLowerCase().replace(/[^a-z]/g, '');
}

/**
 * Tokens the card mentions: "X-Wing token", "an Experience token"... in its
 * text, plus the Shield token of the Shielded keyword.
 */
export function tokenIdsFor(card: GuideCard | null | undefined, tokens: TokenEntry[]): string[] {
  const text = card?.text || '';
  const keywords = (card?.keywords || []).map(keywordId);
  return tokens
    .filter((t) => !!t.match)
    .filter((t) => new RegExp(t.match!, 'i').test(text) || (t.id === 'shield' && keywords.includes('shielded')))
    .map((t) => t.id);
}

/**
 * Card has something for the "Additional information" guide. Sync (no rules
 * file needed): any API keyword, or the word "token" / "use the Force" in its text.
 */
export function hasGuideInfo(card: GuideCard | null | undefined): boolean {
  if (Array.isArray(card?.keywords) && card!.keywords.length > 0) return true;
  return GUIDE_TEXT.test(card?.text || '');
}

/** Words in a card text that have an entry (tokens, triggers 7.6, terms 8.33-8.38). */
const GUIDE_TEXT =
  /\btokens?\b|\buse the force\b|\bthe force is with you\b|\bwhen played\b|\bwhen defeated\b|\bon attack\b|\bon defense\b|\battack ends\b|\bcaptur\w*\b|\brescue\w*\b|\bindirect damage\b|\bdisclose\w*\b/i;

/**
 * Rules for the "Additional information" guide of a recognised card: its
 * keywords (names from the cards API) and the tokens it mentions.
 */
@Injectable({ providedIn: 'root' })
export class KeywordService {
  private readonly file$: Observable<{ byId: Map<string, KeywordEntry>; tokens: TokenEntry[]; terms: TokenEntry[] }>;

  constructor(http: HttpClient) {
    this.file$ = http.get<KeywordFile>('assets/data/keywords.json').pipe(
      map((file) => ({
        byId: new Map((file?.keywords || []).map((k) => [k.id, k])),
        tokens: file?.tokens || [],
        terms: file?.terms || [],
      })),
      catchError(() =>
        of({ byId: new Map<string, KeywordEntry>(), tokens: [] as TokenEntry[], terms: [] as TokenEntry[] }),
      ),
      shareReplay(1),
    );
  }

  /**
   * Keyword rules in the order of the rules document, without duplicates, then
   * the triggers/terms in the card text (When Played, Capture...), then each
   * token the card mentions (only the specific token, not the general rules).
   */
  forCard(card: GuideCard | null | undefined): Observable<KeywordEntry[]> {
    const ids = Array.from(new Set((card?.keywords || []).map(keywordId).filter(Boolean)));
    if (!hasGuideInfo(card)) {
      return of([]);
    }
    return this.file$.pipe(
      map(({ byId, tokens, terms }) => {
        const keywordRules = ids
          .map((id) => byId.get(id))
          .filter((k): k is KeywordEntry => !!k)
          .sort((a, b) => a.item - b.item);
        const pick = (list: TokenEntry[]) => {
          const found = tokenIdsFor(card, list);
          return list.filter((t) => found.includes(t.id)).sort((a, b) => a.item - b.item);
        };
        return [...keywordRules, ...pick(terms), ...pick(tokens)];
      }),
    );
  }
}
