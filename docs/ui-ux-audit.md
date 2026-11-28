# UI/UX audit — clean pilot workspace

Audited routes: Home, Feedback, Feedback detail, Issues, Issue detail, Trips, Trip
detail, Conductor and Settings. The legacy Calls, Journeys, Passengers and Simulator
surfaces were audited in the first pass and removed in the dead-code cleanup. Checked
at 360, 390, 768, 1024 and 1280px with Playwright/Chromium, forced `:hover`/`:active`
states via CDP, axe-core contrast/keyboard scans and a production build.

## Fixed in the polish pass

| Severity | Finding | Where | Fix |
| --- | --- | --- | --- |
| P0 | Ghost button in the dark urgent strip turned white with white text on hover/press (button appeared blank) | `ops.module.css` urgent-action skin + global `.button-ghost:hover` | Higher-specificity dark-surface hover/active rules keep a translucent white fill and white label |
| P0 | Sidebar close X became white-on-white on hover at ≤1100px | `.icon-button:hover` vs `.sidebar-close` specificity | Dedicated dark sidebar close hover/active rules |
| P1 | Almost no pressed states; touch users got sticky hover instead of press feedback | all interactive controls | Shared `:active` states and hover rules only under `(hover: hover) and (pointer: fine)` |
| P1 | Legacy segmented control selection snapped to near-white | `globals.css` `.segmented-control button.active` | Orange-pale selected state + transition, matching filter chips |
| P1 | Simulator send button flashed near-white when disabled | `.composer-send:disabled` | Stays green with reduced opacity; added accessible name |
| P1 | Feedback and issue tables required horizontal scrolling at phone widths | `ops.module.css`, `feedback/page.tsx`, `issues/page.tsx` | Stacked card rows at ≤820px; no horizontal overflow at 360–1024px |
| P1 | Conductor sheet appeared instantly as a white panel; no Escape/focus trap/scroll lock | `ConductorTrip.tsx`, `conductor.module.css` | Slide/fade entrance, initial focus, Tab trap, Escape, inert background, scroll lock, focus restore |
| P1 | Mobile drawer links were tabbable while closed; no Escape or ARIA state | `AppShell.tsx`, `globals.css` | `aria-expanded`/`aria-controls`, visibility hiding, inert main, Escape, focus restore, fade scrim |
| P1 | `/settings` reported “cannot reach the API” when the legacy campaign endpoint returned “Campaign not found” | `app/settings/page.tsx` | Replaced with a data-first pilot controls page using `/pilot/status` and `/health` |
| P1 | “Move to in review” wiped the action note after refresh (prop-to-state `useEffect`) | `IssueResolution.tsx` | Removed the sync effect; state initialises once and updates from mutation responses |
| P1 | Simulator turn errors were invisible during a call and failed optimistic messages stayed in the transcript | `CallSimulator.tsx` | Active-call error region, input restore, optimistic message rollback, mic guards |
| P1 | Route changes/filters gave no immediate feedback | dynamic pages | Root `loading.tsx` skeleton, pending filter opacity, `useTransition` around `router.refresh()` |
| P1 | Filter links jumped the viewport or lost active semantics | `feedback`, `issues`, `trips` filters | `FilterLink` with `router.push(..., { scroll: false })`, `aria-current`, pending state |
| P1 | Several muted labels and status chips failed 4.5:1 contrast | tokens, stat cards, conductor chips | Darkened muted/orange tokens, fixed accent-card and status-chip overrides; axe now reports 0 violations on primary routes |
| P1 | 7.5–8.5px operational labels and table heads were below a readable floor | CSS modules | Raised every 7.5/8/8.5px rule to 9.5px minimum; icon touch targets raised to 24–28px |
| P1 | Feedback/issue tables forced horizontal scroll at 1101–1312px | `ops.module.css` | Compact table layout now applies up to 1320px; table scroll is 0px at 1101, 1200 and 1280 |
| P1 | Page title jumped from ~30px to 45px at the 860px breakpoint | `globals.css` | One descending `clamp(32px, 4.4vw, 44px)` scale; no breakpoint jump |
| P1 | Settings links promised campaign/integrations content that no longer existed | settings, journeys, simulator | Added a Connections section at `#integrations`; relabelled the journeys link “Pilot controls”; settings now uses ops panel primitives |
| P1 | Missing feedback/issue/trip records showed the generic Docker error card | detail routes, `safeServerFetch` | Preserve API status; call `notFound()` on 404 so the not-found page is shown instead |
| P1 | Sidebar width was fixed at 252px with no way to reclaim space | `AppShell.tsx`, `globals.css`, `layout.tsx` | 252px ↔ 72px icon-rail toggle, cookie-persisted with no hydration flash, dark-surface hover/active states, divider and labelled icons when collapsed; the logo is removed in the collapsed rail and the mobile drawer is unchanged |
| P1 | Four 154px KPI cards consumed a full band of the Home page for four numbers | `app/page.tsx`, `KpiStrip.tsx`, `ops.module.css` | One 64px KPI strip: value + label + hint in a single row, 2×2 below 1000px, tone-coded icons, no clipped labels at 360–1440px |
| P1 | Legacy web surfaces duplicated the old call/phone model and were not in navigation | `/calls`, `/journeys`, `/passengers`, `/simulator` | Removed the four routes and their orphaned components/types; 404 links and shell titles updated |
| P2 | Non-interactive insight strip lifted on hover | `globals.css` | Removed the fake affordance |
| P2 | Cards stretched to the tallest sibling, leaving large empty panels | detail grids | `align-items: start` on detail/section grids |
| P2 | Conductor empty alert/exception sections consumed two full cards | `ConductorTrip.tsx` | Sections hidden when empty, replaced by one quiet status line |
| P2 | Conductor secondary actions required scrolling to the end of a long stop list | `ConductorTrip.tsx` | Fixed bottom action bar with safe-area padding and page bottom offset |
| P2 | Pilot status reported “PAUSED” before its first fetch resolved | `PilotMiniStatus.tsx` | Explicit `CHECKING` state and immediate refresh event after pause/resume |

