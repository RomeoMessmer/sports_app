import { Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { filter, map } from 'rxjs';
import { NextRaceService } from '../../services/next-race-service';
import { AuthService } from '../../services/auth-service';
import { RequestGroup } from '../../widgets/request-group/request-group';
import { Logout } from '../../widgets/logout/logout';

interface Countdown {
  days: number;
  hours: number;
  minutes: number;
  seconds: number;
}

@Component({
  selector: 'app-header',
  imports: [RouterLink, Logout],
  templateUrl: './header.html',
  styleUrl: './header.scss',
})
export class Header {
  private readonly router = inject(Router);
  protected readonly nextRace = inject(NextRaceService);
  protected readonly auth = inject(AuthService);
  private now = signal(Date.now());
  readonly selected = signal<true | false>(false);

  startDate = computed(() => new Date(this.nextRace.getNextDeadline()?.nextDeadline!));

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

  readonly isHome = toSignal(
    this.router.events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map((e) => e.urlAfterRedirects === '/' || e.urlAfterRedirects.startsWith('/?')),
    ),
    { initialValue: this.router.url === '/' },
  );

  constructor() {
    this.nextRace.load();
    const id = setInterval(() => this.now.set(Date.now()), 1000);
    inject(DestroyRef).onDestroy(() => clearInterval(id));
  }

  pad(n: number) {
    return n.toString().padStart(2, '0');
  }
}
