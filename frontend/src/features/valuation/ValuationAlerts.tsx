import type { ProjectionResponse } from "@/api/generated";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { formatInteger } from "@/lib/format";
import { periodLabel, periodText } from "./labels";
import { ValuationSettingsLink } from "./ValuationSummary";

const COUNT_WORDS = ["no", "one", "two", "three", "four"];

/** "A", "A and B", "A, B and C". */
function names(list: string[]): string {
  if (list.length <= 1) return list.join("");
  return `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
}

type Short = { name: string; have: number; need: number; hasTargets: boolean };

/** The models the API warns have too few data points, with the counts it gives. */
function shortModels(p: ProjectionResponse): Short[] {
  return p.models.flatMap((m) =>
    m.warnings
      .filter((w) => w.kind === "too_few_data")
      .slice(0, 1)
      .map((w) => ({ name: m.model_name, have: w.have, need: w.need, hasTargets: !!m.targets })),
  );
}

/** "A and B need 250, C needs 200": the models grouped by the count each needs. */
function needs(short: Short[]): string {
  const byNeed = new Map<number, string[]>();
  for (const s of short) byNeed.set(s.need, [...(byNeed.get(s.need) ?? []), s.name]);
  return [...byNeed.entries()]
    .map(
      ([need, list]) =>
        `${names(list)} ${list.length === 1 ? "needs" : "need"} ${formatInteger(need)}`,
    )
    .join(", ");
}

/**
 * Too-few-data warning inside the controls card (Main l.77-79): a title with the closes the
 * period holds, what each model needs, and "Use {suggested}" when the owner chose another period.
 */
export function FewDataAlert({
  projection: p,
  onUseSuggested,
}: {
  projection: ProjectionResponse;
  onUseSuggested: () => void;
}) {
  const short = shortModels(p);
  if (short.length === 0) return null;
  const period = periodText(p);
  const have = formatInteger(short[0].have);
  const who = short.length === 1 ? short[0].name : `${COUNT_WORDS[short.length]} models`;
  const suggested = periodLabel(p.suggested_period);
  const overridden = p.period_preset !== p.suggested_period;
  const shown = short.every((s) => s.hasTargets)
    ? `${short.length === 1 ? "Its" : "Their"} targets are shown but may be unstable.`
    : "Their results may be missing or unstable.";
  return (
    <Alert
      tone="warning"
      title={`Only ${have} daily closes in ${period}: too few for ${who}`}
      action={
        overridden && (
          <Button variant="link" className="text-small" onClick={onUseSuggested}>
            Use {suggested}
          </Button>
        )
      }
    >
      {needs(short)}. {shown}
      {overridden && ` Choose ${suggested} or longer for a reliable result.`}
    </Alert>
  );
}

/**
 * The default model gave no targets (or no score) and the consensus stands in (Main l.82-84):
 * an info alert naming the model and its reason, with a link to the valuation settings.
 */
export function FallbackAlert({ projection: p }: { projection: ProjectionResponse }) {
  const notices = p.target_source.notices;
  if (notices.length === 0) return null;
  const kinds = new Set(notices.map((n) => n.kind));
  const model = p.models.find((m) => m.model === notices[0].model);
  const name = model?.model_name ?? notices[0].model;
  const targets = kinds.has("targets_from_consensus");
  const score = kinds.has("score_from_consensus");
  const title = targets
    ? "Default model gives no value for this window; showing the consensus instead."
    : "Default model gives no score for this window; showing the consensus score instead.";
  const reason = targets && model?.no_value_reason ? ` ${model.no_value_reason}.` : "";
  const what = targets ? "targets" : "score";
  const below = targets && score ? "Targets and score" : targets ? "Targets" : "The score";
  const verb = targets ? "come" : "comes";
  return (
    <Alert
      tone="info"
      title={title}
      action={<ValuationSettingsLink className="text-small underline" />}
    >
      Your default model, {name}, gives no {what} for this window.{reason} {below} below {verb} from
      the consensus of the other models.
    </Alert>
  );
}
