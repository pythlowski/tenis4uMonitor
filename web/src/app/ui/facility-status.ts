import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslocoPipe } from '@jsverse/transloco';

import { FacilityStatus } from '../domain/view-model';
import { clockLabel } from './format';

/** Per-facility fetch time (AC-3.3) and booking link (US-4). */
@Component({
  selector: 'app-facility-status',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslocoPipe],
  template: `
    <ul class="statuses">
      @for (facility of facilities(); track facility.id) {
        <li>
          <a class="name" [href]="facility.bookingUrl" target="_blank" rel="noopener">{{ facility.name }} ↗</a>
          <span class="time">
            @if (facility.fetchedAt) {
              {{ 'status.fetchedAt' | transloco: { time: clock(facility.fetchedAt) } }}
            } @else {
              {{ 'status.noData' | transloco }}
            }
          </span>
        </li>
      }
    </ul>
  `,
  styles: `
    .statuses {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 16px;
      margin: 0;
      padding: 10px 0;
      list-style: none;
      font-size: 0.8125rem;
    }
    .name {
      color: inherit;
      font-weight: 600;
      text-decoration: none;
    }
    .name:hover {
      text-decoration: underline;
    }
    .time {
      margin-left: 6px;
      color: var(--muted);
    }
  `,
})
export class FacilityStatusList {
  readonly facilities = input.required<FacilityStatus[]>();
  protected readonly clock = clockLabel;
}
