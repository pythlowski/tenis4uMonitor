import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { MatBottomSheet } from '@angular/material/bottom-sheet';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslocoPipe } from '@jsverse/transloco';

import { toHhmm } from '../domain/time';
import { Chip, FacilityRow as Row } from '../domain/view-model';
import { pluralKey } from '../i18n/transloco';
import { LanguageService } from '../state/language.service';
import { ChipDetailsSheet } from './chip-details-sheet';

const VISIBLE_ROWS = 2; // UX-4

/** One facility on one day: start-time chips, "+N" after two rows, booking link (UX-2–UX-4, UX-9). */
@Component({
  selector: 'app-facility-row',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatTooltipModule, TranslocoPipe],
  templateUrl: './facility-row.html',
  styleUrl: './facility-row.scss',
})
export class FacilityRow {
  readonly row = input.required<Row>();
  readonly dayLabel = input.required<string>();

  private readonly sheet = inject(MatBottomSheet);
  private readonly language = inject(LanguageService);
  private readonly injector = inject(Injector);
  private readonly chipBox = viewChild<ElementRef<HTMLElement>>('chips');

  protected readonly expanded = signal(false);
  /** how many chips fit in two rows; null = not measured yet (all shown) */
  private readonly limit = signal<number | null>(null);
  private lastWidth = -1;

  protected readonly visibleChips = computed(() => {
    const chips = this.row().chips;
    const limit = this.limit();
    return this.expanded() || limit === null || limit >= chips.length ? chips : chips.slice(0, limit);
  });
  protected readonly hiddenCount = computed(() => this.row().chips.length - this.visibleChips().length);

  constructor() {
    effect(() => {
      this.row();
      this.remeasure();
    });

    if (typeof ResizeObserver !== 'undefined') {
      const observer = new ResizeObserver(([entry]) => {
        const width = Math.round(entry.contentRect.width);
        if (width !== this.lastWidth) {
          this.lastWidth = width;
          this.remeasure();
        }
      });
      afterNextRender(() => {
        const box = this.chipBox()?.nativeElement;
        if (box) observer.observe(box);
      });
      inject(DestroyRef).onDestroy(() => observer.disconnect());
    }
  }

  protected time(minutes: number): string {
    return toHhmm(minutes);
  }

  protected courtsKey(chip: Chip): string {
    return pluralKey('chip.courts', chip.courts.length, this.language.lang());
  }

  protected courtNames(chip: Chip): string {
    return chip.courts.map((court) => court.name).join(', ');
  }

  /** a wider gap between chips of different times of day (UX-8) */
  protected startsGroup(index: number): boolean {
    const chips = this.visibleChips();
    return index > 0 && chips[index - 1].timeOfDay !== chips[index].timeOfDay;
  }

  protected open(chip: Chip): void {
    const row = this.row();
    this.sheet.open(ChipDetailsSheet, {
      data: { facilityName: row.name, bookingUrl: row.bookingUrl, dayLabel: this.dayLabel(), chip },
    });
  }

  protected toggle(): void {
    this.expanded.update((value) => !value);
  }

  /** Show everything, then count the chips that land beyond the second line and keep room for "+N". */
  private remeasure(): void {
    if (this.expanded()) return;
    this.limit.set(null);
    afterNextRender(
      () => {
        const box = this.chipBox()?.nativeElement;
        if (!box) return;
        const chips = Array.from(box.querySelectorAll<HTMLElement>('.chip'));
        const tops = [...new Set(chips.map((chip) => chip.offsetTop))].sort((a, b) => a - b);
        if (tops.length <= VISIBLE_ROWS) return;
        const firstHidden = chips.findIndex((chip) => chip.offsetTop >= tops[VISIBLE_ROWS]);
        this.limit.set(Math.max(1, firstHidden - 1));
      },
      { injector: this.injector },
    );
  }
}
