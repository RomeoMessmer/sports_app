import {
  Component,
  computed,
  effect,
  inject,
  input,
  numberAttribute,
  signal,
  untracked,
} from '@angular/core';
import { DatePipe } from '@angular/common';
import {
  CdkDrag,
  CdkDragDrop,
  CdkDragHandle,
  CdkDragPlaceholder,
  CdkDropList,
  moveItemInArray,
} from '@angular/cdk/drag-drop';
import { Driver, GroupService } from '../../services/group-service';
import { rxResource, toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';
import { NextRaceService } from '../../services/next-race-service';
import { AuthService } from '../../services/auth-service';
import { ErrorService } from '../../services/error-service';
import { HttpErrorResponse } from '@angular/common/http';

type Mode = 'race' | 'sprint';

export interface RacePrediction {
  raceId: number;
  groupId: number;
  sprint?: {
    pole: string; // Fahrer-Code
    overperformer: string; // Fahrer-Code
    underperformer: string; // Fahrer-Code
    picks: SprintPick[];
  };
  race?: {
    top10: string[]; // Fahrer-Codes
    pole: string; // Fahrer-Code
    fastestLap: string; // Fahrer-Code
    pitStrategy: Compound[]; // Reifen-Codes
    dod: string | null; // Driver of the Day, freiwillig
    boldPrediction: string | null; // freiwillig
  };
}

interface SprintPick {
  weight: number; // 5, 4, 3, 2, 1
  position: number | null; // getippte Position
  driver: string; // Fahrer-Code
}

type Compound = 'S' | 'M' | 'H' | 'I' | 'W';

interface Stint {
  id: number; // eindeutig, weil derselbe Reifen mehrfach vorkommen darf
  compound: Compound;
}

const MIN_STINTS = 2; // mindestens ein Stopp
const MAX_STINTS = 6;

@Component({
  selector: 'app-bet',
  imports: [CdkDropList, CdkDrag, CdkDragHandle, CdkDragPlaceholder, DatePipe],
  templateUrl: './make-guess.html',
  styleUrl: './make-guess.scss',
})
export class MakeGuess {
  readonly id = input.required({ transform: numberAttribute });

  readonly top10 = signal<string[]>([]);
  readonly pole = signal<string>('');
  readonly fastestLap = signal<string>('');
  readonly dod = signal<string>('');
  readonly boldPrediction = signal<string>('');
  /** Kurze Bestätigung auf dem Knopf */
  readonly saved = signal(false);
  private savedTimer?: ReturnType<typeof setTimeout>;
  readonly saving = signal(false);
  readonly groupService = inject(GroupService);
  private readonly nextRaceService = inject(NextRaceService);
  private readonly errors = inject(ErrorService);

  readonly race = this.nextRaceService.race;
  readonly raceName = computed(() => this.race()?.name ?? 'Lädt …');

  /** Tippschluss: Renn-Tipp bis zum Qualifying, Sprint-Tipp bis zum Sprint-Qualifying */
  readonly deadline = computed(() => {
    const race = this.race();
    const iso = this.mode() === 'sprint' ? race?.deadlineSprintQuali : race?.deadlineQuali;
    return iso ? new Date(iso) : null;
  });

  constructor() {
    this.nextRaceService.load();

    effect(() => {
      const guess = this.guess();
      if (!guess || !this.drivers()) return; // erst wenn Tipp UND Fahrer da sind

      untracked(() => {
        if (guess.race) {
          this.top10.set(guess.race.top10);
          this.pole.set(guess.race.pole);
          this.fastestLap.set(guess.race.fastestLap);
          this.dod.set(guess.race.dod ?? '');
          this.boldPrediction.set(guess.race.boldPrediction ?? '');
          this.strategy.set(
            guess.race.pitStrategy.map((compound) => ({ id: this.nextStintId++, compound })),
          );
        }
        if (guess.sprint) {
          this.sprintPole.set(guess.sprint.pole);
          this.sprintOver.set(guess.sprint.overperformer);
          this.sprintUnder.set(guess.sprint.underperformer);
          if (guess.sprint.picks?.length) this.sprintPicks.set(guess.sprint.picks);
        }
      });
    });
  }

  readonly guessResource = rxResource({
    params: () => {
      const race = this.race();
      if (!race) return undefined;
      return { raceId: race.id, groupId: this.id() };
    },
    stream: ({ params }) => this.groupService.getGuess(params.raceId, params.groupId),
  });

  readonly guess = computed(() => this.guessResource.value() ?? null);

  readonly drivers = toSignal(this.groupService.getDrivers().pipe(map((res) => res.drivers)), {
    initialValue: [] as Driver[],
  });
  private readonly byCode = computed(() => new Map(this.drivers().map((d) => [d.code, d])));

  readonly available = computed(() => {
    const picked = new Set(this.top10());
    return this.drivers().filter((d) => !picked.has(d.code));
  });

  readonly emptySlots = computed(() =>
    Array.from({ length: 10 - this.top10().length }, (_, i) => this.top10().length + i + 1),
  );

  readonly isComplete = computed(
    () => this.top10().length === 10 && !!this.pole() && !!this.fastestLap(),
  );

  driver(code: string) {
    return this.byCode().get(code)!;
  }

  add(code: string) {
    if (this.top10().length >= 10) return;
    this.top10.update((list) => [...list, code]);
  }

  remove(code: string) {
    this.top10.update((list) => list.filter((c) => c !== code));
  }

  drop(event: CdkDragDrop<string[]>) {
    const list = [...this.top10()];
    moveItemInArray(list, event.previousIndex, event.currentIndex);
    this.top10.set(list);
  }

  reset() {
    this.top10.set([]);
  }

  onSelect(field: 'pole' | 'fastestLap', event: Event) {
    this[field].set((event.target as HTMLSelectElement).value);
  }

  /** Renn-Tipp speichern */
  submit() {
    if (!this.isComplete()) return;
    this.save({
      raceId: this.race()!.id,
      groupId: this.id(),
      race: {
        top10: this.top10(),
        pole: this.pole(),
        fastestLap: this.fastestLap(),
        pitStrategy: this.strategy().map((s) => s.compound),
        dod: this.dod() || null,
        boldPrediction: this.boldPrediction().trim() || null,
      },
    });
  }

  /** Sprint-Tipp speichern – unabhängig vom Renn-Tipp, weil er früher gesperrt wird */
  submitSprint() {
    if (!this.isSprintComplete()) return;
    this.save({
      raceId: this.race()!.id,
      groupId: this.id(),
      sprint: {
        pole: this.sprintPole(),
        overperformer: this.sprintOver(),
        underperformer: this.sprintUnder(),
        picks: this.sprintPicks(),
      },
    });
  }

  private save(prediction: RacePrediction) {
    this.saving.set(true);
    this.saved.set(false);
    this.groupService.postGuess(prediction).subscribe({
      next: () => {
        this.saving.set(false);
        this.saved.set(true);
        clearTimeout(this.savedTimer);
        this.savedTimer = setTimeout(() => this.saved.set(false), 2500);
      },
      error: (err: HttpErrorResponse) => {
        this.saving.set(false);
        this.errors.show(err.error?.message ?? 'Der Tipp konnte nicht gespeichert werden.');
      },
    });
  }

  readonly compounds: { code: Compound; name: string }[] = [
    { code: 'S', name: 'Soft' },
    { code: 'M', name: 'Medium' },
    { code: 'H', name: 'Hard' },
    { code: 'I', name: 'Inter' },
    { code: 'W', name: 'Wet' },
  ];
  readonly maxStints = MAX_STINTS;

  readonly strategy = signal<Stint[]>([]);
  private nextStintId = 0;
  private lastDragEnd = 0;

  readonly strategyString = computed(() =>
    this.strategy()
      .map((s) => s.compound)
      .join('-'),
  );
  readonly strategyValid = computed(() => this.strategy().length >= MIN_STINTS);

  compoundName(code: Compound) {
    return this.compounds.find((c) => c.code === code)!.name;
  }

  addStint(compound: Compound, index = this.strategy().length) {
    if (this.strategy().length >= MAX_STINTS) return;
    const stint = { id: this.nextStintId++, compound };
    this.strategy.update((list) => [...list.slice(0, index), stint, ...list.slice(index)]);
  }

  /** Antippen in der Auswahl – aber nicht direkt nach einem Drag */
  tapCompound(compound: Compound) {
    if (Date.now() - this.lastDragEnd < 200) return;
    this.addStint(compound);
  }

  onDragEnded() {
    this.lastDragEnd = Date.now();
  }

  removeStint(id: number) {
    this.strategy.update((list) => list.filter((s) => s.id !== id));
  }

  dropStint(event: CdkDragDrop<Stint[]>) {
    if (event.previousContainer === event.container) {
      const list = [...this.strategy()];
      moveItemInArray(list, event.previousIndex, event.currentIndex);
      this.strategy.set(list);
    } else {
      // aus der Reifenauswahl hineingezogen → Kopie einfügen
      this.addStint(event.item.data as Compound, event.currentIndex);
    }
  }

  /** In die Auswahl darf nichts hineingezogen werden */
  readonly noDrop = () => false;

  readonly mode = signal<Mode>('race');

  readonly positions = Array.from({ length: 22 }, (_, i) => i + 1);

  readonly sprintPole = signal('');
  readonly sprintOver = signal('');
  readonly sprintUnder = signal('');
  readonly sprintPicks = signal<SprintPick[]>(
    [5, 4, 3, 2, 1].map((weight) => ({ weight, position: null, driver: '' })),
  );

  private readonly usedPositions = computed(
    () =>
      new Set(
        this.sprintPicks()
          .map((p) => p.position)
          .filter((p) => p !== null),
      ),
  );
  private readonly usedDrivers = computed(
    () =>
      new Set(
        this.sprintPicks()
          .map((p) => p.driver)
          .filter(Boolean),
      ),
  );

  readonly sprintPicksDone = computed(
    () => this.sprintPicks().filter((p) => p.position !== null && p.driver).length,
  );

  readonly isSprintComplete = computed(
    () =>
      this.sprintPicksDone() === 5 &&
      !!this.sprintPole() &&
      !!this.sprintOver() &&
      !!this.sprintUnder(),
  );

  positionTaken(pos: number, pick: SprintPick) {
    return pick.position !== pos && this.usedPositions().has(pos);
  }

  driverTaken(code: string, pick: SprintPick) {
    return pick.driver !== code && this.usedDrivers().has(code);
  }

  setPick(weight: number, field: 'position' | 'driver', event: Event) {
    const raw = (event.target as HTMLSelectElement).value;
    const value = field === 'position' ? (raw ? Number(raw) : null) : raw;
    this.sprintPicks.update((picks) =>
      picks.map((p) => (p.weight === weight ? { ...p, [field]: value } : p)),
    );
  }

  setValue(target: ReturnType<typeof signal<string>>, event: Event) {
    target.set((event.target as HTMLSelectElement | HTMLInputElement).value);
  }
}
