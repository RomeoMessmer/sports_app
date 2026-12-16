import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, input, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../services/auth-service';
import { ErrorService } from '../../services/error-service';

@Component({
  selector: 'app-register',
  imports: [RouterLink, ReactiveFormsModule],
  templateUrl: './register.html',
  styleUrl: './register.scss',
})
export class Register {
  /** Seite, auf der es nach der Registrierung weitergeht, z. B. ein Einladungslink */
  readonly returnUrl = input<string>();
  form = new FormGroup({
    username: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(3)],
    }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    password: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(8)],
    }),
    inviteCode: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
  });
  private auth = inject(AuthService);
  private errors = inject(ErrorService);
  private router = inject(Router);
  loading = signal(false);

  onSubmit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading.set(true);

    this.auth.register(this.form.getRawValue()).subscribe({
      next: () => this.router.navigateByUrl(this.returnUrl() ?? '/'),
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errors.show(this.messageFor(err), 'Registrierung fehlgeschlagen');
      },
    });
  }

  private messageFor(err: HttpErrorResponse): string {
    if (err.status === 0) return 'Der Server ist nicht erreichbar. Prüfe deine Verbindung.';
    return (
      err.error?.message ??
      'Ein unerwarteter Fehler ist aufgetreten. Bitte versuche es später erneut.'
    );
  }
}
