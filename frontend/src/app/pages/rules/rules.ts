import { Component } from '@angular/core';

export interface ScoringRule {
  points: number | string; // Text bei mehreren möglichen Werten
  title: string;
  description: string;
}

export interface RuleGroup {
  name: string;
  intro: string;
  /** true = nur die beste zutreffende Regel der Gruppe zählt */
  exclusive: boolean;
  /** Gehört nicht zum normalen Rennen, zählt also nicht zum perfekten Rennen */
  tag?: string;
  rules: ScoringRule[];
}

export interface ExampleLine {
  label: string;
  points: number;
  hit: boolean;
}

@Component({
  selector: 'app-rules',
  standalone: true,
  templateUrl: './rules.html',
  styleUrl: './rules.scss',
})
export class Rules {
  readonly groups: RuleGroup[] = [
    {
      name: 'Top 10',
      intro:
        'Tippe die zehn Fahrer, die in die Punkte fahren. Nur dein bestes Ergebnis in dieser Gruppe zählt.',
      exclusive: true,
      rules: [
        {
          points: 1000,
          title: 'Perfekte Top 10',
          description:
            'Alle zehn Fahrer richtig und jeder genau auf dem richtigen Platz. Der Jackpot.',
        },
        {
          points: 100,
          title: 'Top 10 komplett',
          description: 'Alle zehn Fahrer richtig, aber nicht alle auf dem richtigen Platz.',
        },
        {
          points: 8,
          title: '8 von 10 Fahrern',
          description:
            'Mindestens acht deiner zehn Fahrer kommen in die Top 10. Die Reihenfolge ist egal.',
        },
        {
          points: 6,
          title: '6 von 10 Fahrern',
          description:
            'Mindestens sechs deiner zehn Fahrer kommen in die Top 10. Die Reihenfolge ist egal.',
        },
      ],
    },
    {
      name: 'Podium',
      intro:
        'Deine ersten drei Plätze sind dein Podium. Nur die bessere der beiden Podium-Regeln zählt.',
      exclusive: true,
      rules: [
        {
          points: 18,
          title: 'Podium exakt',
          description: 'P1, P2 und P3 stimmen, und zwar genau in dieser Reihenfolge.',
        },
        {
          points: 15,
          title: 'Podium, falsche Reihenfolge',
          description:
            'Die richtigen drei Fahrer stehen auf dem Podium, aber in anderer Reihenfolge.',
        },
      ],
    },
    {
      name: 'Rennsieger',
      intro: 'Zählt zusätzlich zu den Punkten für Top 10 und Podium.',
      exclusive: false,
      rules: [
        {
          points: 25,
          title: 'Sieger richtig',
          description: 'Dein Fahrer auf P1 gewinnt das Rennen.',
        },
      ],
    },
    {
      name: 'Extras',
      intro: 'Jedes Extra zählt für sich, unabhängig von allem anderen.',
      exclusive: false,
      rules: [
        {
          points: 12,
          title: 'Pole Position',
          description:
            'Du hast den Schnellsten im Qualifying getippt. Startplatzstrafen ändern daran nichts.',
        },
        {
          points: 10,
          title: 'Schnellste Runde',
          description: 'Du hast den Fahrer mit der schnellsten Rennrunde getippt.',
        },
        {
          points: 4,
          title: 'Bold Prediction (Qualifying)',
          description: 'Deine gewagte Vorhersage fürs Qualifying trifft ein.',
        },
        {
          points: 2,
          title: 'Boxenstrategie',
          description:
            'Du hast eine Reifenstrategie (Reihenfolge der Mischungen) getippt, die ein Fahrer im Rennen wirklich gefahren ist.',
        },
        {
          points: 1,
          title: 'Driver of the Day',
          description: 'Du hast den von den Fans gewählten Driver of the Day getippt.',
        },
      ],
    },
    {
      name: 'Sprint',
      intro:
        'An Sprintwochenenden gibst du zusätzlich einen Sprint-Tipp ab. Alle Punkte daraus werden addiert.',
      exclusive: false,
      tag: 'Nur an Sprintwochenenden',
      rules: [
        {
          points: 8,
          title: 'Sprint-Pole',
          description: 'Du hast den Schnellsten im Sprint-Qualifying getippt.',
        },
        {
          points: '1–5',
          title: 'Punkte-Chips',
          description:
            'Du verteilst fünf Chips mit 5, 4, 3, 2 und 1 Punkten auf je einen Fahrer und seine Position im Ziel. Stimmt beides genau, bekommst du den Wert des Chips.',
        },
        {
          points: 7,
          title: 'Overperformer',
          description:
            'Dein Fahrer schneidet im Sprint besser ab als erwartet. Das entscheidet der Admin.',
        },
        {
          points: 6,
          title: 'Underperformer',
          description:
            'Dein Fahrer schneidet im Sprint schlechter ab als erwartet. Das entscheidet der Admin.',
        },
      ],
    },
    {
      name: 'WM-Bonus',
      intro:
        'Aus deinen Tipps entsteht über die Saison eine eigene Fahrer-WM. Nach dem letzten Rennen wird sie mit der echten verglichen. Den aktuellen Stand siehst du in deiner Gruppe unter „WM-Vergleich“.',
      exclusive: false,
      tag: 'Einmal am Saisonende',
      rules: [
        {
          points: 10,
          title: 'Pro richtigem Fahrer',
          description:
            'Der Fahrer steht in deiner WM auf demselben Platz wie in der echten, und seine Punkte weichen höchstens 10 % von den echten ab. Fahrer ohne WM-Punkte zählen nicht.',
        },
      ],
    },
  ];

  readonly example: ExampleLine[] = [
    { label: '8 von 10 Fahrern in den Top 10', points: 8, hit: true },
    { label: 'Podium, falsche Reihenfolge', points: 15, hit: true },
    { label: 'Sieger richtig', points: 25, hit: true },
    { label: 'Pole Position richtig', points: 12, hit: true },
    { label: 'Schnellste Runde falsch', points: 0, hit: false },
  ];

  get exampleTotal(): number {
    return this.example.reduce((sum, line) => sum + line.points, 0);
  }

  get maxPoints(): number {
    return this.groups.reduce((sum, group) => {
      if (group.tag) return sum;
      const values = group.rules.map((r) => Number(r.points));
      return sum + (group.exclusive ? Math.max(...values) : values.reduce((a, b) => a + b, 0));
    }, 0);
  }
}
