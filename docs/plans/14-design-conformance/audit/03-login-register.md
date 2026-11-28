# Design-conformance audit 03: Login and Register

## Visual check

Image pairs compared (design board image in `designshots/`, rendered at 1280x800; app screenshot in `shots/`, 1440x900; distances below are in CSS px measured on each image):

| Screen / state | Design image | App image |
| --- | --- | --- |
| Register, empty | `login--Main.png` | `desktop-register.png` |
| Register, errors | `login--RegisterErrors.png` (short password + mismatch) | `desktop-register-errors.png` (submitted empty, so not the same input) |
| Login, empty | `login--LoginEmpty.png` | `desktop-login.png` |
| Login, wrong credentials | `login--LoginError.png` | `desktop-login-wrong.png` |
| Login, submitting | `login--LoginSubmitting.png` | none |

Results on the 32 existing findings: **21 confirmed** (LR-01 to LR-13, LR-15, LR-17 to LR-20, LR-25 to LR-27), **11 not visible** (LR-14, LR-16, LR-21 to LR-24, LR-28 to LR-32), **0 corrected**, **0 removed**. Every finding the images can show matched what they show; the measured spacing (LR-05, LR-09), widths (LR-08) and colours (LR-02) agree with the source reading. **2 new findings** (LR-33V, LR-34V).

States with no app image, which stay source-only: Login submitting (LR-14, LR-29, LR-30), Register with a short and mismatched password (the app shot is an empty submit; LR-21, LR-22, LR-23), Register form-level error and pending (LR-24), Login non-401 error (LR-28), hover and focus states (LR-13 focus part, LR-32). Login session expired (LR-31) has neither a design nor an app image.

Caveat: in `desktop-login-wrong.png` and `desktop-register-errors.png` the button is in its hover tint (the pointer was still on it after the click), so the button colour there is lighter than the app's idle primary; colour comparisons use the empty-state shots.

Design: https://claude.ai/artifact/GoxhrHfTZJDHmxBZqKdvKX (version 1795864414-ab1e). Artboards read: `Main.dc.html` (1 Register, empty), `RegisterErrors.dc.html` (2 Register, validation errors), `LoginEmpty.dc.html` (3 Login, empty), `LoginError.dc.html` (4 Login, wrong credentials), `LoginSubmitting.dc.html` (5 Login, submitting). Tokens and classes resolved from `project/ds/etf-sell-planner/tokens.css` and `project/ds/etf-sell-planner/bundle.css` (no top-level `project/tokens.css` exists in the artifact).

**Missing from the artifact:** `canvas.json` lists a sixth board, `LoginExpired.dc.html` ("6 Login, session expired"), but the artifact does not contain that file. That state could not be compared (see "Could not verify").

Code read: `frontend/src/features/auth/{AuthLayout,LoginPage,RegisterPage,LogOutButton,redirect,registration,session}.ts(x)`, `frontend/src/components/FormField.tsx`, `frontend/src/components/ui/{button,input,card}.tsx`, `frontend/src/index.css`, `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/router.tsx:118-143`. There is no `RouteGuard.tsx`; the guard logic is `session.ts` (`requireSession`) and the `beforeLoad` hooks in `router.tsx`.

All artboards use the same page shell (wordmark, card, footer line), so shell findings are listed once under "Shared shell" and apply to both screens.

---

## Shared shell (all artboards)

### Global tokens and type

