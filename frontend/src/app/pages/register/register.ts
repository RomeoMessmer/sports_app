import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../services/auth-service';
import { ErrorService } from '../../services/error-service';

@Component({
  selector: 'app-register',
  imports: [ReactiveFormsModule],
  templateUrl: './register.html',
  styleUrl: './register.scss',
})
export class Register {
  form = new FormGroup({
    username: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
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
    const { username, email, password } = this.form.getRawValue();

    this.auth.register(username, password, email).subscribe({
      next: () => this.router.navigate(['/']),
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errors.show(this.messageFor(err), 'Anmeldung fehlgeschlagen');
      },
    });
  }

  private messageFor(err: HttpErrorResponse): string {
    if (err.status === 401) return 'E-Mail oder Passwort ist falsch.';
    if (err.status === 0) return 'Der Server ist nicht erreichbar. Prüfe deine Verbindung.';
    return 'Ein unerwarteter Fehler ist aufgetreten. Bitte versuche es später erneut.';
  }
}
