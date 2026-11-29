import { Link } from "@tanstack/react-router";
import { useId } from "react";
import type { Box3EstimateResponse } from "@/api/generated";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatMoney, formatRate } from "@/lib/format";
import { SETTINGS } from "./box3";

function Rate({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="text-caption text-muted-foreground">{label}</dt>
      <dd
        className={`tnum mt-0.5 text-[20px] leading-7 font-semibold ${value === null ? "text-muted-foreground" : ""}`}
      >
        {value ?? "Not set"}
      </dd>
    </div>
  );
}

/** D07: the rates used for the year, or "Not set" for each when the year has none. */
export function Box3Rates({ data }: { data: Box3EstimateResponse }) {
  const titleId = useId();
  const { rates, year } = data;
  const partner = rates?.fiscal_partner === true;
  return (
    <Card aria-labelledby={titleId}>
      <CardHeader
        actions={
          <Button variant="link" size="sm" asChild>
            <Link {...SETTINGS} className="text-[13px]">
              {rates ? `Edit rates for ${year} in Settings` : `Add rates for ${year} in Settings`}
            </Link>
          </Button>
        }
      >
        <CardTitle id={titleId}>Rates for {year}</CardTitle>
        <CardDescription>Entered by you in Settings, one set per year.</CardDescription>
      </CardHeader>
      <CardContent>
        <dl className="grid grid-cols-3 gap-4">
          <Rate label="Deemed return" value={rates ? formatRate(rates.deemed_return) : null} />
          <Rate
            label={partner ? "Tax-free allowance (each)" : "Tax-free allowance"}
            value={rates ? formatMoney(rates.allowance_per_person) : null}
          />
          <Rate label="Tax rate" value={rates ? formatRate(rates.rate) : null} />
          {rates && partner && (
            // Undrawn (W15): the fiscal partner's two settings, in the same tile style.
            <>
              <Rate label="Fiscal partner" value="Yes" />
              <Rate label="Your allocation" value={formatRate(rates.owners_allocation)} />
            </>
          )}
        </dl>
      </CardContent>
    </Card>
  );
}
