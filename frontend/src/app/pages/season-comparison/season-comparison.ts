import { Component, computed, effect, inject, input, numberAttribute, signal } from '@angular/core';
import { rxResource, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { map } from 'rxjs';

import { Driver, GroupService } from '../../services/group-service'; // Pfad anpassen
import { AuthService } from '../../services/auth-service'; // Pfad anpassen

/**
 * hit      = richtiger Platz UND Punkte im Fenster → Bonus
 * position = richtiger Platz, aber Punkte außerhalb des Fensters
 * points   = Punkte im Fenster, aber falscher Platz
 * none     = weder noch
 */
export type RowStatus = 'hit' | 'position' | 'points' | 'none';

interface Ranked {
  position: number;
  driver: string; // Startnummer als String
  points: number;
  code: string;
  name: string;
  teamColor: string | null;
}

interface UserRanked extends Ranked {
  status: RowStatus;
  realPosition: number | null;
  realPoints: number | null;
  diffPct: number | null; // Abweichung von den echten Punkten in Prozent
}

interface CompareRow {
  position: number;
  real: Ranked | null;
  user: UserRanked | null;
}

export const STATUS_LABEL: Record<RowStatus, string> = {
  hit: 'Treffer',
  position: 'Platz richtig',
  points: 'Punkte im Fenster',
  none: '',
};

@Component({
  selector: 'app-season-comparison',
  imports: [RouterLink],
  templateUrl: './season-comparison.html',
  styleUrl: './season-comparison.scss',
})
export class SeasonComparison {
  /** Gruppen-ID aus der Route groups/:id/season */
  readonly id = input.required({ transform: numberAttribute });

  private readonly groupService = inject(GroupService);
  private readonly auth = inject(AuthService);

  readonly statusLabel = STATUS_LABEL;
  readonly currentUserId = computed(() => this.auth.user()?.id ?? null);

  readonly comparison = rxResource({
    params: () => this.id(),
    stream: ({ params }) => this.groupService.getSeasonComparison(params),
  });
  readonly data = computed(() => this.comparison.value() ?? null);

  private readonly drivers = toSignal(
    this.groupService.getDrivers().pipe(map((res) => res.drivers)),
    {
      initialValue: [] as Driver[],
    },
  );
  private readonly driverByNumber = computed(
    () => new Map(this.drivers().map((d) => [String(d.number), d])),
  );

  readonly tolerance = computed(() => this.data()?.tolerance ?? 0.1);
  readonly tolerancePct = computed(() => Math.round(this.tolerance() * 100));
  readonly bonus = computed(() => this.data()?.bonus ?? 10);

  // ------------------------------------------------------------------ Spieler

  readonly users = computed(() => this.data()?.users ?? []);
  readonly selectedIndex = signal(0);
  readonly selectedUser = computed(() => this.users()[this.selectedIndex()] ?? null);

  /** Beim ersten Laden den eingeloggten User vorauswählen */
  private preselected = false;

  constructor() {
    effect(() => {
      const users = this.users();
      if (this.preselected || !users.length) return;
      const own = users.findIndex((u) => u.id === this.currentUserId());
      this.selectedIndex.set(own >= 0 ? own : 0);
      this.preselected = true;
    });
  }

  step(direction: 1 | -1) {
    const count = this.users().length;
    if (!count) return;
    this.selectedIndex.update((i) => (i + direction + count) % count);
    this.focusDriver.set(null);
  }

  select(index: number) {
    this.selectedIndex.set(index);
    this.focusDriver.set(null);
  }

  // ------------------------------------------------------------------ Tabellen

  /** Echte WM als Rangliste */
  readonly realRanking = computed(() => this.rank(this.data()?.real ?? {}, this.allDrivers()));

  private readonly realIndex = computed(
    () => new Map(this.realRanking().map((r) => [r.driver, r])),
  );

  /** Alle Fahrer, die irgendwo vorkommen – damit beide Tabellen gleich lang sind */
  private readonly allDrivers = computed(() => {
    const keys = new Set(Object.keys(this.data()?.real ?? {}));
    debugger;
    for (const u of this.users()) Object.keys(u.standings).forEach((k) => keys.add(k));
    return [...keys];
  });

  /** Tabelle des ausgewählten Users, inklusive Bewertung jeder Zeile */
  readonly userRanking = computed<UserRanked[]>(() => {
    const user = this.selectedUser();
    if (!user) return [];
    const tolerance = this.tolerance();

    return this.rank(user.standings, this.allDrivers()).map((row) => {
      const real = this.realIndex().get(row.driver) ?? null;
      const realPoints = real?.points ?? null;
      const samePosition = real?.position === row.position;
      const inWindow =
        realPoints !== null &&
        realPoints > 0 &&
        Math.abs(row.points - realPoints) <= tolerance * realPoints;

      const status: RowStatus =
        samePosition && inWindow ? 'hit' : samePosition ? 'position' : inWindow ? 'points' : 'none';

      return {
        ...row,
        status,
        realPosition: real?.position ?? null,
        realPoints,
        diffPct: realPoints ? Math.round(((row.points - realPoints) / realPoints) * 100) : null,
      };
    });
  });

  /** Beide Tabellen Zeile für Zeile nebeneinander */
  readonly rows = computed<CompareRow[]>(() => {
    const real = this.realRanking();
    const user = this.userRanking();
    const length = Math.max(real.length, user.length);
    return Array.from({ length }, (_, i) => ({
      position: i + 1,
      real: real[i] ?? null,
      user: user[i] ?? null,
    }));
  });

  readonly summary = computed(() => {
    const rows = this.userRanking();
    const hit = rows.filter((r) => r.status === 'hit').length;
    return {
      hit,
      position: rows.filter((r) => r.status === 'position').length,
      points: rows.filter((r) => r.status === 'points').length,
      bonus: hit * this.bonus(),
    };
  });

  // ------------------------------------------------------------------ Hervorheben

  /** Angeklickter Fahrer wird in beiden Tabellen markiert */
  readonly focusDriver = signal<string | null>(null);

  toggleFocus(driver: string) {
    this.focusDriver.update((current) => (current === driver ? null : driver));
  }

  // ------------------------------------------------------------------ Hilfen

  private rank(standings: Record<string, number>, drivers: string[]): Ranked[] {
    debugger;
    return drivers
      .map((driver) => ({ driver, points: standings[driver] ?? 0 }))
      .sort((a, b) => b.points - a.points || this.code(a.driver).localeCompare(this.code(b.driver)))
      .map((entry, index) => {
        const info = this.driverByNumber().get(entry.driver);
        return {
          ...entry,
          position: index + 1,
          code: info?.code ?? `#${entry.driver}`,
          name: info?.name ?? '',
          teamColor: info?.teamColor ?? null,
        };
      });
  }

  private code(driver: string) {
    return this.driverByNumber().get(driver)?.code ?? driver;
  }

  formatDiff(pct: number | null) {
    if (pct === null) return '–';
    return `${pct > 0 ? '+' : ''}${pct} %`;
  }
}
