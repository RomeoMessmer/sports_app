import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NextRace } from '../../shared/next-race/next-race';
import { DataService } from '../../services/data-service';
import { ImageTile } from '../../shared/image-tile/image-tile';

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [NextRace, ImageTile],
  templateUrl: './home.html',
  styleUrl: './home.scss',
})
export class HomeComponent {
  private data = inject(DataService);
  home = toSignal(this.data.getHome());
}
