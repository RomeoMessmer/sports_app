import { Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { rxResource } from '@angular/core/rxjs-interop';
import {
  AdminService,
  JudgedPerformer,
  JudgmentUpdate,
  RaceJudgments,
  Verdict,
} from '../../services/admin-service';
import { ErrorService } from '../../services/error-service';

type VerdictField = 'bold' | 'overperformer' | 'underperformer';

const EMPTY: JudgmentUpdate = { dotd: null, bold: {}, overperformer: {}, underperformer: {} };

function toDraft(race: RaceJudgments | undefined): JudgmentUpdate {
  if (!race) return EMPTY;
  const byDriver = (list: JudgedPerformer[]) =>
    Object.fromEntries(list.map((p) => [p.driver, p.verdict]));
  return {
    dotd: race.dotd,
    bold: Object.fromEntries(
      race.guesses.filter((g) => g.boldPrediction).map((g) => [g.id, g.verdict]),
    ),
    overperformer: byDriver(race.overperformers),
    underperformer: byDriver(race.underperformers),
  };
}

@Component({
  selector: 'app-admin',
  imports: [NgTemplateOutlet],
  templateUrl: './admin.html',
  styleUrl: './admin.scss',
})
export class Admin {
  private readonly adminService = inject(AdminService);
  private readonly errors = inject(ErrorService);

  readonly racesResource = rxResource({ stream: () => this.adminService.getRaces() });
  readonly races = computed(() =>
    this.racesResource.hasValue() ? this.racesResource.value() : [],
  );

  /** null = noch nichts ausgewählt → das neueste Rennen anzeigen */
  private readonly selectedId = signal<number | null>(null);
  readonly raceId = computed(() => this.selectedId() ?? this.races()[0]?.id);

  readonly raceResource = rxResource({
    params: () => this.raceId(),
    stream: ({ params }) => this.adminService.getRace(params),
  });
  readonly race = computed(() =>
    this.raceResource.hasValue() ? this.raceResource.value() : undefined,
  );

  /** Bearbeiteter Stand, wird bei neuen Serverdaten zurückgesetzt */
  private readonly saved = computed(() => toDraft(this.race()));
  readonly draft = linkedSignal(() => this.saved());
  readonly dirty = computed(() => JSON.stringify(this.draft()) !== JSON.stringify(this.saved()));
  readonly saving = signal(false);

  readonly boldGuesses = computed(() => this.race()?.guesses.filter((g) => g.boldPrediction) ?? []);
  readonly dotdGuesses = computed(() => this.race()?.guesses.filter((g) => g.dotd) ?? []);

  readonly performerGroups = computed(() => {
    const race = this.race();
    if (!race) return [];
    return [
      {
        field: 'overperformer' as const,
        title: 'Overperformer',
        points: 7,
        items: race.overperformers,
      },
      {
        field: 'underperformer' as const,
        title: 'Underperformer',
        points: 6,
        items: race.underperformers,
      },
    ].filter((group) => group.items.length);
  });

  selectRace(event: Event) {
    this.selectedId.set(Number((event.target as HTMLSelectElement).value));
  }

  selectDotd(event: Event) {
    const dotd = (event.target as HTMLSelectElement).value || null;
    this.draft.update((draft) => ({ ...draft, dotd }));
  }

  /** Nochmal auf dieselbe Bewertung klicken setzt sie wieder auf offen. */
  judge(field: VerdictField, key: string | number, value: boolean) {
    this.draft.update((draft) => {
      const verdict: Verdict = draft[field][key] === value ? null : value;
      return { ...draft, [field]: { ...draft[field], [key]: verdict } };
    });
  }

  discard() {
    this.draft.set(this.saved());
  }

  save() {
    const race = this.race();
    if (!race || this.saving()) return;
    this.saving.set(true);
    this.adminService.saveJudgments(race.id, this.draft()).subscribe({
      next: (updated) => {
        this.saving.set(false);
        this.raceResource.set(updated);
        this.racesResource.reload(); // Anzahl offener Bewertungen
      },
      error: (err: HttpErrorResponse) => {
        this.saving.set(false);
        this.errors.show(err.error?.message ?? 'Die Bewertungen konnten nicht gespeichert werden.');
      },
    });
  }
}