**LR-01** · wrong style/token · high
- Design: `tokens.css`: `--font-sans: "IBM Plex Sans", ui-sans-serif, system-ui, "Segoe UI", sans-serif`; `bundle.css:1` loads IBM Plex Sans 400/500/600 and IBM Plex Mono 400/500 from Google Fonts.
- App: `frontend/src/index.css:54-56` `--font-ui: "Inter", ui-sans-serif, ...`; no font is loaded anywhere (`index.html` has no font link, `main.tsx:4` only imports `index.css`, no `@fontsource` package), so the app renders in the system font.
- Fix: switch `--font-sans` to IBM Plex Sans / IBM Plex Mono and load them (self-host, for example via `@fontsource`, or the design's Google Fonts URL if that host is allowed).
- Visual: confirmed — every app shot renders in the macOS system font (SF-style glyphs, small password bullets), not IBM Plex Sans as in every design image; see also LR-34V for the visible weight loss.

**LR-02** · wrong style/token · high
- Design: `tokens.css` hex palette, for example `--background: #f6f7f9`, `--foreground: #17212b`, `--primary: #1f3d63`, `--muted: #eff2f5`, `--muted-foreground: #57636f`, `--border: #dde2e8`, `--input: #8b96a3`, `--ring: #2f6db5`, `--destructive: #b42318`, `--status-error-text: #a11d14`.
- App: `frontend/src/index.css:15-35` uses a different oklch palette (for example `--primary: oklch(0.42 0.09 240)`, `--input: oklch(0.87 0.008 250)` — a light grey where the design's input border is a mid grey `#8b96a3`, `--destructive: oklch(0.55 0.19 27)`).
- Fix: replace the `:root` values in `index.css` with the design system's `tokens.css` values.
- Visual: confirmed — primary is a lighter blue-teal in the app (button, wordmark) vs the design's navy; page background is a cool blue-grey vs the design's neutral #f6f7f9; input borders are a pale grey vs the design's clearly visible mid grey; the invalid border and error text are a bright red vs the design's darker #b42318 / #a11d14 (register-errors pair).

**LR-03** · missing element · medium
- Design: `tokens.css` defines `--status-error`, `--status-error-subtle`, `--status-error-text`, `--status-error-border` (and info/warning/success equivalents), `--sidebar-primary`, `--sidebar-primary-foreground`, `--shadow-xs|sm|md|lg`, `--control-height: 36px`, `--auth-panel-width: 400px`, `--radius-md: 6px`, `--radius-xl: 12px`; `bundle.css:82` `.ep-alert-error` and `:99` `.ep-error` use the status-error tokens.
- App: `frontend/src/index.css` has only `--info/--success/--warning/--destructive` (lines 32-35) and no status subtle/text/border, sidebar, shadow or size tokens; the auth screens therefore cannot express the error alert or inline error colours.
- Fix: add the missing token families to `index.css` and map them in `@theme inline`.
- Visual: confirmed — the missing status-error tokens show as bright red inline error text in desktop-register-errors.png and as plain red text instead of a tinted alert in desktop-login-wrong.png.

### Page layout and background

**LR-04** · wrong style/token · medium
- Design: every artboard `<main style="... display:flex; align-items:center; justify-content:center; padding:48px; background: var(--background); ...">` (`--background: #f6f7f9`).
- App: `frontend/src/features/auth/AuthLayout.tsx:6` `bg-muted p-8` (muted surface, 32px padding).
- Fix: use `bg-background` and `p-12` (48px).
- Visual: confirmed — app background is visibly bluer than the design's (all pairs); padding cannot be judged (content is centred far from the edges).

**LR-05** · wrong style/token · low
- Design: inner column `display:flex; flex-direction:column; align-items:center; gap: 20px` (wordmark, card, footer).
- App: `AuthLayout.tsx:6` `gap-6` (24px).
- Fix: `gap-5`.
- Visual: confirmed — wordmark-to-card gap measures about 24px in the app vs about 20px in the design (register pair).

### Wordmark / app icon

**LR-06** · missing element · high
- Design: all artboards `<div class="ep-wordmark" style="padding: 0"><i></i>ETF Sell Planner</div>`. `bundle.css:195-196`:
  ```css
  .ep-wordmark i { width: 22px; height: 22px; border-radius: var(--radius-sm); background: var(--sidebar-primary); display: grid; place-items: center; }
  .ep-wordmark i::after { content: ""; width: 10px; height: 10px; border: 2px solid var(--sidebar-primary-foreground); border-top: none; border-right: none; transform: translate(1px,-2px) skewX(-12deg); }
  ```
  (a 22px rounded `#1f3d63` tile with a white L-shaped tick mark drawn by the `::after` borders).
- App: `AuthLayout.tsx:7` `<p className="text-sm font-semibold tracking-tight text-primary">Stock Price Projector</p>` — text only, no icon.
- Fix: add the 22px icon tile before the name, reproducing the `.ep-wordmark i` / `::after` rules.
- Visual: confirmed — no icon tile before the name in any app shot; the design shows the 22px navy tile with the white tick on every board.

**LR-07** · wrong style/token · medium
- Design: `bundle.css:194` `.ep-wordmark { display:flex; align-items:center; gap: var(--space-2) /*8px*/; font-weight:600; font-size:15px; letter-spacing:-.01em; color: var(--sidebar-primary) }` (padding overridden to 0 on the auth screens).
- App: `AuthLayout.tsx:7` `text-sm` (14px), `tracking-tight` (-0.025em), `text-primary`, a `<p>` with no flex/gap.
- Fix: flex row, gap 8px, 15px, weight 600, letter-spacing -0.01em, colour `--sidebar-primary`.
- Visual: confirmed — the app wordmark is smaller (14px) and blue-teal, the design's is 15px navy, set beside the icon.

### Card

**LR-08** · wrong style/token · low
- Design: `bundle.css:215` `.ep-auth-card { width: var(--auth-panel-width) /*400px*/; background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl) /*12px*/; box-shadow: var(--shadow-sm); padding: var(--space-8) /*32px*/; display:flex; flex-direction:column; gap: var(--space-5) /*20px*/ }`, and the card element is the `<form>` itself.
- App: `AuthLayout.tsx:8` `w-full max-w-sm rounded-xl border bg-card p-8 shadow-sm` — 384px max width instead of 400px, Tailwind's default `shadow-sm` instead of `--shadow-sm` (`0 1px 2px rgba(15,23,32,.06), 0 1px 3px rgba(15,23,32,.08)`).
- Fix: width 400px (`--auth-panel-width`), shadow from the `--shadow-sm` token.
- Visual: confirmed — card measures 384px wide in the app vs 400px in the design; the shadow difference is too faint to judge at this size.

**LR-09** · wrong structure · medium
- Design: card is a flex column with a uniform 20px gap between heading block, alert (if any), each field and the button (`.ep-auth-card` gap `--space-5`).
- App: `LoginPage.tsx:42,48` / `RegisterPage.tsx:34,38`: heading outside the form, then `<form className="mt-6 flex flex-col gap-4">` — 24px after the heading, 16px between fields and button.
- Fix: one flex column with `gap-5` holding heading, alert, fields and button (no `mt-6`, no `gap-4`).
- Visual: confirmed — measured: notice/description to first label about 24px in the app vs 20px in the design; input bottom to next label about 16px vs 20px; last input to button 16px vs 20px (register pair; same on login).

### Heading

**LR-10** · wrong style/token · medium
- Design: `<h1 class="ep-h2">`; `bundle.css:18` `.ep-h2 { font-size:18px; line-height:28px; font-weight:600; margin:0 }`.
- App: `LoginPage.tsx:42`, `RegisterPage.tsx:34` `text-xl font-semibold` (20px/28px).
- Fix: `text-lg leading-7 font-semibold` (18px/28px).
- Visual: confirmed — app headings ("Create your account", "Log in") are visibly larger than the design's.

### Footer line

**LR-11** · missing element · high
- Design: all artboards, below the card: `<p class="ep-small ep-muted" style="margin: 0">Single-user app running on this computer.</p>` (13px/18px, `--muted-foreground`).
- App: `AuthLayout.tsx:5-10` renders nothing after the card.
- Fix: add the footer line to `AuthLayout` below the card.
- Visual: confirmed — "Single-user app running on this computer." is under the card in every design image and absent from every app shot.

### Field (FormField)

**LR-12** · wrong style/token · low
- Design: `bundle.css:91` `.ep-field > label { font-size:13px; line-height:18px; font-weight:500; color: var(--foreground) }`.
- App: `frontend/src/components/FormField.tsx:18` `text-sm font-medium` (14px/20px).
- Fix: label 13px/18px.
- Visual: confirmed — app labels are visibly larger (14px vs 13px) and lighter in weight (see LR-34V).

**LR-13** · wrong style/token · medium
- Design: `bundle.css:92` `.ep-input { height: 36px; padding: 0 12px; border: 1px solid var(--input) /*#8b96a3*/; border-radius: 6px; background: var(--card); box-shadow: var(--shadow-xs) }`; `:94` focus `outline: 2px solid var(--ring); outline-offset: 1px`; `:95` invalid `border-color: var(--destructive)`.
- App: `frontend/src/components/ui/input.tsx:10` size and radius match, but focus is `focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50` (3px half-transparent ring, border recoloured) instead of a solid 2px outline offset 1px; invalid adds `aria-invalid:ring-destructive/20`. Border colour differs via LR-02.
- Fix: focus as a solid 2px `--ring` outline, offset 1px; invalid state border only.
- Visual: confirmed (border colour: pale grey in the app vs the design's mid-grey #8b96a3, all pairs; invalid border red differs in shade, register-errors pair) — focus ring not visible (no focused shot on either side).

**LR-14** · wrong style/token · medium
- Design: `bundle.css:96` `.ep-input[disabled] { background: var(--muted); color: var(--muted-foreground) }` (used in `LoginSubmitting.dc.html`).
- App: `input.tsx:10` `disabled:opacity-50`.
- Fix: disabled input = muted background + muted-foreground text, no opacity.
- Visual: not visible — no app image of the submitting state. The design (LoginSubmitting) shows both inputs with a muted grey fill and muted text; code `input.tsx:10` (`disabled:opacity-50`) still stands.

**LR-15** · wrong structure · medium
- Design: `RegisterErrors.dc.html` inline errors: `<p class="ep-error" id="pe"><svg class="ep-i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg>Use at least 12 characters.</p>`; `bundle.css:99-100` `.ep-error { display:flex; gap:6px; align-items:flex-start; font-size:12px; line-height:16px; color: var(--status-error-text) }`, icon 14px, stroke 1.75.
- App: `FormField.tsx:32-36` `<p className="text-xs text-destructive">{error}</p>` — no alert-circle icon, colour `--destructive` instead of `--status-error-text`.
- Fix: render the 14px alert-circle icon before the message in a flex row, colour `--status-error-text`.
- Visual: confirmed — desktop-register-errors.png shows the identifier error as bright red text with no alert-circle icon; the design shows the 14px circle icon before each error in a darker red.

**LR-16** · wrong structure · low
- Design: `RegisterErrors.dc.html` shows help text and the error together (`<p class="ep-help" id="rules">` then `<p class="ep-error" id="pe">`, `aria-describedby="rules pe"`).
- App: `FormField.tsx:27-36` does the same (hint then error, both in `aria-describedby`). Matches; listed only to confirm the order is right. No fix.
- Visual: not visible — no app image shows hint and error on the same field (the empty submit errors only the identifier field, which has no hint).

---

## Screen: Register

### State 1 — Register, empty (`Main.dc.html`)

**LR-17** · wrong structure · high
- Design: heading and notice grouped in `<div style="display:flex; flex-direction:column; gap:8px">`; the notice is a box: `<div style="display:flex; gap:8px; align-items:flex-start; padding:10px 12px; border-radius: var(--radius-md); background: var(--muted); color: var(--muted-foreground); font-size:13px; line-height:18px"><svg class="ep-i" viewBox="0 0 24 24" aria-hidden="true" style="margin-top: 1px"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg><div>…</div></div>` (muted panel with a 16px padlock icon).
- App: `RegisterPage.tsx:35-37` `<p className="mt-1 text-sm text-muted-foreground">…</p>` — plain text, no panel, no padlock, 4px gap, 14px.
- Fix: replace the paragraph with the muted notice panel with the padlock icon, 8px below the heading.
- Visual: confirmed — the design's grey notice panel with padlock sits about 8px under the heading; the app shows plain grey text about 4px under it, no panel, no icon.

**LR-18** · wrong copy · medium
- Design: `Main.dc.html` notice text: "This app has a single account. Registration closes once you create it."
- App: `RegisterPage.tsx:36` "This app has one account. Once you create it, registration closes."
- Fix: use the design copy.
- Visual: confirmed — app shows "This app has one account. Once you create it, registration closes."

**LR-19** · missing element · medium
- Design: `Main.dc.html` identifier input `placeholder="owner@example.com"`.
- App: `RegisterPage.tsx:39-45` no placeholder.
- Fix: add `placeholder="owner@example.com"`.
- Visual: confirmed — app identifier field is empty; design shows the grey placeholder "owner@example.com".

**LR-20** · wrong copy · medium
- Design: `Main.dc.html` password help `<p class="ep-help" id="rules">At least 12 characters.</p>`.
- App: `RegisterPage.tsx:50` `hint="At least 12 characters. No other rules."`
- Fix: hint "At least 12 characters."
- Visual: confirmed — app hint reads "At least 12 characters. No other rules."

### State 2 — Register, validation errors (`RegisterErrors.dc.html`)

**LR-21** · wrong structure · high
- Design: both errors shown at once: password field `aria-invalid="true"` with "Use at least 12 characters." and confirm field `aria-invalid="true"` with "Passwords don't match." (value "hunter2" / "hunter").
- App: `RegisterPage.tsx:22-30` checks only the mismatch on the client and returns early; the length rule is only reported by the server after a submit (`api.fields.password`, line 53), and never on a mismatched submit. So the design's combined state (too short + mismatch) cannot appear; a mismatched short password shows only "Passwords don't match."
- Fix: validate the 12-character minimum on submit together with the match check and show both errors at once (the rule is UI validation mirroring the backend policy; the backend stays authoritative).
- Visual: not visible — the app shot is an empty submit, not the design's short + mismatched input. Related: on the empty submit the app flags only the identifier field and leaves the empty password unflagged (see LR-33V), which is consistent with the length rule never being checked on the client.

**LR-22** · wrong copy · medium
- Design: `RegisterErrors.dc.html` password error "Use at least 12 characters."
- App: the only too-short message is the server's, passed through verbatim: `RegisterPage.tsx:53` `api.fields.password` = `backend/src/app/identity/domain/account.py:62` "Password must be at least 12 characters."
- Fix: show "Use at least 12 characters." (client-side check per LR-21, or map the `password_policy` error type to that copy).
- Visual: not visible — no app shot of a too-short password.

**LR-23** · missing element · low
- Design: `.ep-error` with the alert-circle icon on both fields (see LR-15). The mismatch copy "Passwords don't match." matches `RegisterPage.tsx:61`.
- App: copy matches; presentation differs per LR-15. Fix: covered by LR-15.
- Visual: not visible — the mismatch error is not in the app shots; presentation gap is confirmed via LR-15.

### Register, extra behaviour not in the design

**LR-24** · extra element · low
- Design: no Register artboard shows a form-level error or a submitting state.
- App: `RegisterPage.tsx:63-67` form-level `<p role="alert" className="text-sm text-destructive">` (for example the 409 "Registration is closed…"), and `:68-69` button text "Creating account…" while pending. No design reference; likely needed. If kept, style the form error as the design's `.ep-alert ep-alert-error` (as in `LoginError.dc.html`) and the pending button as in `LoginSubmitting.dc.html`.
- Fix: keep, but align with the Login error/submitting patterns (LR-25, LR-29, LR-30).
- Visual: not visible — no app shot of a form-level register error or of the pending button.

---

## Screen: Login

### State 3 — Login, empty (`LoginEmpty.dc.html`)

**LR-25** · missing element · medium
- Design: `LoginEmpty.dc.html` identifier input `placeholder="owner@example.com"`.
- App: `LoginPage.tsx:49-54` no placeholder.
- Fix: add `placeholder="owner@example.com"`.
- Visual: confirmed — app login identifier field shows no placeholder (desktop-login.png vs login--LoginEmpty.png).

(Heading copy "Log in", labels "E-mail or username" / "Password", autocomplete `username` / `current-password` and the "Log in" button copy match.)

### State 4 — Login, wrong credentials (`LoginError.dc.html`)

**LR-26** · wrong structure · high
- Design: error is an alert placed directly under the heading, above the fields: `<div class="ep-alert ep-alert-error" role="alert"><svg class="ep-i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg><div><p class="ep-alert-title">Wrong username or password</p>Check both and try again.</div></div>`; `bundle.css:77-82` `.ep-alert { display:flex; gap:12px; padding:12px 16px; border-radius:8px; border:1px solid; font-size:13px; line-height:18px }`, `.ep-alert-error { background: var(--status-error-subtle) /*#fdecea*/; border-color: var(--status-error-border) /*#f1b8b2*/; color: var(--status-error-text) /*#a11d14*/ }`, `.ep-alert-title { font-weight:600; font-size:14px; line-height:20px; margin:0 0 2px }`.
- App: `LoginPage.tsx:62-66` `<p role="alert" className="text-sm text-destructive">{error}</p>` placed between the password field and the button; plain red text, no box, no icon, no title/body split.
- Fix: render an error alert (tinted box, border, alert-circle icon, bold title + body) between the heading and the first field.
- Visual: confirmed — desktop-login-wrong.png shows plain red one-line text between the password field and the button; the design shows a pink tinted bordered box with an alert-circle icon, bold title and body line, directly under the heading.

**LR-27** · wrong copy · medium
- Design: title "Wrong username or password" (no full stop) and body "Check both and try again."
- App: `LoginPage.tsx:11` `WRONG_CREDENTIALS = "Wrong username or password."`; no second line.
- Fix: title "Wrong username or password", body "Check both and try again."
- Visual: confirmed — app reads "Wrong username or password." with a full stop and no second line.

**LR-28** · extra element · low
- Design: only the wrong-credentials error is designed.
- App: `LoginPage.tsx:12,32` non-401 failures show "Something went wrong. Try again." in the same red text. No design reference; reasonable to keep.
- Fix: keep, but present it with the same `.ep-alert-error` pattern as LR-26.
- Visual: not visible — no app shot of a non-401 failure.

### State 5 — Login, submitting (`LoginSubmitting.dc.html`)

**LR-29** · wrong structure · medium
- Design: `<form class="ep-auth-card" ... aria-busy="true">`; both inputs carry `disabled`.
- App: `LoginPage.tsx:48-61` form has no `aria-busy`; inputs stay enabled while `logIn.isPending`.
- Fix: set `aria-busy` on the form and `disabled` on both fields while pending (styled per LR-14).
- Visual: not visible — no app image of the submitting state (source-only).

**LR-30** · missing element · medium
- Design: button `<button class="ep-btn ep-btn-default" type="submit" aria-disabled="true"><svg class="ep-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a9 9 0 0 1-15.5 6.3L3 16M3 12a9 9 0 0 1 15.5-6.3L21 8"/><path d="M21 3v5h-5M3 21v-5h5"/></svg>Logging in…</button>` — a 16px refresh/spinner icon before the text, gap 8px; `bundle.css:43` disabled = `opacity:.5; cursor:not-allowed`.
- App: `LoginPage.tsx:67-69` `disabled` button with text only; `button.tsx:7` `disabled:pointer-events-none disabled:opacity-50` (no `not-allowed` cursor). Text "Logging in…" matches.
- Fix: add the 16px refresh icon before "Logging in…"; use `cursor-not-allowed` rather than `pointer-events-none` for the disabled look.
- Visual: not visible — no app image of the submitting state. The design image shows the refresh icon before "Logging in…" on a faded navy button.

### State 6 — Login, session expired (`LoginExpired.dc.html`)

**LR-31** · missing state (design side) · — (not graded)
- Design: listed in `canvas.json` as "6 Login, session expired" but the file is not in the artifact; nothing to compare.
- App: `LoginPage.tsx:43-47` `<p role="status" className="mt-3 rounded-md border bg-muted px-3 py-2 text-sm">Your session expired. Log in again to continue.</p>`. Copy matches D01 spec line 18.
- Fix: none until the artboard is available; by analogy with LR-26 the design system would likely use `.ep-alert ep-alert-info` or `-warning`, but that is a guess, not a finding.
- Visual: not visible — no design image and no app image of the session-expired state.

---

## Other components in scope

**LR-32** · wrong style/token · low
- Design: `bundle.css:33-35` `.ep-btn` 36px tall, padding 0 16px, radius 6px, weight 500, `.ep-btn-default` = `--primary` background, `--shadow-xs`, hover `opacity:.9`.
- App: `button.tsx:7,11,16` h-9 / px-4 / rounded-md / font-medium match; hover is `hover:bg-primary/90` (background alpha, not element opacity) and focus is a 3px half-transparent ring, which the design does not define. Colour differs via LR-02.
- Fix: hover as `opacity-90`; otherwise only the token fix.
- Visual: not visible — the design has no hover/focus image. (The app shots taken right after a click, desktop-login-wrong.png and desktop-register-errors.png, show the button in a lighter tint, which is the `hover:bg-primary/90` state; there is nothing on the design side to compare it with.)

- `LogOutButton.tsx`: not drawn in any Login/Register artboard; not compared here.
- Dark theme: the design defines none (`tokens.css` has only `:root`, `bundle.css` has no dark rules); the app defines none either. No finding.
- Phone width: no phone artboard (spec D01 says desktop-only). No finding.
- Registration closed / redirects: no artboard; the app's `router.tsx:118-139` redirects (`/register` -> `/login` when closed, `/login` -> `/register` when open). No finding.

---

## Backend support

All data the designed screens need is in the API: `POST /api/v1/auth/register` (`RegisterAccountRequest {identifier, password}`), `POST /api/v1/auth/login` (`LogInRequest`, 401 for wrong credentials), `GET /api/v1/auth/registration` (`{open}`), `GET /api/v1/auth/session`. The 12-character rule is not exposed in `openapi.json` (no `minLength` on `password`), so a client-side check (LR-21) has to hard-code 12, mirroring `backend/src/app/identity/domain/account.py` `PasswordPolicy.MIN_LENGTH`. Not a "needs backend" item: the design needs no new field or endpoint.

**Needs backend:** none.

## Spec conflicts

None found. D01 does not prescribe anything the app does against the design. (D01 line 18 gives the session-expired copy the app uses; the matching artboard is missing, so no conflict can be assessed.)

## Could not verify

1. `LoginExpired.dc.html` ("6 Login, session expired"): listed in `canvas.json`, absent from the artifact's files; the expired-notice styling is unverified.
2. Exact rendered pixel output (for example Tailwind v4's default `shadow-sm` versus `--shadow-sm`) was compared from source only; nothing was run.
3. `LogOutButton` has no design in this artifact.

---

## New findings from the visual check

**LR-33V** · wrong structure · medium
- Images: `login--RegisterErrors.png` vs `desktop-register-errors.png`.
- Design: the only designed register errors are client-style field errors in the design's voice ("Use at least 12 characters.", "Passwords don't match."), each with the alert-circle icon.
- App: submitting the empty form sends it to the server (no client check for empty fields; `frontend/src/features/auth/RegisterPage.tsx:22-30` only compares password and confirm, and two empty strings match). The server's first error is shown verbatim on the identifier field, "E-mail or username must be 3 to 254 characters." (`RegisterPage.tsx:44`, `api.fields.identifier`), while the empty password and confirm fields get no error at all. So an empty submit shows one server-worded error out of three missing values, and the design's pattern (all field errors at once, design copy) is not followed.
- Fix: as part of LR-21, check on submit, on the client, identifier present, password at least 12 characters and confirm matching, and show all the field errors together in the design's wording; keep server messages only as a fallback.

**LR-34V** · wrong style/token · low
- Images: all pairs (labels "E-mail or username" / "Password" / "Confirm password", button text "Create account" / "Log in").
- Design: labels and button text are weight 500 in IBM Plex Sans and read clearly heavier than body text (`bundle.css:91` label `font-weight: 500`; `.ep-btn` weight 500).
- App: the labels and button text look close to regular weight, barely different from body text, although the code asks for `font-medium` (`frontend/src/components/FormField.tsx:18`, `frontend/src/components/ui/button.tsx:7`). The cause is the unloaded web font: the fallback system font's 500 renders lighter (`frontend/src/index.css:54-56`, LR-01). The password bullets are also smaller and more tightly spaced than the design's for the same reason.
- Fix: covered by LR-01 (load IBM Plex Sans 400/500/600). After that fix, check again that labels and buttons show the design's weight.
