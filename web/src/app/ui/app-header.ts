import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { TranslocoPipe } from '@jsverse/transloco';

import { LANGS, Lang } from '../domain/url-state';
import { LanguageService } from '../state/language.service';

@Component({
  selector: 'app-header',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatButtonToggleModule, TranslocoPipe],
  template: `
    <header class="header">
      <div>
        <h1>{{ 'title' | transloco }}</h1>
        <p class="tagline">{{ 'header.tagline' | transloco }}</p>
      </div>
      <mat-button-toggle-group
        class="lang"
        hideSingleSelectionIndicator
        [value]="language.lang()"
        (change)="language.set($event.value)"
        [attr.aria-label]="'header.language' | transloco"
      >
        @for (lang of langs; track lang) {
          <mat-button-toggle [value]="lang" [attr.lang]="lang">{{ lang.toUpperCase() }}</mat-button-toggle>
        }
      </mat-button-toggle-group>
    </header>
  `,
  styles: `
    .header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      padding: 16px 0 8px;
    }
    h1 {
      margin: 0;
      font-size: 1.5rem;
      line-height: 1.2;
    }
    .tagline {
      margin: 2px 0 0;
      color: var(--muted);
      font-size: 0.875rem;
    }
    .lang {
      --mat-button-toggle-height: 32px;
      flex-shrink: 0;
    }
  `,
})
export class AppHeader {
  protected readonly language = inject(LanguageService);
  protected readonly langs: readonly Lang[] = LANGS;
}
