import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../services/auth-service';
import { ErrorService } from '../../services/error-service';

@Component({
  selector: 'app-change-password',
  imports: [ReactiveFormsModule],
  templateUrl: './change-password.html',
  styleUrl: '../../../styles/_form-page.scss',
})
export class ChangePassword {
  private readonly auth = inject(AuthService);
  private readonly errors = inject(ErrorService);

  readonly form = new FormGroup({
    current: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    next: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(8)],
    }),
    repeat: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
  });
  readonly loading = signal(false);
  readonly done = signal(false);

  get mismatch() {
    const { next, repeat } = this.form.getRawValue();
    return next !== repeat;
  }

  onSubmit() {
    if (this.form.invalid || this.mismatch) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    this.done.set(false);
    const { current, next } = this.form.getRawValue();
    this.auth.changePassword(current, next).subscribe({
      next: () => {
        this.loading.set(false);
        this.done.set(true);
        this.form.reset();
      },
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errors.show(err.error?.message ?? 'Das Passwort konnte nicht geändert werden.');
      },
    });
  }
}
