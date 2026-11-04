import {
  afterNextRender,
  Component,
  ElementRef,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import { FormControl, Validators, ɵInternalFormsSharedModule } from '@angular/forms';
import { GroupService } from '../../services/group-service';
import { Router, RouterLink } from '@angular/router';

@Component({
  selector: 'app-request-group',
  imports: [ɵInternalFormsSharedModule],
  templateUrl: './request-group.html',
  styleUrl: './request-group.scss',
})
export class RequestGroup {
  private readonly router = inject(Router);
  groupService = inject(GroupService);
  password = new FormControl('', { nonNullable: true, validators: [Validators.required] });
  group_id = input(0);
  group_name = input('');
  has_password = input(false);

  closed = output<void>();
  retry = output<void>();

  private dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  constructor() {
    afterNextRender(() => this.dialog().nativeElement.showModal());
  }

  close() {
    this.dialog().nativeElement.close(); // löst das close-Event aus → onClose()
  }

  onAccept() {
    this.groupService.joinGroup(this.group_id(), this.password.value).subscribe({
      next: () => {
        this.close();
        this.router.navigate(['/groups', this.group_id()]);
      },
      error: () => {
        this.retry.emit();
        this.close();
      },
    });
  }

  onClose() {
    this.closed.emit();
  }

  onBackdropClick(event: MouseEvent) {
    if (event.target === this.dialog().nativeElement) {
      this.close();
    }
  }
}
