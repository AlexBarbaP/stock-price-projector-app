# Number format

How every figure in the app is written: English UI words, Dutch number format, tabular numerals.

The backend sends exact `Decimal` strings; the frontend only formats them (one `src/lib/format.ts`, no arithmetic). Rounding happens on the server (ADR 0004): money 2 dp, prices up to 4 dp.

| Kind | Format | Example |
| --- | --- | --- |
| EUR amount | `€` + no-break space, `.` thousands, `,` decimals, 2 dp | `€ 1.234,56` |
| Negative amount | U+2212 minus before the euro sign | `−€ 412,00` |
| Signed change | always `+` or `−`; zero has no sign | `+€ 412,00`, `−€ 87,15` |
| Price | 2 dp, up to 4 when the source has them | `€ 98,40`, `€ 61,2050` |
| Shares | whole numbers, `.` thousands | `1.240` |
| Percentage | `,` decimals, `%` without a space, 1 dp (2 dp for tax rates) | `6,04%`, `36%` |
| Signed percentage | `+1,8%`, `−0,4%` | |
| Valuation score | integer with sign, −100…+100 | `+47`, `−12`, `0` |
| Scaling factor | multiplication sign, Dutch decimal | `×1,5`, `×0,75`, `×0` |
| Date | day, lowercase Dutch month abbreviation, year | `21 nov 2026` |
| Short date / data age | | `21 nov`, `21 nov, 18:35` |
| Month | | `dec 2026` |

Month abbreviations: jan feb mrt apr mei jun jul aug sep okt nov dec.

Do:
- Right-align numbers in tables and keep the unit in the cell (`€ 98,40`), not the header.
- Put the sign in the text and colour it with `gain` / `loss` as a second signal.
- Use `−` (U+2212), not a hyphen, so columns of signed figures line up.

Don't:
- Abbreviate amounts (`€ 182k`) anywhere a decision is made; full figures only. Chart axis labels may use `€ 120` without decimals.
- Show more precision than the server rounded to.
