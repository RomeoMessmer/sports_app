import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface User {
  id: number;
  username: string;
}

export interface Group {
  id: number;
  name: string;
  members: number;
  standings: string;
  user_standings: string;
  currentSeason: number;
  currentRace: number;
  users: User[];
}

export interface GroupData {
  groups: Group[];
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
}
