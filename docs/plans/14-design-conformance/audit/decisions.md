# Design audit: owner decisions (28 Nov 2026)

Baseline rule: the design wins unless a line below says otherwise. The app name stays "Stock Price Projector".

Dependencies approved: `@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono`, the Radix packages behind the missing shared components, `sonner`.

Backend: where a design element needs data the API lacks, build it.

| # | Topic | Decision | Effect on findings |
| --- | --- | --- | --- |
| 1 | Sidebar identifier | App wins | Keep the signed-in identifier in the sidebar (SH-17 dropped); style it to fit the design's footer. |
| 2 | System status line | Design wins | Remove "System status: Backend ready" from the Dashboard (DB-35). Spec 00a's shell-readiness line needs amending. |
| 3 | "Coming soon" item | App wins | Keep the app's current treatment (SH-14 dropped). |
| 4 | Advice notice | Design wins | Notice only on the plan tile (DB-17, DB-32). Spec 10 line 127 needs amending. |
| 5 | Dashboard valuation labels | Spec wins | Labels cover every added symbol; no held-only filter (DB-33 dropped, no backend change). |
| 6 | Symbols Remove control | Spec wins | Keep Remove (SY-29 dropped); style it to the design system. |
| 7 | Symbols "As of" column | Design wins (chosen by Claude on the owner's request) | Replace "Data age" with an "As of" date column (SY-24); staleness stays visible through the stale warning. Reason: an absolute date is clearer than a relative age and D04's own design prompt says "as of" date. |
| 8 | Stale-prices warning | Design wins | Title "Market data unavailable" plus body line (SY-39). D04 line 36 needs amending. |
| 9 | Price decimals | App wins | Prices keep up to 4 decimals per ADR 0004 (SY-32, VA-70V dropped as conflicts). |
| 10 | Share quantities | Design wins | Show whole share counts. Assumption to confirm in the spec: fractional holdings still show their decimals, without trailing zeros. |
| 11 | Multipliers | Two decimals | Glossary wins: "1,50", "0,00" (ST-42 dropped). |
| 12 | Fiscal partner | Spec wins | Keep fiscal partner and allocation on Box 3 and in Taxation settings (BX-24, ST-51 dropped); fit them into the design's layout. |
| 13 | Box 3 year picker | Design wins | Picker includes next year (BX-05, BX-15). Spec 07 line 107 needs amending. |
| 14 | Box 3 column label | Spec wins | Keep "Last close on or before 1 Jan" (BX-11 dropped). |
| 15 | Notification title | D03 wins | Keep "Price update failed, using stored data" (NT-25 dropped for that title). |
| 16 | Import ISIN | Design wins | ISIN under the product name, no separate column (IM-34). D06 line 33 needs amending. |
| 17 | Import formats | Backend wins | Keep DEGIRO Account and IBKR Flex support; the upload copy lists all supported formats (IM-19, IM-27 adjusted). |
| 18 | Import extras | App wins | Keep "ignored" rows and the suggestion buttons (IM-31, IM-49 dropped); style them to the design system. |
| 19 | Model comparison "no value" | Design wins (chosen by Claude on the owner's request) | "—" in the Low/Fair/High cells with the reason as a note under the model name (VA-53, VA-54). Reason: keeps the columns aligned and still shows the reason. D08 line 28 needs amending. |
| 20 | Monte Carlo name | "Monte Carlo (GBM)" (chosen by Claude) | Spec and backend wording stays; no change. |
| 21 | Baseline comparison | Spec wins | Keep per-ETF blocks; no year-level average price (WP-43 backend item and WP-44 dropped). |
| 22 | Sign position on money | Design wins | "+€ 412,00" / "−€ 412,00" everywhere (WP-81V, WA-14, DS). The D00 rule and `lib/format.ts` change. |
| 23 | "Consensus of N models" | App wins | N keeps counting every model the backend reports (VA-72V dropped). |
| 24 | Import, listing on another exchange | Keep as is | IM-71V dropped. |
| 25 | Exchange display | Show both | Exchange name and code (and the ticker); the venue name needs a backend field (SY-58V, IM-47, IM-51). |
