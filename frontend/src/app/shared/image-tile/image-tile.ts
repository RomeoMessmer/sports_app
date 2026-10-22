// image-tile.component.ts
import { Component, ElementRef, input, viewChild } from '@angular/core';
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
  video = input<string>(); // optional, z. B. 'videos/pitstop.mp4'

  private videoEl = viewChild<ElementRef<HTMLVideoElement>>('vid');

  play() {
    this.videoEl()
      ?.nativeElement.play()
      .catch(() => {});
  }

  pause() {
    const v = this.videoEl()?.nativeElement;
    if (v) {
      v.pause();
      v.currentTime = 0;
    }
  }
}
