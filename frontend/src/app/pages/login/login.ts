import { Component, inject, input, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../services/auth-service';
import { HttpErrorResponse } from '@angular/common/http';
import { ErrorService } from '../../services/error-service';

@Component({
  selector: 'app-login',
  imports: [RouterLink, ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.scss',
})
export class Login {
  /** Seite, auf der es nach dem Login weitergeht, z. B. ein Einladungslink */
  readonly returnUrl = input<string>();
  form = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    password: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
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
    const { email, password } = this.form.getRawValue();

    this.auth.login(email, password).subscribe({
      next: () => this.router.navigateByUrl(this.returnUrl() ?? '/'),
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errors.show(this.messageFor(err), 'Anmeldung fehlgeschlagen');
      },
    });
  }

  private messageFor(err: HttpErrorResponse): string {
    if (err.status === 401) return 'E-Mail oder Passwort ist falsch.';
    if (err.status === 429) return err.error?.message ?? 'Zu viele Versuche.';
    if (err.status === 0) return 'Der Server ist nicht erreichbar. Prüfe deine Verbindung.';
    return 'Ein unerwarteter Fehler ist aufgetreten. Bitte versuche es später erneut.';
  }
}
