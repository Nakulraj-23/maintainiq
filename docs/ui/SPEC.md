# MaintainIQ UI redesign spec (v2)

Goal: an industry-grade operations console that a rail-depot maintenance planner would believe is a real
product. Judged on 9 Jan 2027 by a university panel on a 13" MacBook Air screen (1440x900 effective, often
mirrored to a projector at 1280x720). Must look deliberate, dense but calm, and never break.

## 1. Design concept: "high-performance HMI"
Ground every choice in how real industrial control screens are designed (ISA-101 high-performance HMI
practice): neutral greys for everything normal, colour ONLY for abnormal states and actions, every live value
shown against its normal range, so an operator sees "is this normal?" without reading numbers. This is the
memorable idea of the product: the normal band. Our detector already learns a normal value and spread for each
feature per time of day; the UI draws that band behind every signal. When a line leaves its band it turns
amber (watch) or red (alarm). Nothing else on the screen is coloured.

Say this in the UI nowhere; it shows through restraint. (It goes in the design section of the docs.)

## 2. Tokens
Colour (light theme only; no dark mode needed):
- `--canvas #E4E7EA` page background (neutral grey, not cream, not white)
- `--surface #F4F5F6` panels; `--raised #FFFFFF` inputs, popovers, the active row
- `--ink #161B21` text; `--ink-2 #4E5966` secondary; `--ink-3 #7B8691` tertiary/axis
- `--line #CDD3D8` borders; `--line-2 #DDE1E5` grid
- `--data #2F3E4C` normal data lines; `--band #C9D2DA` normal band fill (50% opacity over surface)
- `--alarm #C42B1C` (critical), `--alarm-bg #FBE9E7`
- `--watch #B86E00` text / `--watch-fill #F2A900` marks, `--watch-bg #FFF4DC`
- `--ok #2D7A4B` (only for approved / supported / healthy chip), `--ok-bg #E6F2EA`
- `--action #1F5BB8` primary buttons, links, focus ring, selected nav; `--action-bg #E8EFFA`
- Sidebar: `--nav #1E252C` background, `--nav-ink #C9D1D9`, `--nav-active #FFFFFF` with 3px `--action` bar.

Type: **Archivo** (variable, has a width axis) via `@fontsource-variable/archivo` (verify the package name and
that the wdth axis file exists; if not, use `@fontsource/archivo` + `@fontsource/archivo-narrow`).
- Body 14px/1.45, weight 400. Labels 12px weight 500 sentence case (never ALL CAPS, no letter-spacing tricks).
- Headings: page title 22px/600; panel title 15px/600; KPI numbers 28px/600 condensed (wdth 80) with
  `font-variant-numeric: tabular-nums`. All numbers anywhere: tabular-nums.
- No monospace except actual code/ids in the audit log details.

Spacing: 4px base (4, 8, 12, 16, 24, 32). Radius: 6px panels, 4px controls, 999px chips only. Shadows: none on
panels (borders only); one soft shadow for popovers/drawers/toasts.

Icons: `lucide-react`, 16px, stroke 1.75, `--ink-2`. Use sparingly: nav items, status, actions.

## 3. App shell (all signed-in pages)
```
+--------+-------------------------------------------------------------------------+
| [mark] |  APU-01  Air production unit · Metro train (MetroPT-3)   [Data: real]   |  top bar 56px
| Maint  |  Plant time 18 Apr 2020, 14:00   [timeline scrubber w/ alert ticks]      |
| -ainIQ |  [+1h][+6h][+1d]  [Run to next alert]                [user ▾]          |
|        +-------------------------------------------------------------------------+
| Over-  |                                                                         |
| view   |   page content (max-width 1440, padding 24)                             |
| Alerts |                                                                         |
| Work   |                                                                         |
| orders |                                                                         |
| Library|                                                                         |
| Audit  |                                                                         |
| System |                                                                         |
|        |                                                                         |
| [role] |                                                                         |
+--------+-------------------------------------------------------------------------+
```
- Sidebar 224px, collapsible to 64px icon rail (remember in localStorage with try/catch). Badge counts on Alerts
  (open) and Work orders (pending approval).
