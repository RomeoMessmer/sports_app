import { Component, inject, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { Footer } from './core/footer/footer';
import { Header } from './core/header/header';
import { ErrorDialog } from './widgets/error/errorDialog';
import { ErrorService } from './services/error-service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, Header, Footer, ErrorDialog],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  errors = inject(ErrorService);
  protected readonly title = signal('frontend');
}
