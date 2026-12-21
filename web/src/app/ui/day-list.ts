import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { TranslocoPipe } from '@jsverse/transloco';

import { DayView } from '../domain/view-model';
import { LanguageService } from '../state/language.service';
import { FacilityRow } from './facility-row';
import { dayLabel } from './format';

/** One scrolling list for the whole horizon, sticky day headers, weekends set apart (UX-1, UX-5, UX-7). */
@Component({
  selector: 'app-day-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FacilityRow, TranslocoPipe],
  template: `
    <div class="days">
      @for (day of labelled(); track day.view.date) {
        <section class="day" [class.weekend]="day.view.isWeekend" [class.empty]="day.view.empty">
          <h2 class="day-header">
            <span class="day-name">{{ day.label }}</span>
            @if (day.view.isToday) {
              <span class="today">· {{ 'day.today' | transloco }}</span>
            }
            @if (day.view.empty) {
              <span class="none">{{ 'day.noCourts' | transloco }}</span>
            }
          </h2>
          @if (!day.view.empty) {
            @for (row of day.view.rows; track row.id) {
              <app-facility-row [row]="row" [dayLabel]="day.label" />
            }
          }
        </section>
      }
    </div>
  `,
  styles: `
    .days {
      display: grid;
      gap: 0;
    }
    .day {
      border-bottom: 1px solid var(--line);
      padding: 0 0 4px;
    }
    .day-header {
      position: sticky;
      top: 0;
      z-index: 2;
      display: flex;
      gap: 6px;
      align-items: baseline;
      margin: 0;
      padding: 8px 0 6px;
      background: var(--bg);
      font-size: 0.9375rem;
      font-weight: 600;
    }
    .day-name::first-letter {
      text-transform: uppercase;
    }
    .today {
      color: var(--muted);
      font-weight: 400;
    }
    .none {
      margin-left: auto;
      color: var(--muted);
      font-weight: 400;
      font-size: 0.8125rem;
    }
    .day.empty {
      padding-bottom: 0;
    }
    .weekend {
      background: var(--weekend-bg);
      margin: 0 -16px;
      padding-left: 16px;
      padding-right: 16px;
    }
    .weekend .day-header {
      background: var(--weekend-header-bg);
      margin: 0 -16px;
      padding-left: 16px;
      padding-right: 16px;
    }
    .weekend .day-name {
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.02em;
    }
    @media (min-width: 1024px) {
      .days {
        grid-template-columns: 1fr 1fr;
        column-gap: 32px;
        align-items: start;
      }
      .weekend {
        margin: 0;
        padding: 0 12px 4px;
        border-radius: 8px;
      }
      .weekend .day-header {
        margin: 0 -12px;
        padding-left: 12px;
        padding-right: 12px;
        border-radius: 8px 8px 0 0;
      }
    }
  `,
})
export class DayList {
  readonly days = input.required<DayView[]>();
  private readonly language = inject(LanguageService);

  protected readonly labelled = computed(() => {
    const lang = this.language.lang();
    return this.days().map((view) => ({ view, label: dayLabel(view.date, lang) }));
  });
}
