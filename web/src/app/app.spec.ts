import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { App } from './app';
import { provideI18n } from './i18n/transloco';
import { warsawNow } from './domain/time';
import { Availability } from './domain/view-model';

function addDays(date: string, days: number): string {
  const d = new Date(`${date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Data starting today, so nothing is hidden as "already started" except today's past slots. */
function availability(): Availability {
  const today = warsawNow().date;
  const tomorrow = addDays(today, 1);
  return {
    timezone: 'Europe/Warsaw',
    slot_minutes: 30,
    facilities: [
      {
        id: 'tenis4u:104',
        name: 'Fame Sport Club',
        booking_url: 'https://book/fame',
        fetched_at: '2026-12-04T11:55:00+01:00',
        days: [
          { date: today, courts: [] },
          {
            date: tomorrow,
            courts: [
              { name: 'Badminton 4', short: 'b4', slots: ['17:00', '17:30', '18:00'].map((start) => ({ start, since: null })) },
              { name: 'Badminton 5', short: 'b5', slots: ['17:00', '17:30'].map((start) => ({ start, since: null })) },
            ],
          },
        ],
      },
    ],
  };
}

async function render(search = '') {
  history.replaceState(null, '', `/${search}`);
  localStorage.clear();
  TestBed.configureTestingModule({
    imports: [App],
    providers: [provideHttpClient(), provideHttpClientTesting(), ...provideI18n()],
  });
  const fixture = TestBed.createComponent(App);
  fixture.detectChanges();
  TestBed.inject(HttpTestingController).expectOne('/api/v1/availability').flush(availability());
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

const text = (el: HTMLElement) => el.textContent?.replace(/\s+/g, ' ').trim() ?? '';

describe('App', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('shows start-time chips with the number of free courts', async () => {
    const fixture = await render('?lang=pl');
    const chips = Array.from<HTMLElement>(fixture.nativeElement.querySelectorAll('.chip')).map(text);
    expect(chips).toEqual(['17:00 2', '17:30']); // b4 17:00-18:30, b5 17:00-18:00
  });

  it('keeps an empty day as one line', async () => {
    const fixture = await render('?lang=pl');
    expect(text(fixture.nativeElement.querySelector('.day.empty'))).toContain('brak wolnych kortów');
  });

  it('applies the length from the URL', async () => {
    const fixture = await render('?lang=pl&duration=90');
    const chips = Array.from<HTMLElement>(fixture.nativeElement.querySelectorAll('.chip')).map(text);
    expect(chips).toEqual(['17:00']);
  });

  it('switches the language without reloading the data', async () => {
    const fixture = await render('?lang=pl');
    expect(text(fixture.nativeElement)).toContain('Jak długo gracie?');

    const en = Array.from<HTMLElement>(fixture.nativeElement.querySelectorAll('mat-button-toggle')).find(
      (toggle) => text(toggle) === 'EN',
    );
    en!.querySelector('button')!.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(text(fixture.nativeElement)).toContain('How long do you play?');
    expect(document.documentElement.lang).toBe('en');
    expect(location.search).toContain('lang=en');
    TestBed.inject(HttpTestingController).verify(); // no second request
  });
});
