import en from './en.json';
import pl from './pl.json';

/** Leaf keys, except plural forms (languages have different plural categories). */
function keys(value: unknown, prefix = ''): string[] {
  if (typeof value !== 'object' || value === null) return [prefix];
  const entries = Object.entries(value as Record<string, unknown>);
  const isPlural = entries.some(([key]) => key === 'other');
  if (isPlural) return [prefix];
  return entries.flatMap(([key, child]) => keys(child, prefix ? `${prefix}.${key}` : key));
}

describe('translations', () => {
  it('English has every key Polish has, and no extra ones', () => {
    expect(keys(en).sort()).toEqual(keys(pl).sort());
  });

  it('plural entries have the "other" form in both languages', () => {
    expect(pl.chip.courts.other).toBeTruthy();
    expect(en.chip.courts.other).toBeTruthy();
  });
});
