import { Injectable, inject, signal, computed } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, of, tap, catchError, map } from 'rxjs';

export interface User {
  id: number;
  email: string;
  username: string;
  isAdmin: boolean;
}

export interface RegisterData {
  email: string;
  username: string;
  password: string;
  inviteCode: string;
}

export interface AuthData {
  token: string;
  user: User;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private api = '/api/auth';

  // Zustand
  private readonly _user = signal<User | null>(null);
  readonly user = this._user.asReadonly();
  readonly isLoggedIn = computed(() => this._user() !== null);
  readonly isAdmin = computed(() => this._user()?.isAdmin ?? false);

  // Aktionen
  login(email: string, password: string): Observable<AuthData> {
    return this.http.post<AuthData>(`${this.api}/login`, { email, password }).pipe(
      tap(({ token, user }) => {
        localStorage.setItem('token', token);
        this._user.set(user);
      }),
    );
  }

  /** Nur im Demo-Modus des Servers möglich */
  loginDemo(): Observable<AuthData> {
    return this.http.post<AuthData>(`${this.api}/demo`, {}).pipe(
      tap(({ token, user }) => {
        localStorage.setItem('token', token);
        this._user.set(user);
      }),
    );
  }

  register(data: RegisterData): Observable<AuthData> {
    return this.http.post<AuthData>(`${this.api}/register`, data).pipe(
      tap(({ token, user }) => {
        localStorage.setItem('token', token);
        this._user.set(user);
      }),
    );
  }

  /** Meldet alle anderen Geräte ab, dieses bekommt ein neues Token. */
  changePassword(currentPassword: string, newPassword: string): Observable<{ token: string }> {
    return this.http
      .post<{ token: string }>(`${this.api}/change_password`, { currentPassword, newPassword })
      .pipe(tap(({ token }) => localStorage.setItem('token', token)));
  }

  logout(): Observable<void> {
    return this.http.post<void>(`${this.api}/logout`, {}).pipe(
      tap(() => {
        this._user.set(null);
        localStorage.removeItem('token');
      }),
    );
  }

  restore() {
    const token = localStorage.getItem('token');
    if (!token) return of(null);

    return this.http.get<User>(`${this.api}/me`).pipe(
      // prüft, ob das Token noch gültig ist
      tap((user) => this._user.set(user)),
      catchError(() => {
        localStorage.removeItem('token');
        return of(null);
      }),
    );
  }

  loadCurrentUser(): Observable<User | null> {
    return this.http.get<User>(`${this.api}/me`).pipe(
      tap((user) => this._user.set(user)),
      catchError(() => {
        this._user.set(null);
        return of(null);
      }),
    );
  }
}
