import { Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { AuthService } from '../../services/auth-service';
import { GroupService } from '../../services/group-service';

/** Weltweite Rangliste: alle Spieler aller Gruppen */
@Component({
  selector: 'app-ranking',
  templateUrl: './ranking.html',
  styleUrl: './ranking.scss',
})
export class RankingPage {
  private readonly groupService = inject(GroupService);
  private readonly auth = inject(AuthService);

  readonly ranking = rxResource({ stream: () => this.groupService.getRanking() });
  readonly data = computed(() => (this.ranking.hasValue() ? this.ranking.value() : undefined));
  readonly currentUserId = computed(() => this.auth.user()?.id ?? null);
}
