# Box 3 rates

The figures the Box 3 estimate uses, one set per year. Edit them in Settings, under Taxation (Box 3), or through the API. Every call needs a logged-in session. Nothing is seeded; you enter the rates yourself.

## Taxation section in Settings

Open Settings and choose Taxation (Box 3). One card, **Box 3 rates per year**, holds a table with one row per year, newest first, and one button, **Save Box 3 rates**. Columns:

- Year.
- Deemed return (% inside the input).
- Tax-free allowance (€ inside the input).
- Rate (% inside the input).
- Fiscal partner (a switch, "Fiscal partner YYYY").
- Your allocation (% inside the input; a dash without a partner).
- Actions: **Delete rates**.

How to use it:

- Type percentages, not fractions: 6,04 for 6,04 %. Numbers follow the [number input rule](app-shell.md#number-input-in-settings): a decimal comma, with dots as thousands separators, in every field, the allowance included (57000,00, 57.000,00 or 57000.00). Beware that "57.000" reads as 57000, not 57. Saved rows show percentages and the allowance with a decimal comma and no thousands grouping (6,04 and 57000,00).
- This year and next year always have a row. A year with no rates reads **No rates set** (a warning row) with empty fields; fill it in to create the rates. Only when no year is listed at all does the card point you to the Belastingdienst's published figures; nothing is filled in for you.
- **Add year** adds an empty row at the top for another year. If rates for that year already exist, saving is refused with "Rates for YYYY already exist. Edit that row instead." under the Year field.
- **Save Box 3 rates** saves every row you edited or added, one request per row, and creates the year if it is new. Rows you did not touch are not sent.
- Errors: "Enter a percentage, like 36,00.", "Enter an amount, like 57.684,00." and "Enter the year as a whole number." appear under the field, replace its help line and clear when you edit that field. Nothing is saved for a row until its fields are valid.
- **Partial save**: if some rows are saved and one is refused, no toast appears. The alert reads "Not everything was saved", names the saved years ("2025 was saved.") and asks you to fix the field; the refused row keeps what you typed and its message, and rows you added but not yet saved stay in place.
- With a partner, leave Your allocation blank and it is 50 %. The fiscal partner switch and the allocation stay per year, in the same row.
- **Delete rates** on a row asks "Delete the YYYY rates?" in a dialog; confirming deletes at once (no Save needed) and shows a "Box 3 rates deleted" toast. The year then reads No rates set (if it is this year or next) and its estimate says no rates.
- After a successful save a "Settings saved" toast appears with "Box 3 settings are in effect." and a **Close** button. An **Open the Box 3 estimate** link leads to the [Box 3 view](#the-box-3-view). While the rates load the card shows grey rows; if they cannot be loaded it shows "Could not load the Box 3 rates."

## The Box 3 view

The screen shows the estimate for one year.

- Reach it from the **Box 3 estimate** link at the top of the [Wallet](wallet.md), or go to `/box3?year=2025` (any year). With no `year` it opens the current year.
- The year picker runs from the first year (your earliest holding movement) to the current year. The year you opened is always in the list. With no holdings yet, only the current year is offered.
- The holdings on 1 January: one row per Symbol with its shares, the last Quoted close on or before 1 January, that price's date and the value. A Symbol with no price shows "No price" and "—".
- The calculation card, with no fiscal partner: Value on 1 January, Allowance, Box 3 base, Deemed return, Rate and one **Estimated tax** row.
- With a fiscal partner: **Allowance × 2 (fiscal partner)**, **Estimated household tax** and **Your estimated share (x%)**, where x is your allocation.
- Rates show with a decimal comma and at least two decimals ("36,00%", "6,04%"); extra digits you entered are kept (6,045% stays 6,045%).
- While another year loads, the view shows "Loading estimate…" and not the previous year's figures.
- A `year` in the address below 2000 or after next year is ignored, and the view opens the current year.
- It is an estimate, never an assessment.

### When something is missing

- A price is missing: an alert names the Symbols, the total in the holdings table is marked "(incomplete)" because it adds only the priced Symbols, and no tax is shown. If rates exist, the calculation card still shows Value on 1 January, Deemed return and Rate (and Your allocation with a fiscal partner), without the allowance, base and tax rows, plus the "Edit rates for YYYY in Settings" link.
- No rates for the year: there is no calculation card. A note says "No Box 3 rates for YYYY yet" with an "add them in Settings" link to the Taxation section (see "Taxation section in Settings" above). If a price is also missing, the alert shows as well.

### Refreshing

The view reloads after you add, edit or delete a transaction, after an import is confirmed, and after you save rates in Settings.

## Endpoints

- `GET /api/v1/box3/rates` returns `items`, one per year that has rates, newest first, and `years_without_rates`: next year and this year (in that order) when you have entered no rates for them (the "No rates set" rows). A year with rates is not listed there.
- `PUT /api/v1/box3/rates/{year}` creates the year's rates or replaces them. It returns the saved rates.
- `DELETE /api/v1/box3/rates/{year}` removes that year's rates and answers 204. It is idempotent: a year with no rates also answers 204. After a delete the year appears in `years_without_rates` (if it is this year or next) and its estimate says `no_rates`. The year must be 2000 to next year, as when saving; anything else answers 422 and deletes nothing. The Taxation section offers it as **Delete rates** on each row.

## Fields

| Field | Meaning |
| --- | --- |
| `deemed_return` | Deemed return, a fraction from 0 to 1. 0.0604 means 6.04 %. |
| `rate` | Tax rate, a fraction from 0 to 1. 0.36 means 36 %. |
| `allowance_per_person` | Tax-free allowance per person, in EUR (2 decimals, 0 or more). |
| `fiscal_partner` | `true` if you have a fiscal partner that year. |
| `owners_allocation` | Your share of the Box 3 base, a fraction from 0 to 1. Optional. Omitted, it is 1 without a partner and 0.5 with one. |

## Rules

- Fractions are never percentages: send 0.36, not 36.
- Fractions (`deemed_return`, `rate`, `owners_allocation`) take at most 6 decimal places and the allowance at most 2. More is refused with a 422 naming the field; nothing is rounded for you. Responses return fractions with 6 decimal places and the allowance with 2.
- Without a fiscal partner the allocation must be 1.
- The year is 2000 or later and at most next year.
- A bad value gets a 422 problem naming the field. Nothing is saved.

# Box 3 estimate

What your Box 3 tax would be for a year. Always an estimate, never an assessment: the response carries `is_estimate: true`. The screen is described under "The Box 3 view" below; the API is described here.

`GET /api/v1/box3/estimates/{year}` needs a logged-in session. The year is 2000 or later and at most next year, else 422.

## How it is worked out

- Holdings are the shares from trades dated before 1 January of the year (a trade on 1 January is not counted).
- Each Symbol is priced at its last Quoted close (the price the exchange quoted that day, not the adjusted close) on 1 January or in the 7 days before it. A Symbol with no Quoted close in that window is "price missing". The sum is the value on 1 January.
- On screen, the failed estimate shows that message in place of "Could not load the estimate.", for example "<Symbol> is quoted in <CUR>; the app handles EUR only."
- A held Symbol quoted in a currency other than EUR is refused: the estimate returns a 422 `currency-not-supported` error (naming the Symbol and its currency) instead of an estimate, because the app handles EUR only.
- Allowance: the tax-free allowance per person times 2 with a fiscal partner, else times 1. The base is the value minus the allowance, never below 0.
- `household_tax` is base x deemed return x rate. `owners_share` also multiplies the base by your allocation.
- Amounts are rounded once at the end (money 2 decimals, prices 4, shares 6).

## Fields

| Field | Meaning |
| --- | --- |
| `year`, `is_estimate`, `value_date` | The year, `true` (always present, never `false`), and 1 January of that year. |
| `first_year` | The year of your earliest holding movement (first buy or sell). Null when there is none. |
| `value_on_1_january` | The value in EUR. |
| `lines` | One per Symbol held: `symbol_id`, `isin`, `name`, `ticker`, `shares`, `price`, `price_date`, `value`. `isin` is the Symbol's ISIN. `name` and `ticker` are null for a Symbol Market Data does not know. Price, date and value are null when no price was found. |
| `rates` | The rates used, or null. |
| `household_allowance`, `base`, `deemed_return_amount`, `household_tax`, `owners_share` | The tax figures; all null when `no_tax_reason` is set. `deemed_return_amount` is the base times the deemed return, before the rate; `household_tax` is that amount times the rate (worked from the unrounded amount, so the tax is rounded once). |
| `value_date_reached` | `true` once 1 January of the year has arrived (today is on or after it), `false` while it is still ahead. |
| `no_tax_reason` | Why there is no tax: `date_not_reached` (1 January is still ahead), `no_rates` (no rates entered for the year) or `price_missing` (a held Symbol has no price). Null when tax is given. `date_not_reached` wins over the others; if only the other two apply, `no_rates` is given. |

## When 1 January is not reached

Next year is a valid year, so asking for it is not an error. While 1 January of the year is still ahead, the response has `value_date_reached: false`, `no_tax_reason: date_not_reached`, no `lines`, a `value_on_1_january` of 0.00 (it means "no value yet", not "worth nothing") and no tax figures. The year's `rates` are still returned if you have entered them. No holdings or prices are read. Show the value as unavailable, not as 0. The Box 3 view does not handle this state yet; it is updated in a later design task.

## When a price is missing

The value and lines are still returned, but the total is partial: it adds only the Symbols that have a price, so it is lower than the true value. No tax is given. Do not copy the value into a tax return in that case. A price can be missing when the Symbol has no Quoted close on 1 January or in the 7 days before it (an illiquid or delisted ETF, or a gap in the price history).

The lines may differ from `value_on_1_january` by 0.01 because each is rounded on its own.

A year before your first transaction gives a value of 0 and no lines. Because the value uses the Quoted close, which is never adjusted afterwards, a later distribution or split does not change a past year's value.

## Transactions recorded before Box 3 existed

The estimate includes transactions recorded before Box 3 existed. The app replays them into the estimate when it starts, so a restart is enough; there is nothing to import again.
