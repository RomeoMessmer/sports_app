import { ComponentFixture, TestBed } from '@angular/core/testing';

import { NextRace } from './next-race';

describe('NextRace', () => {
  let component: NextRace;
  let fixture: ComponentFixture<NextRace>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [NextRace],
    }).compileComponents();

    fixture = TestBed.createComponent(NextRace);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
