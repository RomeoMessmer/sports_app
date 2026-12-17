import { Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { DataService } from '../../services/data-service';

/** Impressum. Die Angaben kommen vom Server, damit keine Adresse im Code steht */
@Component({
  selector: 'app-imprint',
  templateUrl: './imprint.html',
  styleUrl: './imprint.scss',
})
export class Imprint {
  private readonly dataService = inject(DataService);

  readonly legal = rxResource({ stream: () => this.dataService.getLegal() });
  readonly data = computed(() => (this.legal.hasValue() ? this.legal.value() : undefined));
}
