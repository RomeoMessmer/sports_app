import { Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { DatePipe } from '@angular/common';

interface Countdown {
  days: number;
  hours: number;
  minutes: number;
  seconds: number;
}

@Component({
  selector: 'app-next-race',
  standalone: true,
  imports: [DatePipe],
  templateUrl: './next-race.html',
  styleUrl: './next-race.scss',
})
export class NextRace {
  /** Name of the Grand Prix, e.g. "United States Grand Prix" */
  name = input.required<string>();
  /** City / circuit location, e.g. "Austin" */
  location = input<string>('');
  country = input<string>('');
  round = input<number | null>(null);
  /** Start time as ISO string in UTC, e.g. "2026-10-25T19:00:00Z" */
  start = input.required<string>();
  /** Text above the countdown */
  label = input<string>('Nächste Session in');

  private now = signal(Date.now());

  startDate = computed(() => new Date(this.start()));

  private remainingMs = computed(() => Math.max(0, this.startDate().getTime() - this.now()));

  isLive = computed(() => this.remainingMs() === 0);

  countdown = computed<Countdown>(() => {
    const total = Math.floor(this.remainingMs() / 1000);
    return {
      days: Math.floor(total / 86400),
      hours: Math.floor((total % 86400) / 3600),
      minutes: Math.floor((total % 3600) / 60),
      seconds: total % 60,
    };
  });

  constructor() {
    const id = setInterval(() => this.now.set(Date.now()), 1000);
    inject(DestroyRef).onDestroy(() => clearInterval(id));
  }

  pad(value: number): string {
    return value.toString().padStart(2, '0');
  }
}
