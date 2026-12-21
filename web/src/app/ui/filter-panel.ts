import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { TranslocoPipe } from '@jsverse/transloco';

import { DAY_RANGES, DURATIONS, DayRange, TIMES_OF_DAY } from '../domain/filters';
import { toHhmm } from '../domain/time';
import { FiltersStore } from '../state/filters.store';
import { LanguageService } from '../state/language.service';
import { durationLabel } from './format';

const HOURS = Array.from({ length: 49 }, (_, i) => i * 30); // 00:00 … 24:00

@Component({
  selector: 'app-filter-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatButtonToggleModule, MatCheckboxModule, MatFormFieldModule, MatSelectModule, TranslocoPipe],
  templateUrl: './filter-panel.html',
  styleUrl: './filter-panel.scss',
})
export class FilterPanel {
  protected readonly store = inject(FiltersStore);
  private readonly language = inject(LanguageService);

  protected readonly filters = this.store.filters;
  protected readonly durations = DURATIONS;
  protected readonly dayRanges = DAY_RANGES;
  protected readonly timesOfDay = TIMES_OF_DAY;
  protected readonly fromOptions = HOURS.slice(0, -1);
  protected readonly toOptions = HOURS.slice(1);
  protected readonly durationText = computed(() => durationLabel(this.filters().duration, this.language.lang()));

  protected label(minutes: number): string {
    return durationLabel(minutes, this.language.lang());
  }

  protected hhmm(minutes: number): string {
    return toHhmm(minutes);
  }

  protected setDays(days: DayRange): void {
    this.store.update({ days });
  }
}
