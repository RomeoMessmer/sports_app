import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map, startWith } from 'rxjs';

export interface NextRace {
  name: string;
  location?: string;
  country?: string;
  round?: number;
  start: string; // ISO-Datum
}

@Injectable({ providedIn: 'root' })
export class NextRaceService {
  private readonly http = inject(HttpClient);

  readonly race = signal<NextRace | null>(null);

  private readonly now = toSignal(
    interval(1000).pipe(
      startWith(0),
      map(() => Date.now()),
    ),
    { initialValue: Date.now() },
  );

  readonly countdown = computed(() => {
    const race = this.race();
    if (!race) return null;
    const diff = Math.max(0, new Date(race.start).getTime() - this.now());
    return {
      days: Math.floor(diff / 86_400_000),
      hours: Math.floor(diff / 3_600_000) % 24,
      minutes: Math.floor(diff / 60_000) % 60,
      seconds: Math.floor(diff / 1000) % 60,
      started: diff === 0,
    };
  });

  load() {
    if (this.race()) return;
    this.http
      .get<{ next_race: NextRace | null }>('/api/home/')
      .subscribe((res) => this.race.set(res.next_race));
  }
}
