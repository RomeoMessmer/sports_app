import { Component, effect, inject, input, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { GroupInfo, GroupService } from '../../services/group-service';
import { RequestGroup } from '../../widgets/request-group/request-group';

@Component({
  selector: 'app-groups',
  imports: [RequestGroup],
  templateUrl: './join-group.html',
  styleUrl: './join-group.scss',
})
export class JoinGroup {
  /** Nur beim Einladungslink /groups/:id/join gesetzt */
  readonly id = input<string>();

  private data = inject(GroupService);
  private router = inject(Router);
  groups = toSignal(this.data.getAllGroups());
  readonly selected = signal<GroupInfo | null>(null);
  readonly notFound = signal(false);

  constructor() {
    effect(() => {
      const groups = this.groups();
      const id = this.id();
      if (groups && id) this.openInvite(Number(id), groups);
    });
  }

  private openInvite(id: number, groups: GroupInfo[]) {
    const group = groups.find((g) => g.id === id);
    if (group) {
      this.selected.set(group);
      return;
    }

    // Die Liste enthält nur fremde Gruppen: Wer schon Mitglied ist, kommt direkt zur Gruppe
    this.data.getUserGroups().subscribe((own) => {
      if (own.groups.some((g) => g.id === id)) {
        this.router.navigate(['/groups', id], { replaceUrl: true });
      } else {
        this.notFound.set(true);
      }
    });
  }
}
