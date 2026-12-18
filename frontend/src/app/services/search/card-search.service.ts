import { Injectable } from '@angular/core';
import { Observable, of, map } from 'rxjs';
import { HttpClient, HttpParams } from '@angular/common/http';
import { IPlayingCard } from '../../interfaces/IPlayingCard';
import { environment } from '../../../environments/environment';
import { Game } from '../../classes/game/game';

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
    return this.http
      .get<any[]>(environment.socketUrl + '/swu-cards', { params })
      .pipe(map((cards) => ({ data: cards || [] })));
  }

  searchByOracleId(_oracleId: string): Observable<IPlayingCard> {
    return of({} as IPlayingCard);
  }
}
