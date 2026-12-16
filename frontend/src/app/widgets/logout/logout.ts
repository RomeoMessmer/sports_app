import {
  afterNextRender,
  Component,
  ElementRef,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import { ɵInternalFormsSharedModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../services/auth-service';

@Component({
  selector: 'logout-widget',
  imports: [ɵInternalFormsSharedModule],
  templateUrl: './logout.html',
  styleUrl: './logout.scss',
})
export class Logout {
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);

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
    this.auth.logout().subscribe({
      next: () => {
        this.close();
        this.router.navigate(['/']);
      },
      error: () => {
        this.retry.emit();
        this.close();
      },
    });
  }

  changePassword() {
    this.close();
    this.router.navigate(['/password']);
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
