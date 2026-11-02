import { ComponentFixture, TestBed } from '@angular/core/testing';

import { SeasonComparison } from './season-comparison';

describe('SeasonComparison', () => {
  let component: SeasonComparison;
  let fixture: ComponentFixture<SeasonComparison>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SeasonComparison],
    }).compileComponents();

    fixture = TestBed.createComponent(SeasonComparison);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
