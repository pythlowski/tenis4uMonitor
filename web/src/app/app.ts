import { ChangeDetectionStrategy, Component, computed, effect, inject } from '@angular/core';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslocoPipe } from '@jsverse/transloco';

import { serializeUrl } from './domain/url-state';
import { AvailabilityStore } from './state/availability.store';
import { FiltersStore } from './state/filters.store';
import { LanguageService } from './state/language.service';
import { AppHeader } from './ui/app-header';
import { DayList } from './ui/day-list';
import { FacilityStatusList } from './ui/facility-status';
import { FilterPanel } from './ui/filter-panel';
import { durationLabel } from './ui/format';

@Component({
  selector: 'app-root',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [AppHeader, DayList, FacilityStatusList, FilterPanel, MatProgressBarModule, TranslocoPipe],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  protected readonly availability = inject(AvailabilityStore);
  private readonly filters = inject(FiltersStore).filters;
  private readonly language = inject(LanguageService);

  protected readonly durationText = computed(() => durationLabel(this.filters().duration, this.language.lang()));

  constructor() {
    // Settings live in the URL (FR-07): replace, don't push, so "back" leaves the page.
    effect(() => {
      const lang = this.language.explicit() ? this.language.lang() : null;
      const query = serializeUrl({ filters: this.filters(), lang }, location.search);
      if (query !== location.search) {
        history.replaceState(history.state, '', `${location.pathname}${query}${location.hash}`);
      }
    });
  }
}
