import { Component } from '@angular/core';

export interface ScoringRule {
  points: number;
  title: string;
  description: string;
}

export interface RuleGroup {
  name: string;
  intro: string;
  /** true = only the highest matching rule in this group counts */
  exclusive: boolean;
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
        'Predict the ten drivers who finish the race in the points. Only your best result in this group is scored.',
      exclusive: true,
      rules: [
        {
          points: 1000,
          title: 'Perfect Top 10',
          description:
            'All ten drivers correct, each one in exactly the right position. The jackpot.',
        },
        {
          points: 100,
          title: 'Top 10 complete',
          description: 'All ten drivers correct, but not all of them in the right position.',
        },
        {
          points: 8,
          title: '8 of 10 drivers',
          description:
            'At least eight of your ten drivers finish in the Top 10. Positions do not matter.',
        },
        {
          points: 6,
          title: '6 of 10 drivers',
          description:
            'At least six of your ten drivers finish in the Top 10. Positions do not matter.',
        },
      ],
    },
    {
      name: 'Podium',
      intro:
        'Your first three picks are your podium. Only the better of the two podium rules is scored.',
      exclusive: true,
      rules: [
        {
          points: 18,
          title: 'Podium in order',
          description: 'P1, P2 and P3 all correct and in exactly that order.',
        },
        {
          points: 15,
          title: 'Podium, any order',
          description: 'The right three drivers are on the podium, but in a different order.',
        },
      ],
    },
    {
      name: 'Race winner',
      intro: 'Scored on top of the Top 10 and Podium points.',
      exclusive: false,
      rules: [
        {
          points: 25,
          title: 'Winner correct',
          description: 'Your P1 pick wins the race.',
        },
      ],
    },
    {
      name: 'Extras',
      intro: 'Each extra is scored on its own, independent of everything else.',
      exclusive: false,
      rules: [
        {
          points: 12,
          title: 'Polesitter',
          description: 'You picked the driver who starts from pole position.',
        },
        {
          points: 10,
          title: 'Fastest lap',
          description: 'You picked the driver who sets the fastest lap of the race.',
        },
        {
          points: 4,
          title: 'Bold prediction (Qualifying)',
          description: 'Your bold prediction for qualifying comes true.',
        },
        {
          points: 2,
          title: 'Pit strategy',
          description:
            'You picked a tyre strategy (sequence of compounds) that a driver actually used in the race.',
        },
        {
          points: 1,
          title: 'Driver of the Day',
          description: 'You picked the fans’ Driver of the Day.',
        },
      ],
    },
  ];

  readonly example: ExampleLine[] = [
    { label: '8 of 10 drivers in the Top 10', points: 8, hit: true },
    { label: 'Podium, any order', points: 15, hit: true },
    { label: 'Winner correct', points: 25, hit: true },
    { label: 'Polesitter correct', points: 12, hit: true },
    { label: 'Fastest lap wrong', points: 0, hit: false },
  ];

  get exampleTotal(): number {
    return this.example.reduce((sum, line) => sum + line.points, 0);
  }

  get maxPoints(): number {
    return this.groups.reduce((sum, group) => {
      const values = group.rules.map((r) => r.points);
      return sum + (group.exclusive ? Math.max(...values) : values.reduce((a, b) => a + b, 0));
    }, 0);
  }
}
