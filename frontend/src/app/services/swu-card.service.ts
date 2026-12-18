import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, of } from 'rxjs';
import { catchError, map, tap } from 'rxjs/operators';
import { ISWUCard } from '../interfaces/swu-card.interface';
import { environment } from '../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class SWUCardService {
  private cache: Map<string, { card: ISWUCard; timestamp: number }> = new Map();
  private cacheExpiry: number = 3600000; // 1 hour in milliseconds

  constructor(private http: HttpClient) {}

  /**
   * Search for cards by name
   */
  searchCardByName(name: string): Observable<ISWUCard[]> {
    if (!name || name.trim().length === 0) {
      return of([]);
    }

    const params = new HttpParams().set('name', name.trim());
    
    return this.http.get<ISWUCard[]>(`${environment.socketUrl}/swu-cards/search`, { params })
      .pipe(
        map(cards => cards || []),
        catchError(error => {
          console.error('Error searching SWU cards:', error);
          return of([]);
        })
      );
  }

  /**
   * Get a specific card by ID
   */
  getCardById(id: string): Observable<ISWUCard | null> {
    // Check cache first
    const cached = this.getCached(id);
    if (cached) {
      return of(cached);
    }

    return this.http.get<ISWUCard>(`${environment.socketUrl}/swu-cards/${id}`)
      .pipe(
        tap(card => {
          if (card) {
            this.setCached(id, card);
          }
        }),
        catchError(error => {
          console.error(`Error fetching SWU card ${id}:`, error);
          return of(null);
        })
      );
  }

  /**
   * Get all cards from a specific set
   */
  getCardsBySet(setCode: string): Observable<ISWUCard[]> {
    if (!setCode || setCode.trim().length === 0) {
      return of([]);
    }

    const params = new HttpParams().set('set', setCode.trim());
    
    return this.http.get<ISWUCard[]>(`${environment.socketUrl}/swu-cards/set`, { params })
      .pipe(
        map(cards => cards || []),
        catchError(error => {
          console.error(`Error fetching cards from set ${setCode}:`, error);
          return of([]);
        })
      );
  }

  /**
   * Get all available cards
   */
  getAllCards(): Observable<ISWUCard[]> {
    return this.http.get<ISWUCard[]>(`${environment.socketUrl}/swu-cards`)
      .pipe(
        map(cards => cards || []),
        catchError(error => {
          console.error('Error fetching all SWU cards:', error);
          return of([]);
        })
      );
  }

  /**
   * Get card from cache if available and not expired
   */
  private getCached(key: string): ISWUCard | null {
    const cached = this.cache.get(key);
    if (!cached) {
      return null;
    }

    const now = Date.now();
    if (now - cached.timestamp > this.cacheExpiry) {
      this.cache.delete(key);
      return null;
    }

    return cached.card;
  }

  /**
   * Store card in cache with timestamp
   */
  private setCached(key: string, card: ISWUCard): void {
    this.cache.set(key, {
      card,
      timestamp: Date.now()
    });
  }

  /**
   * Clear all cached cards
   */
  clearCache(): void {
    this.cache.clear();
  }

  /**
   * Remove expired entries from cache
   */
  cleanupCache(): void {
    const now = Date.now();
    const keysToDelete: string[] = [];

    this.cache.forEach((value, key) => {
      if (now - value.timestamp > this.cacheExpiry) {
        keysToDelete.push(key);
      }
    });

    keysToDelete.forEach(key => this.cache.delete(key));
  }
}