## Deferred / remain

| Severity | Finding | Why deferred |
| --- | --- | --- |
| P2 | Feedback/issue grids are still `div` grids without table semantics | Converting them to real tables or ARIA table roles conflicts with the current row-level links; needs a component refactor |
| P2 | Some static conductor/settings content is inside client components | Requires a server/client split refactor; no visual defect |
| P2 | Dead dashboard CSS from the removed legacy routes | Global selectors are still shared; selector-level pruning needs a coverage pass rather than blind deletion |
| P2 | Per-route metadata titles | Every non-conductor route still shares the layout title |
| P2 | View transitions between routes | Loading skeleton + page entrance covers the perceived-performance need without adding experimental navigation behaviour |
| P2 | Bespoke CI UI lint | Existing CI builds the web app; the checklist in `ui-ux-guidelines.md` is the review guard for now |

## Verification

- `npx tsc --noEmit` — pass.
- `npm run build` — pass (Next.js 16.4.6, 13 routes; the four legacy routes and
  their orphaned components were removed).
- axe-core: 0 violations on Home, Feedback, Issues, Trips, Conductor and Settings at
  desktop and phone widths; 0 violations with the conductor sheet open.
- No document-level horizontal overflow on primary routes at 360, 390, 768, 820, 861,
  900, 1024, 1101, 1200 or 1280px; the feedback table reports 0px internal scroll at
  1101, 1200 and 1280.
- Missing feedback IDs render the not-found surface instead of the Docker error card.
- Forced-state probes confirm the dark urgent ghost button and sidebar close stay
  legible through hover and active; the normal ghost button warms to cream instead of
  flashing white.
- Escape closes the drawer and the conductor sheet and restores focus to the trigger.
- The sidebar collapses from 252px to 72px, keeps the toggle focused, persists
  across a reload through its cookie, and expands the full labelled drawer below
  1100px. No horizontal overflow at 1101, 1280 or 1440px in either state.
- The Home KPI strip is 64px tall at desktop and 129px in its 2×2 phone layout;
  no label or hint clips at 360, 390, 430, 700, 860, 900, 1000, 1101, 1280 or
  1440px.
- axe-core reports 0 violations with the sidebar collapsed and expanded, and on
  the compact KPI strip at desktop and phone widths.
