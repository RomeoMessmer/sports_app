import { Component, inject, signal } from '@angular/core';
import { GroupInfo, GroupService } from '../../services/group-service';
import { toSignal } from '@angular/core/rxjs-interop';
import { RequestGroup } from '../../widgets/request-group/request-group';

@Component({
  selector: 'app-groups',
  imports: [RequestGroup],
  templateUrl: './join-group.html',
  styleUrl: './join-group.scss',
})
export class JoinGroup {
  private data = inject(GroupService);
  groups = toSignal(this.data.getAllGroups());
  readonly selected = signal<GroupInfo | null>(null);
}
