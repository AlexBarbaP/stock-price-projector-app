# Box 3 rates

The figures the Box 3 estimate uses, one set per year. The API only for now: the Taxation section of Settings arrives in ticket 07-04. Every call needs a logged-in session. Nothing is seeded; you enter the rates yourself.

## Endpoints

- `GET /api/v1/box3/rates` returns `items`, one per year that has rates, ordered by year.
- `PUT /api/v1/box3/rates/{year}` creates the year's rates or replaces them. It returns the saved rates.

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
- Without a fiscal partner the allocation must be 1.
- The year is 2000 or later and at most next year.
- A bad value gets a 422 problem naming the field. Nothing is saved.
