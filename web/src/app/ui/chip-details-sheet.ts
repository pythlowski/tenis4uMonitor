import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MAT_BOTTOM_SHEET_DATA, MatBottomSheetRef } from '@angular/material/bottom-sheet';
import { TranslocoPipe } from '@jsverse/transloco';

import { Chip } from '../domain/view-model';
import { rangeLabel } from './format';

export interface ChipDetails {
  facilityName: string;
  bookingUrl: string;
  dayLabel: string;
  chip: Chip;
}

/** UX-3: the window, the free courts and a booking button. */
@Component({
  selector: 'app-chip-details-sheet',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatButtonModule, TranslocoPipe],
  template: `
    <div class="sheet" [class]="'sheet tod-' + data.chip.timeOfDay">
      <p class="when">{{ data.dayLabel }} · {{ data.facilityName }}</p>
      <p class="range">
        <span class="badge">{{ range }}</span>
        {{ 'details.free' | transloco: { courts: shortNames } }}
      </p>
      <ul class="courts">
        @for (court of data.chip.courts; track court.short) {
          <li>{{ court.short }} – {{ court.name }}</li>
        }
      </ul>
      <div class="actions">
        <button mat-button type="button" (click)="close()">{{ 'details.close' | transloco }}</button>
        <a mat-flat-button [href]="data.bookingUrl" target="_blank" rel="noopener" (click)="close()">
          {{ 'details.book' | transloco: { facility: data.facilityName } }} ↗
        </a>
      </div>
    </div>
  `,
  styles: `
    .sheet {
      padding: 4px 4px 8px;
    }
    .when {
      margin: 0 0 8px;
      color: var(--muted);
      font-size: 0.875rem;
    }
    .range {
      margin: 0;
      font-size: 1.125rem;
    }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      margin-right: 6px;
      border-radius: 8px;
      background: var(--tod-bg);
      color: var(--tod-fg);
      font-weight: 600;
    }
    .courts {
      margin: 8px 0 12px;
      padding-left: 18px;
      color: var(--muted);
      font-size: 0.875rem;
    }
    .actions {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
    }
  `,
})
export class ChipDetailsSheet {
  protected readonly data = inject<ChipDetails>(MAT_BOTTOM_SHEET_DATA);
  private readonly ref = inject(MatBottomSheetRef);
  protected readonly range = rangeLabel(this.data.chip.start, this.data.chip.end);
  protected readonly shortNames = this.data.chip.courts.map((court) => court.short).join(', ');

  protected close(): void {
    this.ref.dismiss();
  }
}