- Top bar: asset name; data-source chip ("MetroPT-3 real data" neutral; "Synthetic test data" in `--watch`);
  plant clock (the replay cursor) as the strongest typographic element of the bar; a thin timeline scrubber
  showing replay progress from start to end with small red ticks where alerts opened (from /api/alerts);
  step buttons as a segmented control; primary "Run to next alert". While stepping: buttons disabled, the
  primary shows a spinner + "Replaying…". Planner/supervisor/admin can step.
- User menu: name, role chip, sign out.
- Responsive: under 1100px sidebar collapses to rail; under 760px rail hides behind a menu button; top bar wraps.

## 4. Pages

### 4.1 Sign in
Split screen: left 40% `--nav` panel with the product mark, one-line description ("Maintenance decisions you can
check, line by line."), and a small static illustration made of the normal-band motif (an SVG line inside a band
that leaves it at the right edge, turning red). Right: form card (username, password, show/hide, error inline,
"Sign in" button with loading state). Below the form a muted "Demo accounts: planner, supervisor, admin".

### 4.2 Overview (default page)
Row 1 — health strip (one panel, not separate cards): asset status chip (Normal / Watch / Alarm from the latest
scored hour vs threshold: < 0.7·thr Normal, < thr Watch, ≥ thr Alarm), current anomaly score vs alarm level as a
horizontal bar, open alerts, work orders awaiting approval, last diagnosis provider (e.g. "Groq · gpt-oss-120b" or
"Offline rules"). Each value labelled in plain words.

Row 2 — "Signals" grid: 6 instrument tiles (the 6 key features): duty cycle (%), compressor starts per hour,
pressure fall rate while resting (bar/min), oil temperature (°C), motor current (A), reservoir pressure (bar).
Each tile: label, current value large, unit, normal range for this hour as text ("normal 52–61 °C"), and a
48-hour sparkline (hourly) with the normal band shaded behind it. Tile border/value colour: neutral when inside
band; `--watch` when |z| ≥ 2; `--alarm` when |z| ≥ 4. Click a tile → opens a drawer with a larger 7-day chart
of that feature with its band.

Row 3 — left 2/3: "Anomaly score, last 7 days" area/line chart with the alarm line (dashed `--alarm`), shaded
red spans for alert periods, x-axis in plant time. Right 1/3: "Alerts" feed (newest first): status dot, "Alert 3",
start time, duration, top 2 signals in plain words, status chip (Open/Diagnosed/Closed); empty state text.

### 4.3 Alerts list
Table: ID, started, duration, peak score, top signals, diagnosis verdict chip, work-order status, status. Filter
chips: All / Open / Diagnosed / Closed. Row click → alert detail.

### 4.4 Alert detail (the money screen)
Header: "Alert 3 · Air production unit" + time range + a 4-step progress tracker that is genuinely sequential:
Detected → Diagnosed → Work order drafted → Approved (done steps filled, current outlined).

Two-column body (left 7/12, right 5/12):
Left:
- "What changed" panel: diverging horizontal bar chart of z-scores per feature (centre line = normal, bars
  right = higher, left = lower, coloured by severity), each row: plain label, observed vs normal with units.
- "Sensor readings around the alert": the 3 stacked raw-sensor charts (pressure, oil temperature, motor
  current) sharing one x-axis, alert window shaded, NO data after the plant clock.
Right:
- "Diagnosis" panel. Before diagnosis: explanation + primary button "Diagnose this alert" (spinner while running,
  error inline with retry). After: verdict banner (Supported = ok, Partial = watch, Abstain = alarm) with the
  failure-mode name in title case and "4 of 5 statements kept". Then three groups — Why / Check first / Fix —
  each statement with citation chips (`Pressure fall rate` for signals, `Air leak › Symptoms` for passages).
  Clicking a chip opens a popover showing the exact evidence: for a signal, observed vs normal with z; for a
  passage, the passage text with matching words highlighted. This traceability is the product's key feature;
  make it obvious and pleasant. Below: "Removed by the evidence gate" (collapsed by default when empty, shown
  open when not): each removed statement struck through with the failed check as a small label (e.g.
  "Invented number") and the reason. Footer meta: provider · model · time taken · documents considered.
