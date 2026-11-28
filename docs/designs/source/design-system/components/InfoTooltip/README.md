# InfoTooltip

shadcn `Tooltip` (hover and keyboard focus) on a small info icon button, for short definitions next to a term: hit rate, median error, consensus weights, data age details.

Rules: the trigger is a focusable button with an `aria-label` ("What is hit rate?"); content ≤ 2 short sentences, inverted (`foreground` background, `background` text); never hide required information or actions in a tooltip. Longer explanations go in help text under the section.

Consumer provides: label, content.
