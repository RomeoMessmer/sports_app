import { Component, computed, inject, input, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, Observable, of } from 'rxjs';
import { Router, RouterLink } from '@angular/router';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthData, AuthService } from '../../services/auth-service';
import { DataService } from '../../services/data-service';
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

  /** undefined, bis klar ist, ob der Server eine Demo ist. Ohne Antwort normal anmelden. */
  private readonly home = toSignal(
    inject(DataService)
      .getHome()
      .pipe(catchError(() => of(null))),
  );
  readonly isDemo = computed(() => this.home()?.demo ?? false);
  readonly ready = computed(() => this.home() !== undefined);

  onSubmit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    const { email, password } = this.form.getRawValue();

    this.finish(this.auth.login(email, password));
  }

  startDemo() {
    this.loading.set(true);
    this.finish(this.auth.loginDemo());
  }

  private finish(request: Observable<AuthData>) {
    request.subscribe({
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
