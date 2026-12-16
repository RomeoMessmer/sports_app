import { Component, computed, DestroyRef, ElementRef, inject, input, signal } from '@angular/core';

export interface LineSeries {
  id: number;
  name: string;
  color: string | null; // null = nur grau im Hintergrund, ohne Beschriftung
  values: number[]; // ein Wert pro Rennen
}

export interface LineChartPoint {
  short: string; // Achse, z. B. "R5"
  name: string; // Tooltip
}

const HEIGHT = 320;
const MARGIN = { top: 16, right: 16, bottom: 28, left: 48 };
const LABEL_WIDTH = 120; // Platz für Namen am Linienende
const LABEL_GAP = 18; // Mindestabstand zwischen zwei Namen

/** Runde Achsenwerte (1, 2, 5, 10, 20, …), die min und max einschließen */
export function niceTicks(min: number, max: number, count = 5): number[] {
  const raw = Math.max(max - min, 1) / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = Math.max(
    1,
    [1, 2, 5, 10].map((f) => f * power).find((s) => s >= raw)!,
  );
  const first = Math.floor(min / step);
  const last = Math.max(Math.ceil(max / step), first + 1);
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step);
}

/** Liniendiagramm mit gemeinsamem Startpunkt 0, Fadenkreuz und Tastaturbedienung */
@Component({
  selector: 'app-line-chart',
  templateUrl: './line-chart.html',
  styleUrl: './line-chart.scss',
})
export class LineChart {
  readonly points = input.required<LineChartPoint[]>();
  readonly series = input.required<LineSeries[]>();
  readonly label = input.required<string>();

  readonly height = HEIGHT;
  readonly margin = MARGIN;
  readonly width = signal(0);

  /** Index des Rennens unter dem Zeiger */
  readonly active = signal<number | null>(null);

  constructor() {
    const host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    const observer = new ResizeObserver(([entry]) => this.width.set(entry.contentRect.width));
    observer.observe(host);
    inject(DestroyRef).onDestroy(() => observer.disconnect());
  }

  /** Rechter Rand der Zeichenfläche */
  readonly right = computed(
    () => this.width() - MARGIN.right - (this.endLabels().length ? LABEL_WIDTH : 0),
  );

  readonly ticks = computed(() => {
    const values = this.series().flatMap((s) => s.values);
    return niceTicks(Math.min(0, ...values), Math.max(0, ...values));
  });

  /** position 0 = Saisonstart, 1 = nach dem ersten Rennen */
  x(position: number) {
    const span = this.right() - MARGIN.left;
    return MARGIN.left + (span * position) / Math.max(this.points().length, 1);
  }

  y(value: number) {
    const ticks = this.ticks();
    const [min, max] = [ticks[0], ticks[ticks.length - 1]];
    return MARGIN.top + ((max - value) / (max - min)) * (HEIGHT - MARGIN.top - MARGIN.bottom);
  }

  readonly colored = computed(() => this.series().filter((s) => s.color));

  readonly lines = computed(() =>
    // graue Linien zuerst, damit sie hinten liegen
    [...this.series()]
      .sort((a, b) => Number(!!a.color) - Number(!!b.color))
      .map((s) => ({
        ...s,
        path: [0, ...s.values].map((v, i) => `${i ? 'L' : 'M'}${this.x(i)} ${this.y(v)}`).join(''),
      })),
  );

  readonly xTicks = computed(() => {
    const fitting = Math.max(1, Math.floor((this.right() - MARGIN.left) / 44));
    const step = Math.ceil(this.points().length / fitting);
    const last = this.points().length - 1; // der letzte Punkt ist immer beschriftet
    return this.points()
      .map((p, i) => ({ label: p.short, x: this.x(i + 1), index: i }))
      .filter((t) => (last - t.index) % step === 0);
  });

  /** Namen am Linienende, aber nur wenn sie sich nicht überdecken. Sonst reicht die Legende. */
  readonly endLabels = computed(() => {
    if (this.width() < 560 || !this.points().length) return [];
    const labels = this.colored()
      .map((s) => ({ name: s.name, value: s.values.at(-1) ?? 0, y: this.y(s.values.at(-1) ?? 0) }))
      .sort((a, b) => a.y - b.y);
    return labels.every((l, i) => !i || l.y - labels[i - 1].y >= LABEL_GAP) ? labels : [];
  });

  readonly tooltip = computed(() => {
    const index = this.active();
    if (index === null || index >= this.points().length) return null;
    const x = this.x(index + 1);
    return {
      x,
      flip: x > this.width() / 2,
      title: `${this.points()[index].short} · ${this.points()[index].name}`,
      rows: this.colored()
        .map((s) => ({
          name: s.name,
          color: s.color!,
          value: s.values[index],
          y: this.y(s.values[index]),
        }))
        .sort((a, b) => b.value - a.value),
    };
  });

  onMove(event: PointerEvent) {
    const left = (event.currentTarget as Element).getBoundingClientRect().left;
    const step = this.x(1) - this.x(0);
    const index = Math.round((event.clientX - left - MARGIN.left) / step) - 1;
    this.setActive(index);
  }

  onKey(event: KeyboardEvent) {
    const last = this.points().length - 1;
    const current = this.active() ?? last;
    const next = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: last }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    this.setActive(next);
  }

  setActive(index: number) {
    const last = this.points().length - 1;
    this.active.set(last < 0 ? null : Math.min(last, Math.max(0, index)));
  }
}
