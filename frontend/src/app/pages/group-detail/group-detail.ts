import { Component, computed, inject, input, numberAttribute, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { rxResource, toSignal } from '@angular/core/rxjs-interop';
import { AuthService } from '../../services/auth-service';
import { Bet, Driver, Group, GroupService } from '../../services/group-service';
import { ImageTile } from '../../shared/image-tile/image-tile';

export interface RaceToShow {
  round: number;
  name: string;
  result: string[]; // echtes Podium
  bets: Bet[];
}
@Component({
  selector: 'app-group-detail',
  imports: [DatePipe, ImageTile, RouterLink],
  templateUrl: './group-detail.html',
  styleUrl: './group-detail.scss',
})
export class GroupDetailComponent {
  readonly id = input.required({ transform: numberAttribute });
  readonly groupService = inject(GroupService);
  private readonly auth = inject(AuthService);
  readonly currentUserId = computed(() => this.auth.user()?.id ?? null);

  readonly groupResource = rxResource({
    params: () => this.id(),
    stream: ({ params }) => this.groupService.getGroupData(params),
  });

  readonly group = computed(() => this.groupResource.value() ?? null);

  /** Nach dem letzten Rennen enthält die Tabelle den Bonus aus dem WM-Vergleich */
  readonly hasChampionshipBonus = computed(
    () => this.group()?.standings.some((s) => s.championship_bonus != null) ?? false,
  );

  readonly missingBets = computed(
    () => this.group()?.nextRace?.betStatus.filter((b) => !b.hasBet).length ?? 0,
  );

  readonly inviteCopied = signal(false);

  async copyInvite() {
    const group = this.group();
    if (!group) return;
    const link = `${location.origin}/groups/${group.id}/join`;
    try {
      await navigator.clipboard.writeText(link);
    } catch {
      // Ohne HTTPS gibt es keine Zwischenablage, dann den Link zum Kopieren anzeigen
      window.prompt('Einladungslink kopieren:', link);
      return;
    }
    this.inviteCopied.set(true);
    setTimeout(() => this.inviteCopied.set(false), 2000);
  }

  getUserById(userId: number) {
    const group = this.group();
    return group?.users.find((m) => m.id === userId)?.username ?? 'Unbekannt';
  }

  /** null = noch nichts ausgewählt → das letzte Rennen anzeigen */
  readonly selectedRound = signal<number | null>(null);

  readonly finishedRaces = computed(() =>
    [...(this.group()?.lastRaces ?? [])].sort((a, b) => a.round - b.round),
  );

  readonly raceBeingShown = computed(() => {
    const races = this.finishedRaces();
    if (!races.length) return null;
    const round = this.selectedRound();
    return races.find((r) => r.round === round) ?? races[races.length - 1];
  });

  /** Eine Zeile pro Mitglied, auch ohne Tipp: So bleibt die Box bei jedem Rennen gleich hoch. */
  readonly betRows = computed(() => {
    const bets = this.raceBeingShown()?.bets ?? [];
    return (this.group()?.users ?? []).map((user) => ({
      userId: user.id,
      bet: bets.find((bet) => bet.userId === user.id) ?? null,
    }));
  });

  readonly hasPrevious = computed(() => {
    const shown = this.raceBeingShown();
    return !!shown && this.finishedRaces().some((r) => r.round < shown.round);
  });

  readonly hasNext = computed(() => {
    const shown = this.raceBeingShown();
    return !!shown && this.finishedRaces().some((r) => r.round > shown.round);
  });

  updateRaceBeingShown(step: 1 | -1) {
    const races = this.finishedRaces();
    const shown = this.raceBeingShown();
    if (!shown) return;
    const index = races.findIndex((r) => r.round === shown.round) + step;
    if (index >= 0 && index < races.length) {
      this.selectedRound.set(races[index].round);
    }
  }

  isHit(pick: string, index: number): boolean {
    return this.raceBeingShown()?.result?.[index] === pick;
  }

  /** Hat der eingeloggte User für das nächste Rennen schon getippt? */
  readonly hasBet = computed(() => {
    const userId = this.currentUserId();
    const status = this.group()?.nextRace?.betStatus;
    if (userId === null || !status) return false;
    return status.some((member) => member.id === userId && member.hasBet);
  });
}
