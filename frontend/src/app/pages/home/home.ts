import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NextRace } from '../../shared/next-race/next-race';
import { DataService } from '../../services/data-service';
import { ImageTile } from '../../shared/image-tile/image-tile';
import { AuthService } from '../../services/auth-service';
import { NextRaceService } from '../../services/next-race-service';

interface Tile {
  title: string;
  link: string;
  image: string;
}

const RULES: Tile = {
  title: 'Rules',
  link: '/rules',
  image: 'tiles/rules.svg',
};

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [NextRace, ImageTile],
  templateUrl: './home.html',
  styleUrl: './home.scss',
})
export class HomeComponent {
  private data = inject(DataService);
  home = toSignal(this.data.getHome());
  private readonly auth = inject(AuthService);
  protected readonly nextRace = inject(NextRaceService);

  readonly tiles = computed<Tile[]>(() =>
    this.auth.isLoggedIn()
      ? [
          { title: 'My Groups', link: '/groups', image: 'tiles/groups.svg' },
          { title: 'Join a Group', link: '/all_groups', image: 'tiles/join.svg' },
          RULES,
          { title: 'Worldwide Standings', link: '/standings', image: 'tiles/standings.svg' },
        ]
      : [RULES, { title: 'Sign Up', link: '/login', image: 'tiles/sign-up.svg' }],
  );

  constructor() {
    this.nextRace.load();
  }
}
