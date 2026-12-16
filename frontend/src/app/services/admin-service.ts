import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { map, Observable } from 'rxjs';

/** true = richtig, false = falsch, null = noch offen */
export type Verdict = boolean | null;

export interface AdminRace {
  id: number;
  year: number;
  round: number;
  name: string;
  open: number; // Anzahl offener Bewertungen
}

export interface JudgedGuess {
  id: number;
  group: string;
  username: string;
  boldPrediction: string | null;
  verdict: Verdict;
  dotd: string | null; // getippter Fahrer-Code
  points: number;
}

export interface JudgedPerformer {
  driver: string; // Fahrer-Code
  verdict: Verdict;
  pickedBy: string[];
}

export interface RaceJudgments {
  id: number;
  round: number;
  name: string;
  drivers: { code: string; name: string }[];
  dotd: string | null; // echter Driver of the Day
  guesses: JudgedGuess[];
  overperformers: JudgedPerformer[];
  underperformers: JudgedPerformer[];
}

export interface JudgmentUpdate {
  dotd: string | null;
  bold: Record<string, Verdict>; // Tipp-ID → Bewertung
  overperformer: Record<string, Verdict>; // Fahrer-Code → Bewertung
  underperformer: Record<string, Verdict>;
}

@Injectable({ providedIn: 'root' })
export class AdminService {
  private http = inject(HttpClient);
  private api = '/api/admin';

  getRaces(): Observable<AdminRace[]> {
    return this.http.get<{ races: AdminRace[] }>(`${this.api}/races`).pipe(map((res) => res.races));
  }

  getRace(raceId: number): Observable<RaceJudgments> {
    return this.http.get<RaceJudgments>(`${this.api}/races/${raceId}`);
  }

  saveJudgments(raceId: number, update: JudgmentUpdate): Observable<RaceJudgments> {
    return this.http.put<RaceJudgments>(`${this.api}/races/${raceId}/judgments`, update);
  }
}
