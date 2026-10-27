import { Component, inject } from '@angular/core';
import { GroupService } from '../../services/group-service';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-groups',
  imports: [RouterLink],
  templateUrl: './groups.html',
  styleUrl: './groups.scss',
})
export class Groups {
  private data = inject(GroupService);
  groups = toSignal(this.data.getUserGroups());
}
