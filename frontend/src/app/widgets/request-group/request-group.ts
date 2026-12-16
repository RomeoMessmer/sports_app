import {
  afterNextRender,
  Component,
  ElementRef,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { GroupService } from '../../services/group-service';
import { Router } from '@angular/router';

@Component({
  selector: 'app-request-group',
  imports: [ReactiveFormsModule],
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
  readonly error = signal('');
  readonly loading = signal(false);

  private dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  constructor() {
    afterNextRender(() => this.dialog().nativeElement.showModal());
  }

  close() {
    this.dialog().nativeElement.close(); // löst das close-Event aus → onClose()
  }

  onAccept() {
    if (this.has_password() && this.password.invalid) {
      this.error.set('Bitte gib das Gruppenpasswort ein.');
      return;
    }

    this.loading.set(true);
    this.error.set('');
    this.groupService.joinGroup(this.group_id(), this.password.value).subscribe({
      next: () => {
        this.close();
        this.router.navigate(['/groups', this.group_id()]);
      },
      error: (err: HttpErrorResponse) => {
        // Dialog bleibt offen, damit man es direkt noch einmal versuchen kann
        this.loading.set(false);
        this.error.set(
          (err.status !== 0 && err.error?.message) ||
            'Der Beitritt hat nicht geklappt. Bitte versuche es später erneut.',
        );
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
