import { Component, ElementRef, input, output, viewChild, afterNextRender } from '@angular/core';

@Component({
  selector: 'app-error-dialog',
  templateUrl: './error-dialog.html',
  styleUrl: './error-dialog.scss',
})
export class ErrorDialog {
  title = input('Etwas ist schiefgelaufen');
  message = input('Ein unerwarteter Fehler ist aufgetreten. Bitte versuche es später erneut.');
  retryLabel = input<string | null>(null); // null = kein zweiter Button

  closed = output<void>();
  retry = output<void>();

  private dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  constructor() {
    afterNextRender(() => this.dialog().nativeElement.showModal());
  }

  close() {
    this.dialog().nativeElement.close(); // löst das close-Event aus → onClose()
  }

  onRetry() {
    this.retry.emit();
    this.close();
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
