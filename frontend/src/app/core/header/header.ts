import { Component, inject } from '@angular/core';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { filter, map } from 'rxjs';
import { NextRaceService } from '../../services/next-race-service';

@Component({
  selector: 'app-header',
  imports: [RouterLink],
  templateUrl: './header.html',
  styleUrl: './header.scss',
})
export class Header {
  private readonly router = inject(Router);
  protected readonly nextRace = inject(NextRaceService);

  readonly isHome = toSignal(
    this.router.events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map((e) => e.urlAfterRedirects === '/' || e.urlAfterRedirects.startsWith('/?')),
    ),
    { initialValue: this.router.url === '/' },
  );

  constructor() {
    this.nextRace.load();
  }

  pad(n: number) {
    return n.toString().padStart(2, '0');
  }
}
