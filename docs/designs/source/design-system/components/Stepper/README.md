# Stepper

A horizontal 5-step indicator for the Import flow: **Upload → Preview → Match → Duplicates → Confirm**. Not a shadcn primitive; built from an `<ol>` with Tailwind (no extra library).

States per step: upcoming (outline number), current (2px `primary` ring, semibold, `aria-current="step"`), done (filled `primary` with check; done steps are clickable to go back), blocked (error tones with an x and a short reason badge, e.g. "2 unreadable"). The connector line turns `primary` after done steps.

The step content sits in a Card below; the footer has Back (outline) and Continue (default). When Continue is disabled, an InlineWarning says why (S7: nothing is half-imported).

Consumer provides: steps, current index, per-step state from the import session.
