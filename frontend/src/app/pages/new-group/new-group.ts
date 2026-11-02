import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../services/auth-service';
import { ErrorService } from '../../services/error-service';
import { GroupService } from '../../services/group-service';

@Component({
  selector: 'app-register',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './new-group.html',
  styleUrl: './new-group.scss',
})
export class NewGroup {
  form = new FormGroup({
    name: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    password: new FormControl('', { nonNullable: true }),
  });
  private groupService = inject(GroupService);
  private errors = inject(ErrorService);
  private router = inject(Router);
  loading = signal(false);

  onSubmit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    const { name, password } = this.form.getRawValue();

    this.groupService.createGroup(name, password).subscribe({
      next: (group) => this.router.navigate(['/groups/', group.id]),
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errors.show(this.messageFor(err), 'Gruppenerstellung fehlgeschlagen');
      },
    });
  }

  private messageFor(err: HttpErrorResponse): string {
    if (err.status === 401) return 'E-Mail oder Passwort ist falsch.';
    if (err.status === 0) return 'Der Server ist nicht erreichbar. Prüfe deine Verbindung.';
    return 'Ein unerwarteter Fehler ist aufgetreten. Bitte versuche es später erneut.';
  }
}
