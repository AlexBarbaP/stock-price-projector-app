# Timeline

Compact vertical list of dated events, newest first: the Withdrawal plan history ("how the plan changed").

Anatomy: short date (`21 nov`) right-aligned in a 64px column, a pip, the sentence. Owner actions (sale recorded, target changed) get a filled `primary` pip; automatic events (prices updated) an outline pip and `muted-foreground` text.

Consumer provides: items `{date, text, kind: 'owner' | 'system'}` from the API; show the latest 5 with "Show all".