- "Work order" panel: button "Draft work order" (disabled with tooltip when abstain). After drafting shows a
  compact work-order card linking to the work-order page.

### 4.5 Work orders
Master–detail: list on the left (title, alert, cost, status chip, drafted by, time) with filter (Pending /
Approved / Rejected / All); detail on the right: title, status, failure mode, actions (from diagnosis), parts
table (part, qty, in stock, cost), labour line (assumed rate labelled), total, downtime window, "How the
planner built this" — a vertical step list of the tool calls (tool name in plain words, arguments summary, result
summary), any planner problems as watch notices. Supervisor actions: note field + Approve (primary) / Reject
(secondary, requires note). Show why a planner can't approve ("Needs a supervisor").

### 4.6 Library (Module C showcase)
Left: list of the 11 failure-mode notes (title, number of passages, parts). Right: the selected note rendered by
section (Symptoms, Likely causes, Checks, Repair actions), its parts and labour hours, sources line (shows
"Sources to be added" in `--watch` if TODO). Top: a search box that calls `/api/library/search?q=` and shows
ranked passages with both ranks (meaning rank, keyword rank) and the fused score — a live demo of hybrid search.

### 4.7 Audit log
Table with filters by action group (Sign-in, Watcher, Diagnosis, Work orders, Replay) and actor; time, actor,
action in plain words ("Approved work order 2"), details as key–value text. Newest first. "Entries are only added,
never changed" as the page subtitle.

### 4.8 System (Module A/B showcase)
Panels: Watcher model (method, trained from–to, threshold, number of training hours); Evaluation results from
`docs/results/*.json` (detector comparison table: method, failures caught, false alerts per week; gate stress
test: errors removed, correct statements wrongly removed — each labelled with its data source and the honesty
note); AI providers (calls, success rate, average latency, tokens per provider from /api/llm-calls; which
providers are configured — key present yes/no, never the key); Carbon (latest CodeCarbon test run from
docs/results/carbon_test_run.md or emissions.csv if present).

## 5. Behaviour and quality floor ("no breaks")
- Central API client with typed errors; every page has loading skeletons, an error state with "Try again", and an
  empty state that says what to do next. A top-level React error boundary shows a friendly recovery screen.
- 401 → back to sign in with "Your session ended. Sign in again."
- No layout shift when data loads; charts have fixed heights.
- Keyboard: visible focus ring (`--action`), all actions reachable by Tab; Escape closes drawers/popovers.
- Contrast WCAG AA for text; colour is never the only signal (chips have text, verdict has text).
- `prefers-reduced-motion` respected. Motion: only state feedback (popover open, drawer slide 150ms, button
  spinner). No entrance animations.
- Times shown in plant time (the dataset is 2020), format "18 Apr 2020, 14:00"; no "ago" relative to the real
  clock.
- Polling: after each replay step, refresh the visible page's data (no timers needed).
- Production build has no console errors or React warnings; `npm run build` with TypeScript strict passes.

## 6. Backend endpoints to add (FastAPI, keep existing ones working)
- `GET /api/features?hours=48` → hourly windows up to the cursor: `[{t, features:{...}, score, flagged}]` plus,
  per point, the normal band per key feature: `band:{feature:[low, high]}` where low/high = regime median ∓
  2·scale from the active WatcherModel state (regime chosen by that hour). Also the latest z per key feature.
- `GET /api/library` → notes with sections, parts, labour hours, sources, passage ids.
- `GET /api/library/search?q=...&k=6` → hits with doc, section, text, fused score, vector rank, keyword rank.
- `GET /api/chunks/{id}` → a passage (for citation popovers) — or include passage texts for the cited ids in the
  alert-detail response (`diagnoses[].passages`), whichever is simpler.
- `GET /api/system` → watcher model info, provider configuration (`configured: true/false` per provider, never
  key values), llm mode, embedder name, evaluation JSONs from `docs/results/`, carbon summary if present.
- Add pytest tests for every new endpoint (auth required, shape, no data after cursor, no secrets in /system).

## 7. Must not change
Auth rules, gate logic, planner logic, detector, data. Existing tests must keep passing. Keep FastAPI serving
`frontend/dist` (one-process demo). Keep CORS for the Vite dev server.
