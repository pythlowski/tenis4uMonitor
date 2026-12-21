---
status: approved
version: 1.4
date: 2026-11-30
branch: feat/web-app
links:
  tech-design: docs/tech-design.md
  adr: docs/adr/
---

# PRD: Free Court Finder (web app)

> The document is in English. The user interface is bilingual, Polish (default) and English (US-10, NFR-05); UI strings in this document are quoted in Polish, with an English gloss where helpful.

## 1. TL;DR

We want a website where anyone, without logging in, enters how long they want to play (1 h by default) and immediately sees where and when in the coming days a court is free for that long. Data is fetched live from the facilities' booking systems (tenis4u, twojtenis), just as the current monitor does. The MVP covers the two facilities monitored today. A later phase adds browser push notifications (replacing Discord) and a custom list of facilities in a shareable link.

## 2. Problem and context

Today the monitor checks the facilities every few minutes and posts a list of free windows to Discord. This has limitations:

- the window length (`duration_minutes`) and hours are hard-coded in the configuration, so everyone gets the same list, even if they want to play for 2 h rather than 1 h,
- you have to be on the Discord channel and scroll through the message history to find the current state,
- you cannot ask "what is free right now?"; you can only wait for the next message.

### Job stories

- **JS-1.** When I'm arranging a game with friends, I want to quickly check where a court is free in the coming days for as long as we want to play, so I can propose a specific slot right away.
- **JS-2.** When I see a matching slot, I want to get to the facility's booking page in one click, so nobody beats me to it.

## 3. Goals and success metrics

| Goal | Metric |
|---|---|
| Fast answer to "where can I play?" | ≤ 5 s from opening the page to seeing results (default settings, no interaction) |
| Fresh data | displayed slots are no older than 5 min; the page shows when the data was fetched |
| No barriers | 0 sign-up or login steps |
| Usefulness | share of visits that end with a click on a booking link (measured only if we add simple analytics: Could) |

## 4. Non-goals

- Booking and payment in our app: booking always happens in the facility's system.
- User accounts and login (also in post-MVP phases).
- Notifications in the MVP: they come in phase 2 (section 14). Until then the current monitor with Discord notifications keeps running unchanged, in parallel.
- Facility selection in the MVP: the MVP hard-codes two facilities (Fame Sport Club, tenis4u; Błonia Sport, twojtenis). Custom facility list: phase 2 (US-6).
- Weekday filter: all days are shown; users can see the weekend in the list themselves.

## 5. Personas

- **Casual player**: plays 1–2 times a week, usually after work, checks on their phone. Primary user.
- **Group organiser**: looks for a slot for 4 people, often longer (1.5–2 h), compares several facilities.
- **Administrator** (project owner): configures facilities and deploys the app.

## 6. User stories and acceptance criteria

### US-1. Results right on page load (Must)
As a player, I want to see free 1 h slots as soon as I open the page, so I don't have to set anything in the typical case.

- **AC-1.1** Given I open the page, When it loads, Then I see free 1 h windows for all configured facilities for the coming days, without logging in.
- **AC-1.2** Given data is being fetched, When I wait, Then I see a loading state (not a blank page).

### US-2. Choosing how long to play (Must)
As an organiser, I want to choose how long we want to play (1 h, 1.5 h, 2 h…), so I only see slots where a court is free for the whole time.

- **AC-2.1** Given I choose 1.5 h, When the results update, Then every window shown lasts 1.5 h and the same court is free for the whole time.
- **AC-2.2** The length can be chosen in 30-min steps, from 30 min to 4 h; default 1 h.
- **AC-2.3** Given a court is free 16:00–18:00 and I chose 1 h, Then I see that I can start at 16:00, 16:30 or 17:00 (windows start every 30 min, as today).
- **AC-2.4** The chosen length is in the URL (e.g. `?duration=90`), so the link can be sent to friends and opens with the same setting.

### US-3. Latest schedule (Must)
As a player, I want to see the current state, not one from an hour ago, so I don't pick slots someone has already booked.

- **AC-3.1** The schedule is fetched from the facilities' systems every 5 min, independently of page visits; the page never triggers a fetch from a facility. Given I open the page, Then I see data no more than 5 min old.
- **AC-3.2** The page shows when the data was fetched. There is no refresh button and no automatic update of an open page: to see newer data, the user reloads the page (F5).
- **AC-3.3** Each facility shows its **own** time of the last successful fetch ("dane z 18:31" – data from 18:31). Given fetching one facility failed, Then I see its last known slots with their (older) fetch time, while the other facilities show fresh data. The page shows no error details; fetch errors go only to the server logs for the administrator.
- **AC-3.4** Changing filters (length, times of day, hour range, number of days) updates the results immediately, without fetching data again.

