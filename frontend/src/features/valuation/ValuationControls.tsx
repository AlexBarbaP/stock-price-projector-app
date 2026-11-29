import { useId, useState, type ReactNode } from "react";
import type { PeriodPreset, WindowUnitParam } from "@/api/generated";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { formatDate } from "@/lib/format";
import { parseIntegerInput } from "@/lib/integer";
import { PERIOD_PRESETS, periodLabel, WINDOW_UNITS, windowPhrase } from "./labels";

export type SellWindow = { amount: number; unit: WindowUnitParam };
export type PeriodChoice =
  { kind: "preset"; preset: PeriodPreset } | { kind: "custom"; from: string; to: string };

type PeriodSegment = PeriodPreset | "custom" | "";

const PERIOD_OPTIONS: { value: PeriodSegment; label: string }[] = [
  ...PERIOD_PRESETS,
  { value: "custom", label: "Custom" },
];

export type ValuationControlsProps = {
  window: SellWindow;
  onWindow: (window: SellWindow) => void;
  /** The period the API suggests for the window; null while it loads. */
  suggested: PeriodPreset | null;
  /** The owner's own choice; null means the suggested period applies. */
  choice: PeriodChoice | null;
  onChoice: (choice: PeriodChoice | null) => void;
  /** The end date of the window from the last projection (ISO date); null before the first. */
  windowEnd: string | null;
  /** While recalculating: the period being worked out ("5Y"), for the status line. */
  updatingFor: string | null;
  /** The too-few-data alert, inside the card. */
  alert?: ReactNode;
};

/** The help line under the analysis period: the suggestion, the owner's choice and the way back. */
function PeriodHint({
  window,
  suggested,
  choice,
  onChoice,
}: Pick<ValuationControlsProps, "window" | "suggested" | "choice" | "onChoice">) {
  if (!suggested) return null;
  const chosen =
    choice === null
      ? null
      : choice.kind === "custom"
        ? "custom dates"
        : choice.preset === suggested
          ? null
          : periodLabel(choice.preset);
  const label = periodLabel(suggested);
  return (
    <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
      <span aria-hidden="true" className="size-[5px] shrink-0 rounded-full bg-status-info" />
      <span>
        Suggested for a {windowPhrase(window)} window: {label}
        {chosen && `. You chose ${chosen}.`}
      </span>
      {chosen && (
        <Button variant="link" className="text-xs" onClick={() => onChoice(null)}>
          Use {label}
        </Button>
      )}
    </p>
  );
}

/** D08 controls card: sell window (number, unit, end date) and analysis period (presets, custom). */
export function ValuationControls({
  window,
  onWindow,
  suggested,
  choice,
  onChoice,
  windowEnd,
  updatingFor,
  alert,
}: ValuationControlsProps) {
  const [draft, setDraft] = useState(String(window.amount));
  const [customOpen, setCustomOpen] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [seenChoice, setSeenChoice] = useState(choice);
  const sellId = useId();
  const periodId = useId();

  // Back to the suggested period (a "Use" action, here or in the alert): Custom closes with it.
  if (choice !== seenChoice) {
    setSeenChoice(choice);
    if (choice === null) setCustomOpen(false);
  }
  /** A new sell window asks for its own suggested period, so the custom dates close. */
  const changeWindow = (next: SellWindow) => {
    setCustomOpen(false);
    onWindow(next);
  };

  const setAmount = (value: string) => {
    setDraft(value);
    const amount = parseIntegerInput(value);
    if (amount !== null && amount >= 1) changeWindow({ amount, unit: window.unit });
  };
  const fromAfterTo = from !== "" && to !== "" && dateParts(from) > dateParts(to);
  const pressed: PeriodSegment =
    customOpen || choice?.kind === "custom"
      ? "custom"
      : choice === null
        ? (suggested ?? "")
        : choice.preset;

  return (
    <Card aria-label="Valuation inputs" className="gap-3 px-5 py-4">
      <div className="flex flex-wrap items-start gap-10">
        <div className="flex flex-col gap-1.5">
          <span id={sellId} className="text-sm font-medium">
            Sell within
          </span>
          <div role="group" aria-labelledby={sellId} className="flex items-center gap-2">
            <Input
              inputMode="numeric"
              aria-label="Number of weeks, months or years"
              className="tnum w-[72px] text-right"
              value={draft}
              onChange={(e) => setAmount(e.target.value)}
            />
            <SegmentedControl
              aria-label="Unit"
              options={WINDOW_UNITS}
              value={window.unit}
              onValueChange={(unit) => changeWindow({ amount: window.amount, unit })}
            />
            {windowEnd && (
              <span className="text-small text-muted-foreground">
                ends <b className="tnum font-medium text-foreground">{formatDate(windowEnd)}</b>
              </span>
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            Counted from today. Targets apply to the end date.
          </p>
        </div>

        <div className="flex flex-col gap-1.5">
          <span id={periodId} className="text-sm font-medium">
            Analysis period
          </span>
          <SegmentedControl
            aria-labelledby={periodId}
            options={PERIOD_OPTIONS}
            value={pressed}
            suggested={suggested ?? undefined}
            onValueChange={(value) => {
              if (value === "custom") {
                setCustomOpen(true);
                return;
              }
              if (value === "") return;
              setCustomOpen(false);
              onChoice({ kind: "preset", preset: value });
            }}
          />
          <PeriodHint window={window} suggested={suggested} choice={choice} onChoice={onChoice} />
          {customOpen && (
            <div className="flex items-start gap-2">
              <FormField
                label="From"
                type="date"
                value={from}
                error={fromAfterTo ? "From must be on or before To." : undefined}
                onChange={(e) => setFrom(e.target.value)}
              />
              <FormField
                label="To"
                type="date"
                value={to}
                onChange={(e) => setTo(e.target.value)}
              />
              <Button
                size="sm"
                className="mt-[26px]"
                disabled={from === "" || to === "" || fromAfterTo}
                onClick={() => onChoice({ kind: "custom", from, to })}
              >
                Apply
              </Button>
            </div>
          )}
        </div>

        {updatingFor && (
          <p role="status" className="mt-[26px] ml-auto text-small text-muted-foreground">
            Updating targets, score and accuracy for {updatingFor}…
          </p>
        )}
      </div>
      {alert}
    </Card>
  );
}

/** A date input's value as [year, month, day] numbers: text order is wrong for years past 9999. */
function dateParts(value: string): number {
  const [year = 0, month = 0, day = 0] = value.split("-").map(Number);
  return year * 10_000 + month * 100 + day;
}
