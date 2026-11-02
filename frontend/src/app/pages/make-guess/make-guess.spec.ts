import { ComponentFixture, TestBed } from '@angular/core/testing';

import { MakeGuess } from './make-guess';

describe('MakeGuess', () => {
  let component: MakeGuess;
  let fixture: ComponentFixture<MakeGuess>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [MakeGuess],
    }).compileComponents();

    fixture = TestBed.createComponent(MakeGuess);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
