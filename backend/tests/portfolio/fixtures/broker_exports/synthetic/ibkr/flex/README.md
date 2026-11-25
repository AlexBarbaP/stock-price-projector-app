# Synthetic IBKR Flex Query CSV samples

Hand-written from IBKR's documented Flex Query CSV layout (spec 05 ticket 08); not an export of a
real account. Every value is fake: the account ID is on the fake-identifier allowlist and the
transaction IDs are made up. A real anonymised sample goes in `../../../ibkr/flex/` (absent for
now) and validates the parser in ticket 09.

- `sample.csv`: BOF, EOS and EOF lines, a Trades section and a Cash Transactions section.
