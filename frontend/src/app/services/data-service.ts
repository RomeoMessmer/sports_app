import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface NextRace {
  id: number;
  name: string;
  location: string;
  country: string;
  round: number;
  start: string; // ISO-String in UTC
}

export interface Group {
  id: number;
  name: string;
  currentSeason: number;
  currentRace: number;
}

export interface HomeData {
  groups: Group[];
  next_race: NextRace | null;
  demo: boolean; // öffentliche Demo: Anmeldung ohne Passwort, nur Tippen möglich
}

/** Betreiber der Seite. Leer, wenn auf dem Server nichts eingetragen ist */
export interface Legal {
  name: string;
  address: string[];
  email: string;
  host: string;
  demo: boolean;
}

@Injectable({ providedIn: 'root' })
export class DataService {
  private http = inject(HttpClient);
  private api = '/api/home';

  getHome(): Observable<HomeData> {
    return this.http.get<HomeData>(`${this.api}/`, { withCredentials: true });
  }

  getLegal(): Observable<Legal> {
    return this.http.get<Legal>(`${this.api}/legal`);
  }
}
