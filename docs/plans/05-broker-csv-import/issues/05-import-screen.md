# 05: Import screen: the five-step stepper

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** the Import screen from the approved D06 design (https://claude.ai/artifact/8fdpoWJNT3f4N8Ye8UyaQy), at the shell's Import entry, with five steps: Upload → Preview → Match → Duplicates → Confirm. It uses only the generated client. The file is read in the browser and sent as `{filename, content}`. The UI holds no business logic: counts, statuses, `can_confirm` and the reasons all come from the API.

**Blocked by:** 04

**Status:** open

- [ ] Upload: a drop zone or file picker that shows the detected format. The unrecognised-format and oversize problems are shown with "Nothing was imported"
- [ ] Preview: count chips (new, duplicate, ignored, unreadable); a rows table (type, date, product, ISIN, quantity, price, amount, fees, status); lists of ignored rows and unreadable rows with line number and reason. Continue is disabled, with the API's reason, while unreadable rows exist
- [ ] Match: each product with its ISIN and state, and a radio choice for an ambiguous one. "Search and add symbol" opens spec 03's search-and-add flow, then offers the added Symbol. A non-EUR product is shown as blocking
- [ ] The Duplicates step lists the skipped rows. The all-duplicates case shows "Nothing new to import"
- [ ] Confirm: the summary from the API, a confirm button, and a success frame with "Go to Wallet". The wallet, holdings and performance queries are invalidated
- [ ] Cancel at any step calls `DELETE /imports/{id}`. The expired-session state offers to start again
- [ ] Component tests (Vitest + Testing Library), with the generated client mocked and synthetic data, for each state in D06's state list
- [ ] Manual (Import page) and `code-area-map.md` updated (doc-writer)
