import { Component, inject, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { Header } from './core/header/header';
import { ErrorDialog } from './widgets/error/errorDialog';
import { ErrorService } from './services/error-service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, Header, ErrorDialog],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  errors = inject(ErrorService);
  protected readonly title = signal('frontend');
}
