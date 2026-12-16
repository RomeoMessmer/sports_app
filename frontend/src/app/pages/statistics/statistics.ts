import {
  Component,
  computed,
  inject,
  input,
  linkedSignal,
  numberAttribute,
  signal,
} from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../services/auth-service';
import {
  GroupService,
  GroupStatistics,
  MemberStatistics,
  Stretch,
} from '../../services/group-service';
import { LineChart, LineSeries } from '../../shared/line-chart/line-chart';

/** Feste Reihenfolge, auf Unterscheidbarkeit bei Farbfehlsichtigkeit geprüft – nicht umsortieren */
const COLORS = [
  '#257de0',
  '#f47230',
  '#00b894',
  '#f2a600',
  '#ee7fac',
  '#008a17',
  '#6a4ce2',
  '#ec4647',
];

const CATEGORY_GROUPS: { title: string; hint?: string; items: [key: string, label: string][] }[] = [
  {
    title: 'Top 10',
    hint: 'Anzahl der richtigen Fahrer. Jedes Rennen zählt nur in der besten Stufe.',
    items: [
      ['top10_exact', 'Top 10 exakt'],
      ['top10_all', '10 von 10, falsche Reihenfolge'],
      ['top10_8', '8–9 von 10'],
      ['top10_6', '6–7 von 10'],
    ],
  },
  {
    title: 'Sieger und Podium',
    items: [
      ['winner', 'Sieger'],
      ['podium_exact', 'Podium exakt'],
      ['podium_any', 'Podium, falsche Reihenfolge'],
    ],
  },
  {
    title: 'Extras',
    items: [
      ['pole', 'Pole Position'],
      ['fastest_lap', 'Schnellste Runde'],
      ['pit_strategy', 'Boxenstrategie'],
      ['dotd', 'Driver of the Day'],
      ['bold_prediction', 'Bold Prediction'],
    ],
  },
  {
    title: 'Sprint',
    items: [
      ['sprint_pole', 'Sprint-Pole'],
      ['sprint_chips', 'Punkte-Chips'],
      ['sprint_overperformer', 'Overperformer'],
      ['sprint_underperformer', 'Underperformer'],
    ],
  },
];

/** Untere Stufen: Ein höherer Anteil ist hier nicht besser, deshalb nie hervorheben */
const LOWER_TIERS = new Set(['top10_all', 'top10_8', 'top10_6', 'podium_any']);

interface Member extends MemberStatistics {
  total: number;
  rank: number;
  average: number;
  cumulative: number[];
  color: string | null;
}

@Component({
  selector: 'app-statistics',
  imports: [LineChart, RouterLink],
  templateUrl: './statistics.html',
  styleUrl: './statistics.scss',
})
export class Statistics {
  /** Gruppen-ID aus der Route groups/:id/statistics */
  readonly id = input.required({ transform: numberAttribute });
  /** Ausgewählte Saison aus der URL (?season=2026) */
  readonly season = input<string>();

  private readonly groupService = inject(GroupService);
  private readonly router = inject(Router);
  readonly currentUserId = computed(() => this.auth.user()?.id ?? null);
  private readonly auth = inject(AuthService);

  readonly resource = rxResource({
    params: () => ({ id: this.id(), season: this.season() }),
    stream: ({ params }) => this.groupService.getStatistics(params.id, params.season),
  });
  /** Beim Saisonwechsel bleibt die alte Anzeige stehen, bis die neue geladen ist */
  readonly data = linkedSignal<GroupStatistics | null, GroupStatistics | null>({
    source: () => (this.resource.hasValue() ? this.resource.value() : null),
    computation: (loaded, previous) => loaded ?? previous?.value ?? null,
  });

  selectSeason(event: Event) {
    const season = (event.target as HTMLSelectElement).value;
    this.router.navigate([], { queryParams: { season }, replaceUrl: true });
  }

  /** null = Gruppenstatistik, sonst User-ID */
  readonly selectedId = signal<number | null>(null);
  readonly selected = computed(
    () => this.members().find((m) => m.id === this.selectedId()) ?? null,
  );

  /** Sortiert nach Punkten. Die Farbe hängt am Spieler, nicht am Platz. */
  readonly members = computed<Member[]>(() => {
    const members = (this.data()?.members ?? []).map((m) => {
      let sum = 0;
      const cumulative = m.points.map((p) => (sum += p));
      const average = m.guessed ? sum / m.guessed : 0; // ohne Bonus
      if (m.championshipBonus !== null) cumulative.push((sum += m.championshipBonus));
      return { ...m, cumulative, total: sum, average };
    });
    const ranked = [...members].sort((a, b) => b.total - a.total);

    // Bei großen Gruppen sind nur die besten acht farbig, der Rest ist grau
    const colored = ranked
      .slice(0, COLORS.length)
      .map((m) => m.id)
      .sort((a, b) => a - b);

    return ranked.map((m) => ({
      ...m,
      rank: 1 + ranked.filter((other) => other.total > m.total).length,
      color: COLORS[colored.indexOf(m.id)] ?? null,
    }));
  });

  // ------------------------------------------------------------------ Verlauf

  readonly mode = signal<'points' | 'gap'>('points');

  /** Nach dem letzten Rennen gibt es Bonuspunkte aus dem WM-Vergleich */
  readonly hasBonus = computed(() => this.members().some((m) => m.championshipBonus !== null));

  readonly chartPoints = computed(() => {
    const races = (this.data()?.races ?? []).map((r) => ({ short: `R${r.round}`, name: r.name }));
    return this.hasBonus() ? [...races, { short: 'WM', name: 'Bonus WM-Vergleich' }] : races;
  });

  readonly series = computed<LineSeries[]>(() => {
    const members = this.members();
    const best = this.chartPoints().map((_, i) => Math.max(...members.map((m) => m.cumulative[i])));
    return members.map((m) => ({
      id: m.id,
      name: m.username,
      color: m.color,
      values: this.mode() === 'points' ? m.cumulative : m.cumulative.map((v, i) => v - best[i]),
    }));
  });

  readonly leaderName = computed(
    () => this.members().find((m) => m.id === this.data()?.lead?.longestLeader)?.username ?? '',
  );

  // ------------------------------------------------------------------ Trefferquoten

  /** Nur Kategorien, in denen schon etwas entschieden wurde */
  readonly categoryGroups = computed(() =>
    CATEGORY_GROUPS.map((group) => ({
      ...group,
      items: group.items
        .map(([key, label]) => ({ key, label }))
        .filter(({ key }) => this.members().some((m) => m.categories[key])),
    })).filter((group) => group.items.length),
  );

  percent(member: Member, key: string): number | null {
    const category = member.categories[key];
    return category ? Math.round((category.hits / category.total) * 100) : null;
  }

  /** Beste Quote in der Gruppe – nur hervorheben, wenn es einen Unterschied gibt */
  isBest(member: Member, key: string): boolean {
    if (LOWER_TIERS.has(key)) return false;
    const rate = (m: Member) => {
      const category = m.categories[key];
      return category ? category.hits / category.total : 0;
    };
    const rates = this.members().map(rate);
    const best = Math.max(...rates);
    return rate(member) === best && rates.some((r) => r < best);
  }

  formatAverage(value: number): string {
    return value.toFixed(1).replace('.', ',');
  }

  raceLabel(stretch: Stretch): string {
    const races = this.data()!.races;
    const [from, to] = [races[stretch.from], races[stretch.to]];
    return stretch.from === stretch.to ? from.name : `R${from.round}–R${to.round}`;
  }
}
