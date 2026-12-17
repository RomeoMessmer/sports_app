import { Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { DataService } from '../../services/data-service';

/** Datenschutzerklärung. Bei neuen Daten oder Diensten hier ergänzen */
@Component({
  selector: 'app-privacy',
  templateUrl: './privacy.html',
  styleUrl: './privacy.scss',
})
export class Privacy {
  private readonly dataService = inject(DataService);

  readonly legal = rxResource({ stream: () => this.dataService.getLegal() });
  readonly data = computed(() => (this.legal.hasValue() ? this.legal.value() : undefined));
}
