import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map, startWith } from 'rxjs';

export interface NextRace {
  id: number;
  name: string;
  location?: string;
  country?: string;
  round?: number;
  sprint: boolean;
  deadlineSprintQuali?: string; // ISO-Datum
  deadlineSprint?: string; // ISO-Datum
  deadlineQuali?: string; // ISO-Datum
  deadlineRace?: string; // ISO-Datum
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
    return this.getNextDeadline();
  });

  load() {
    if (this.race()) return;
    this.http
      .get<{ next_race: NextRace | null }>('/api/home/')
      .subscribe((res) => this.race.set(res.next_race));
  }

  getNextDeadline() {
    const race = this.race();
    if (!race) return null;
    const deadlines = [
      race.deadlineSprintQuali,
      race.deadlineSprint,
      race.deadlineQuali,
      race.deadlineRace,
    ]
      .filter((d): d is string => !!d)
      .map((d) => new Date(d).getTime())
      .sort((a, b) => a - b);
    const now = Date.now();
    const nextDeadline = deadlines.find((d) => d > now);
    if (!nextDeadline) return null;
    const diff = nextDeadline - now;
    return {
      days: Math.floor(diff / 86_400_000),
      hours: Math.floor(diff / 3_600_000) % 24,
      minutes: Math.floor(diff / 60_000) % 60,
      seconds: Math.floor(diff / 1000) % 60,
      started: diff === 0,
      nextDeadline: new Date(nextDeadline).toISOString(),
    };
  }
}
