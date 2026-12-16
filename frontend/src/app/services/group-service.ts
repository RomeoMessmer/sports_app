import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { map, Observable } from 'rxjs';
import { RacePrediction } from '../pages/make-guess/make-guess';

export interface User {
  id: number;
  username: string;
}

export interface GroupInfo {
  id: number;
  name: string;
  members: number;
  password: boolean; // true = Beitritt nur mit Passwort
}

/** Ein Spieler in einer Gruppe. Wer in mehreren Gruppen tippt, kommt mehrfach vor */
export interface RankingEntry {
  rank: number;
  userId: number;
  username: string;
  groupId: number;
  group: string;
  points: number;
}

export interface Ranking {
  season: number | null;
  entries: RankingEntry[];
}

export interface Group {
  id: number;
  name: string;
  memberCount: number;
  season: number | null;
  hasStatistics: boolean; // auch aus früheren Saisons
  nextRace: {
    round: number;
    name: string;
    deadline: string; // ISO
    locked: boolean;
    myBet: string[] | null;
    betStatus: { id: number; hasBet: boolean }[]; // vor Tippschluss: nur wer getippt hat
  } | null;
  lastRaces:
    | {
        round: number;
        name: string;
        pole: string;
        fastestLap: string;
        result: string[]; // echtes Podium
        bets: Bet[];
      }[]
    | null;
  standings: Standing[];
  users: User[];
}

export interface Bet {
  userId: number;
  name: string;
  fastestLap: string;
  pole: string;
  pitStrategy: string[]; // Reifenbuchstaben
  picks: string[] | null; // null = nicht getippt
  points?: number;
}

export interface Standing {
  user_id: number;
  username: string;
  points: number;
  championship_bonus?: number | null; // in points enthalten, null = Saison läuft noch
  last_race_points: number;
}

export interface LastRace {
  name: string;
  result: string[]; // echtes Podium
  bets: RacePrediction[];
}
export interface UpcomingRace {
  name: string;
  deadline: string; // ISO
  locked: boolean;
  myBet: RacePrediction | null;
  betStatus: { name: string; hasBet: boolean }[];
}

export interface GroupData {
  groups: Group[];
}
export interface Driver {
  id: number;
  name: string;
  number: number;
  headshot_url: string;
  code: string;
  team: string;
  teamColor: string;
}
export interface DriverData {
  drivers: Driver[];
}

export interface SeasonComparisonData {
  season: number;
  bonus: number; // Bonuspunkte pro Treffer
  tolerance: number; // 0.1 = ±10 %
  final: boolean; // alle Rennen gefahren, der Bonus steht in der Gruppentabelle
  real: Record<string, number>; // {"1": 390, "81": 366, ...}
  users: { id: number; username: string; standings: Record<string, number> }[];
}

/** from und to sind Indizes in GroupStatistics.races */
export interface Stretch {
  from: number;
  to: number;
  points: number;
}

export interface MemberStatistics {
  id: number;
  username: string;
  points: number[]; // pro Rennen
  championshipBonus: number | null; // aus dem WM-Vergleich, null = Saison läuft noch
  guessed: number; // Anzahl getippter Rennen
  bestRace: Stretch | null;
  bestStretch: Stretch | null; // drei Rennen in Folge
  categories: Record<string, { hits: number; total: number } | undefined>;
}

export interface GroupStatistics {
  season: number;
  seasons: number[]; // auswählbare Saisons, die neueste zuerst
  finished: boolean;
  races: { round: number; name: string }[];
  members: MemberStatistics[];
  lead: { changes: number; longestLeader: number; racesLed: number } | null;
}

@Injectable({
  providedIn: 'root',
})
export class GroupService {
  private http = inject(HttpClient);
  private api = '/api/groups';
  getUserGroups(): Observable<GroupData> {
    return this.http.get<GroupData>(`${this.api}/get_users_groups`, { withCredentials: true });
  }

  createGroup(name: string, password?: string): Observable<Group> {
    return this.http.post<Group>(
      `${this.api}/new_group`,
      { name, password },
      { withCredentials: true },
    );
  }

  getGroupData(groupId: number): Observable<Group> {
    return this.http.get<Group>(`${this.api}/get_group_data`, {
      params: { group_id: groupId },
      withCredentials: true,
    });
  }

  getDrivers(): Observable<DriverData> {
    return this.http.get<DriverData>(`${this.api}/get_drivers`, { withCredentials: true });
  }

  postGuess(racePrediction: RacePrediction): Observable<number> {
    return this.http.post<number>(
      `${this.api}/post_guess`,
      { racePrediction },
      { withCredentials: true },
    );
  }

  getGuess(raceId: number, groupId: number): Observable<RacePrediction | null> {
    return this.http
      .get<{ guess: RacePrediction | null }>(`${this.api}/get_guess`, {
        params: { race_id: raceId, group_id: groupId },
        withCredentials: true,
      })
      .pipe(map((res) => res.guess));
  }

  getSeasonComparison(groupId: number): Observable<SeasonComparisonData> {
    return this.http.get<SeasonComparisonData>(`${this.api}/${groupId}/season_comparison`);
  }

  /** Ohne Saison: die neueste mit Ergebnissen */
  getStatistics(groupId: number, season?: string): Observable<GroupStatistics> {
    return this.http.get<GroupStatistics>(`${this.api}/${groupId}/statistics`, {
      params: season ? { season } : {},
    });
  }

  getRanking(): Observable<Ranking> {
    return this.http.get<Ranking>(`${this.api}/ranking`);
  }

  getAllGroups(): Observable<GroupInfo[]> {
    return this.http
      .get<{ groups: GroupInfo[] }>(`${this.api}/all_groups`)
      .pipe(map((res) => res.groups));
  }

  joinGroup(groupId: number, password?: string): Observable<Group> {
    return this.http.post<Group>(
      `${this.api}/join_group`,
      { groupId: groupId, password },
      { withCredentials: true },
    );
  }
}
