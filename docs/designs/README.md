# Designs

The owner's screen designs and design system, kept in the repo so every screen task can compare the running app against them.

## What is where

- `source/<design>/`: the design export, one folder per area (`design-system`, `import`, `login`, `notifications`, `performance`, `shell`, `symbols`, `valuation`, `wallet`, `withdrawal`). Artboards, `tokens.css`, the `ds/` bundle, `canvas.json`, and the notes.
- `source/design-system/`: the design system. `tokens.json` is the source of truth for colours, spacing, radius, shadow, sizes and the type scale (`frontend/src/styles/tokens.test.ts` checks `frontend/src/index.css` against it). `implementation.md` and `components/` hold the notes per component.
- `images/`: one PNG per artboard, named `<design>--<Artboard>.png` (69 images).

## Name

The design files say "ETF Sell Planner". The app keeps the name "Stock Price Projector"; do not rename it on a screen because a design shows the other name.

## Comparing a screen

Run the screenshot script, which starts a throwaway Compose stack with fake data and captures every route and state at 1440px:

```
pnpm --dir frontend run screenshots            # into frontend/screenshots/ (git-ignored)
pnpm --dir frontend run screenshots -- --out /some/dir
```

Then look at the screen next to `images/<design>--<Artboard>.png`. Details: `frontend/scripts/screenshots/README.md`.

## Keeping them current

A design change updates these files (`source/` and `images/`) in the same change as the screen that implements it, so the designs never describe a different app than the code.
