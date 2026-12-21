import { Page, expect, test } from '@playwright/test';

const SCREENSHOTS = process.env['E2E_SCREENSHOTS'];

function warsawDate(offsetDays: number): string {
  const instant = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Warsaw' }).format(instant);
}

function slots(...starts: string[]) {
  return starts.map((start) => ({ start, since: null }));
}

/** 14 days from today: today empty, tomorrow busy, the rest with a little free time. */
function availability() {
  const days = Array.from({ length: 14 }, (_, i) => warsawDate(i));
  const fame = days.map((date, i) => ({
    date,
    courts:
      i === 0
        ? []
        : i === 1
          ? [
              { name: 'Badminton 4', short: 'b4', slots: slots('09:00', '09:30', '13:00', '13:30', '17:00', '17:30', '18:00', '18:30', '19:00', '21:00', '21:30') },
              { name: 'Badminton 5', short: 'b5', slots: slots('17:00', '17:30', '18:00', '18:30', '19:00', '19:30', '20:00', '20:30') },
            ]
          : [{ name: 'Badminton 1', short: 'b1', slots: slots('17:00', '17:30', '18:00') }],
  }));
  const blonia = days.map((date, i) => ({
    date,
    courts: i === 1 ? [{ name: 'Badminton 2', short: 'b2', slots: slots('20:00', '20:30', '21:00') }] : [],
  }));
  return {
    timezone: 'Europe/Warsaw',
    slot_minutes: 30,
    facilities: [
      { id: 'tenis4u:104', name: 'Fame Sport Club', booking_url: 'https://app.tenis4u.pl/court/104', fetched_at: new Date().toISOString(), days: fame },
      { id: 'twojtenis:x', name: 'Błonia Sport', booking_url: 'https://app.twojtenis.pl/', fetched_at: new Date().toISOString(), days: blonia },
    ],
  };
}

async function open(page: Page, query = '') {
  let requests = 0;
  await page.route('**/api/v1/availability', (route) => {
    requests++;
    return route.fulfill({ json: availability() });
  });
  await page.goto(`/${query}`);
  return () => requests;
}

test('shows free start times and reacts to filters without refetching', async ({ page }, testInfo) => {
  const requests = await open(page);

  const tomorrow = page.locator('section.day').nth(1);
  await expect(tomorrow.locator('.chip').first()).toBeVisible();
  await expect(page.locator('section.day').first()).toContainText('brak wolnych kortów');
  if (SCREENSHOTS) await page.screenshot({ path: `${SCREENSHOTS}/${testInfo.project.name}-pl.png`, fullPage: true });

  const before = await tomorrow.locator('.chip').count();
  await page.getByRole('radio', { name: '2 h', exact: true }).click();
  await expect.poll(() => tomorrow.locator('.chip').count()).toBeLessThan(before);
  await expect(page).toHaveURL(/duration=120/);

  await page.getByRole('radio', { name: 'EN', exact: true }).click();
  await expect(page.getByText('How long do you play?')).toBeVisible();
  await expect(page).toHaveURL(/lang=en/);
  expect(requests()).toBe(1);
  if (SCREENSHOTS) await page.screenshot({ path: `${SCREENSHOTS}/${testInfo.project.name}-en.png`, fullPage: true });
});

test('tapping a chip shows the courts and a booking link', async ({ page }, testInfo) => {
  await open(page, '?lang=pl');
  await page.locator('section.day').nth(1).locator('.chip', { hasText: '17:00' }).first().click();
  const sheet = page.locator('app-chip-details-sheet');
  await expect(sheet).toContainText('17:00–18:00');
  await expect(sheet).toContainText('wolne: b4, b5');
  await expect(sheet.getByRole('link', { name: /Rezerwuj w Fame Sport Club/ })).toHaveAttribute('href', 'https://app.tenis4u.pl/court/104');
  if (SCREENSHOTS) await page.screenshot({ path: `${SCREENSHOTS}/${testInfo.project.name}-sheet.png` });
});

test('a link with settings opens the same view', async ({ page }) => {
  await open(page, '?duration=60&tod=evening&weekend=filter&lang=en');
  await expect(page.getByRole('button', { name: 'Evening' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'Morning' })).toHaveAttribute('aria-pressed', 'false');
  await expect(page.locator('section.day').nth(1).locator('.chip')).toHaveText([/21:00/]);
});