### US-4. Going to the booking page (Must)
As a player, I want a link to the facility's booking system next to every slot, so I can book immediately.

- **AC-4.1** Every facility in the results has a link to its booking page (the same one used in today's Discord messages).

### US-8. One- or two-week overview (Must)
As a player, I want to see free slots for a whole week or two at once, so I can pick the best day without clicking through day by day.

- **AC-8.1** Given I open the page, Then I see one scrolling list with all of the next 7 days, each day with the free start times at each facility.
- **AC-8.2** Given I switch the range to 14 days, Then the list covers 14 days and the setting goes into the URL (`?days=14`).
- **AC-8.3** Days without free slots stay visible as "brak wolnych kortów" (no free courts); they do not disappear.

### US-5. Narrowing the hours (Must)
As a player who works until 17:00, I want to set the hours I'm interested in, so I don't browse slots I can't make anyway.

- **AC-5.1** By default the whole opening day of the facility is shown (no hour limit).
- **AC-5.2** Quick filter: four time-of-day toggles (Morning, Midday, After work, Evening; section 11, UX-8), all on by default; e.g. you can keep only "After work" and "Evening".
- **AC-5.2a** Option "W weekend pokazuj cały dzień" (show the whole day at weekends), on by default: the time-of-day and hour-range filters then apply only on weekdays, and on Saturday and Sunday all slots are shown.
- **AC-5.3** Optionally an exact "from–to" range; the window must fit entirely within it. Times of day and the hour range combine (a window must satisfy both).
- **AC-5.4** The selected times of day, hour range and weekend option are in the URL (as in AC-2.4).

### US-6. Custom facility list in the link (phase 2)
As a player, I want to choose the facilities that suit me (including ones beyond the current two, by their tenis4u or twojtenis ID) and send a friend a link, so that at any time they see current slots only at those facilities and only at the hours that suit us both.

- **AC-6.1** The facility list (provider + facility ID) is part of the URL together with length, hour range and number of days; whoever opens the link sees exactly that view, without logging in.
- **AC-6.2** A link opened a week later shows current slots (the filters are stored, not the results).
- **AC-6.3** I can save my facility list as a preference on this device (no account); a link with parameters takes precedence over the saved preference.
- **AC-6.4** Unknown or failing facility ID → the other facilities are displayed, with a message next to the failing one.
- **MVP requirement:** the URL format must allow for a facility list from the start, so links sent during the MVP keep working once phase 2 ships.

### US-9. Browser notifications (phase 2)
As a player, I want to get a notification on my phone or computer when a court matching my filters frees up, so I don't have to keep checking the page.

- **AC-9.1** On the page I can enable notifications for the current filters (facilities, hour range, length); the browser asks for permission.
- **AC-9.2** Notifications are sent only for **new** slots (as on Discord today: a slot appeared or grew), and clicking one opens the page with those filters.
- **AC-9.3** I can turn notifications off and change their filters from the same device, without an account.
- **AC-9.4** Once push notifications are live, the Discord channels are retired.
- **AC-9.5** At most one notification per 15 min per device; further new slots in that period are batched into the next notification ("+3 nowe terminy" – +3 new slots).

### US-7. Remembering my settings (Could)
As a regular user, I want the page to remember my last settings on this device, so I don't have to choose them every time.

- **AC-7.1** The last settings are stored in the browser (no account); a link with URL parameters takes precedence.

### US-10. Polish or English interface (Must)
As a user who doesn't speak Polish (or a Polish user sharing the link with such a friend), I want to switch the page to English, so I can understand the filters, messages and day names.

- **AC-10.1** Given it is my first visit and there is no language in the URL, When my browser's preferred language is Polish, Then the page is in Polish; for any other browser language it is in English. [ASSUMPTION] If the browser language cannot be determined, Polish is used.
- **AC-10.2** Given I am on the page, When I use the language switch "PL / EN" in the header, Then all UI text changes immediately, without reloading the data or losing my filters.
- **AC-10.3** The language is in the URL (`?lang=en`, `?lang=pl`) like the other settings, so a shared link opens in the language it was sent in; a URL parameter takes precedence over the browser language and the remembered choice.
- **AC-10.4** The chosen language is remembered on the device (no account) and used on the next visit without `lang` in the URL. This is part of the MVP even if FR-11 is not delivered.
- **AC-10.5** Everything the page generates follows the language: labels, filters, times of day (e.g. "Po pracy" / "After work"), messages and errors, day and month names, relative dates ("dziś" / "today"), the page title and the `lang` attribute of the page.
- **AC-10.6** Data coming from the facilities is **not** translated: facility names, court names and their abbreviations (BR-4) are shown as received. Times always use the 24-hour format (`17:30`) in both languages.

## 7. Functional requirements (summary, MoSCoW)

| ID | Requirement | Priority | US |
|---|---|---|---|
| FR-01 | Access without sign-up or login | Must | US-1 |
| FR-02 | Window length chosen in 30-min steps, default 60 min | Must | US-2 |
| FR-03 | Window = continuous free time on **one** court; windows start every 30 min | Must | US-2 |
| FR-04 | Data fetched from facility systems in a fixed 5-min cycle, independent of page visits; data shown is no older than 5 min | Must | US-3 |
| FR-05 | Last successful fetch time shown **per facility**, last known data on error; no error details for users (server logs only); no refresh button, no auto-update (user reloads the page) | Must | US-3 |
| FR-06 | Booking link for every facility | Must | US-4 |
| FR-07 | Settings in the URL (shareable link); format ready for a facility list | Must | US-2, US-5, US-6 |
| FR-08 | Whole day by default; time-of-day quick filter and exact hour range; "whole day at weekends" option (on by default) | Must | US-5 |
| FR-09 | Whole horizon on one page; user switches between 7 days (default) and 14 days | Must | US-8 |
| FR-10 | Custom facility list (provider + ID) in the URL and in device preferences | Phase 2 | US-6 |
| FR-11 | Settings remembered in the browser | Could | US-7 |
| FR-12 | Support for the existing providers: tenis4u and twojtenis; two hard-coded facilities in the MVP | Must | — |
| FR-13 | Web push notifications about new slots, filtered per device, no account | Phase 2 | US-9 |
| FR-14 | Interface in Polish and English: browser-language detection, "PL / EN" switch, language in the URL and remembered on the device | Must | US-10 |

## 8. Business rules

- **BR-1** Free time is handled in 30-min slots per court (the providers work on a 30-min grid); a slot counts as free only if the whole 30 min are free. A window of the chosen length is a run of consecutive free slots on **one** court; windows start every 30 min and must fit the hour range.
- **BR-2** Two different courts are never combined into one window (1 h on court 1 followed by 1 h on court 2 is not a 2 h window).
- **BR-3** Windows that have already started (start < now) are not shown.
- **BR-4** Court names are abbreviated as today ("Badminton 1" → `b1`), with the full name available e.g. on hover/tap.
- **BR-5** A slot's time of day is determined by its **start time**: Morning ("Rano") < 12:00, Midday ("Południe") 12:00–16:59, After work ("Po pracy") 17:00–20:59, Evening ("Wieczór") ≥ 21:00.
- **BR-6** Discord (until it is retired) works as today: hour range and window length come from the configuration (`begin_time`–`end_time`, `duration_minutes`), independent of the filters on the website.

## 9. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Mobile-first: the page is fully usable on a phone (width from 360 px) |
| NFR-02 | Results with default settings in ≤ 5 s (p95), including the first visit |
| NFR-03 | Protecting the facility systems: many people viewing the page at once must not multiply requests to tenis4u/twojtenis (one shared, short-lived schedule for everyone) |
| NFR-04 | A failure of one facility does not block results for the others |
| NFR-05 | User interface in Polish (default) and English; adding a further language requires only a new set of translations, no code changes. In phase 2, push notification texts use the language chosen on the subscribing device |
| NFR-06 | No personal data of users is stored |
| NFR-07 | The backend always returns complete data for all facilities (the full 14-day horizon, the whole day); all filtering (length, times of day, hours, number of days, and in phase 2 the facility list) happens in the frontend |

## 10. Edge cases and errors

- No free windows for the settings → message "Brak wolnych kortów na 2 h w wybranych godzinach" (no free courts for 2 h in the selected hours) + a hint (e.g. "Spróbuj 1,5 h" – try 1.5 h, or a wider hour range).
- A facility does not respond but we have its earlier data → we show it with its (older) fetch time, without an error message (AC-3.3).
- A facility has never been fetched successfully (no data at all) → results for the other facilities; that facility shows "brak danych" (no data) instead of slots.
- The page cannot load data from our server at all → message "Nie udało się załadować danych, odśwież stronę za chwilę" (could not load data, reload the page in a moment).
- Invalid URL parameters (e.g. `duration=17`) → default values, no error.
- Unsupported language in the URL (e.g. `lang=de`) → treated as missing: remembered choice, otherwise browser language (AC-10.1).
- A UI text missing in one language → the Polish text is shown instead of an empty label.
- Hour range shorter than the length → form validation.
- Window crossing midnight → [ASSUMPTION] not supported (facilities are closed then anyway).

## 11. Presenting results (UX)

A single court free e.g. 16:00–19:00 yields several overlapping windows for a 1 h game (starting 16:00, 16:30, 17:00, 17:30, 18:00). So instead of a list of windows we show **the times you can start at** (chips), grouped by facility.

### Decision: one scrolling list for the whole horizon (one week / two weeks)

The basis is variant B (facility cards with time chips), but **without day tabs**: all days are on one scrolling page, so a whole week or two is visible without clicking.

```
 Długość: (1h) 1,5h  2h  2,5h  3h
 Zakres:  (7 dni) 14 dni            dane z 18:31
 ─────────────────────────────────────────────
 ▌Pon 30.11 · dziś                        ← sticky day header
   Fame Sport   [17:00][17:30][18:00]   ↗
   Błonia       [17:00][20:00][20:30]   ↗
 ▌Wt 1.12
   Fame Sport   [16:30]                 ↗
   Błonia       brak wolnych
 ▌Śr 2.12
   Fame Sport   [17:00][17:30][18:00]
                [18:30][21:00] +2       ↗
   Błonia       [21:30]                 ↗
 ▌Cz 3.12        brak wolnych kortów
 ...
 Błonia Sport · dane z 18:31        ← AC-3.3 (per-facility fetch time)
 ...
```

View rules:

- **UX-1** A day is a section with a header that sticks to the top of the screen while scrolling (so you know which day you're looking at). Saturday and Sunday: header with a different background and bold day abbreviation, the whole day section on a slightly different background, so that weekends act as dividers when scrolling through 2 weeks. Weekend chips use the same time-of-day colours.
- **UX-2** Within a day: one row per facility, with start-time chips in ascending order and a "Rezerwuj ↗" (book) link to the facility's system at the end.
- **UX-3** Tapping a chip expands the details: `17:00–18:00 · wolne: b4, b5` (free: b4, b5) and a booking button.
- **UX-4** When there are more chips than fit in [ASSUMPTION] 2 rows, a "+N" expands the rest.
- **UX-5** A day with no free slots stays in the list as one collapsed line "brak wolnych kortów" (no free courts), so it's clear it didn't disappear because of an error. A facility with nothing free that day: "brak wolnych" (none free).
- **UX-6** Range switch: 7 days (default) / 14 days; value in the URL like the other settings.
- **UX-7** On desktop (wide screen) the same layout; days may flow into 2 columns.
- **UX-10** Language switch: a compact "PL / EN" text toggle in the top-right corner of the header, the active language in bold. Text labels rather than flags (a flag denotes a country, not a language). In English the day headers read e.g. "Sat 6 Dec", in Polish "sob. 6 gru".
- **UX-8** Chips are coloured by time of day (BR-5), using sky colours as the association; "After work", which most people look for, is the most prominent. Green and red are deliberately avoided (they suggest free/taken). Exact shades will be tuned for contrast during implementation:

  | Time of day | Colour | Light theme (background / text) | Dark theme (background / text) |
  |---|---|---|---|
  | Morning | pale yellow | `#FEF3C7` / `#92400E` | `#3A2A07` / `#FDE68A` |
  | Midday | teal | `#CCFBF1` / `#115E59` | `#06302D` / `#99F6E4` |
  | After work | coral (most prominent) | `#FDD5C0` / `#9A3412` | `#4A1A0A` / `#FDBA74` |
  | Evening | violet | `#EDE9FE` / `#5B21B6` | `#2A1458` / `#C4B5FD` |

  Colour is not the only carrier of information: chips of different times of day are separated by a small gap, and the colour legend doubles as the time-of-day filter toggles (AC-5.2).

```
 Pory dnia:  [■ Rano] [■ Południe] [■ Po pracy] [■ Wieczór]   ← legend = filter
 ▌Sob 5.12
   Fame Sport   [09:00][09:30]  [13:00]  [17:00][17:30]  [21:00]  ↗
                 └morning┘      └midday┘ └ after work ┘ └evening┘
```

- **UX-9** Number of free courts: when at least 2 courts are free for a slot, the chip has a small number in the corner (`[17:00 ³]`); a chip without a number = 1 court. Court names on tap (UX-3); on desktop also a tooltip on hover.

```
 Pory dnia: [■ Rano] [■ Południe] [■ Po pracy] [■ Wieczór]
            ☑ W weekend pokazuj cały dzień
 ▌Pt 4.12
   Fame Sport   [17:00 ²][17:30]  [21:00]                ↗
 ▓ SOB 5.12 ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
 ▓ Fame Sport   [09:00][10:00 ³]  [13:00]  [17:00]       ↗
 ▓ Błonia       [10:30 ²]  [14:00]                       ↗
```

### Considered and rejected

- **Discord-style list of time ranges** (one row per time range, followed by facilities and courts): long free blocks produce many near-identical rows, and booking links get lost.
- **Day tabs** (original variant B): require clicking day by day, no weekly overview.
- **Number of courts: one row per court** (the list grows several times over, slots repeat), **colour intensity** (colour already means time of day), **hover only** (doesn't exist on phones).
- **Days × hours grid** (heatmap): good overview, but unreadable on a phone and needs an extra step to see the facility. May return later as a "week map" view.

## 12. Assumptions

- The facility list and their court type (tennis/badminton/padel) are configured by the administrator, as today.
- Traffic is low (tens, not thousands, of users a day).
- The existing booking systems tolerate fetching the schedule every 5 min, as the current monitor does (with the current proxy mechanism).
- Everything marked `[ASSUMPTION]` needs confirmation.

## 13. External dependencies and risks

| Risk | Impact | Mitigation (business) |
|---|---|---|
| Facility systems block frequent requests | no data | one shared, short-lived schedule for all users (NFR-03) |
| tenis4u/twojtenis API change | facility disappears from results | message about the unavailable facility (NFR-04), quick provider fix |
| Slot taken between refresh and click | frustration | fetch time visible on the page, booking always in the facility's system |

## 14. Scope and phases

- **MVP:** FR-01…FR-09, FR-12, FR-14 (+ FR-11 if time allows), view as in section 11. Two hard-coded facilities. Discord keeps running unchanged in parallel.
- **Phase 2:** FR-10 (custom facility list in the link), FR-13 (push notifications), then Discord is retired.
- **Later:** "week map" view (days × hours grid), court-type filter once there are facilities of different types, **"recently freed" marking** (chips whose slot became free e.g. in the last hour) and **an extended UX-3** (tapping a chip lists the courts and when each became available). The MVP data contract must already support the last two without changes (ADR-0004).

### Browser notifications: possible without login?

Yes. The **Web Push** standard lets a website send notifications to a device, even when the page is closed. It works like this:

1. The user clicks "Włącz powiadomienia" (enable notifications); the browser asks for permission.
2. The browser gives the site an anonymous "subscription": an address the server can use to send notifications to **that one device**. It contains no name, email or other personal data.
3. The server stores the subscription together with the filters (facilities, hours, length) and, like the monitor today, checks for new slots every few minutes and notifies matching devices.

**So no accounts or login are needed:** the subscription itself identifies the device, and personalisation is the filters stored with it. Limitations worth knowing:

- **iPhone/iPad:** works from iOS 16.4, but **only after adding the site to the home screen**. In plain Safari without that step there are no notifications. On Android and computers (Chrome, Edge, Firefox, Safari on macOS) it works directly in the browser.
- Notification settings are **per device**: a phone and a computer are two separate subscriptions.
- Clearing browser data or revoking permission deletes the subscription, and it has to be enabled again.
- Requires HTTPS (the site will be public anyway).

## 15. Open questions

- ~~**OQ-1.** Current monitor and Discord~~ → decided: runs in parallel during the MVP; in phase 2 it is replaced by account-less web push notifications (section 14), then Discord is retired.
- ~~**OQ-2.** Results presentation variant~~ → decided: facility cards with chips, one list for 7/14 days (section 11).
- ~~**OQ-3.** Data freshness limit~~ → decided: 5 min, fixed fetch cycle shared with Discord, no manual refresh (ADR-0001).
- ~~**OQ-4.** Maximum game length~~ → decided: 4 h.
- ~~**OQ-5.** Court-type filter~~ → not in the MVP (both facilities are badminton).
- **OQ-6.** Hosting and domain → moved to the tech design.
- ~~**OQ-7.** Default hour range~~ → decided: whole day, chips coloured by time of day, legend doubles as filter (UX-8); Discord stays on the configured range (BR-6).
- ~~**OQ-8.** Notification limit~~ → decided: max 1 per 15 min per device (AC-9.5).
- ~~**OQ-9.** Time-of-day boundaries~~ → decided: Morning < 12, Midday 12–17, After work 17–21, Evening from 21 (BR-5).
