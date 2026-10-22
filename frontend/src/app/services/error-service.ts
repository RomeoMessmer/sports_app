import { Injectable, signal } from '@angular/core';

export interface AppError {
  title: string;
  message: string;
}

@Injectable({ providedIn: 'root' })
export class ErrorService {
  private readonly _current = signal<AppError | null>(null);
  readonly current = this._current.asReadonly();

  show(message: string, title = 'Etwas ist schiefgelaufen') {
    this._current.set({ title, message });
  }

  clear() {
    this._current.set(null);
  }
}
