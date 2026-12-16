// image-tile.component.ts
import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-image-tile',
  standalone: true,
  imports: [RouterLink],
  templateUrl: './image-tile.html',
  styleUrl: './image-tile.scss',
})
export class ImageTile {
  image = input.required<string>();
  title = input.required<string>();
  link = input.required<string>();
}
