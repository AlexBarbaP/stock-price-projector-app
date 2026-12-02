import { Link } from "@tanstack/react-router";
import { CalendarDays } from "lucide-react";
import type { NothingToSellReason } from "@/api/generated";
import { EmptyState } from "@/components/EmptyState";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { NOTHING_TO_SELL_TEXT } from "./text";

/** Where the yearly target is set. */
export const SETTINGS_LINK = { to: "/settings", search: { section: "withdrawal" } } as const;

/** Why a month has no sale, in one sentence (the Dashboard plan tile). */
export function NothingToSell({ reason }: { reason: NothingToSellReason }) {
  return (
    <div>
      <p className="font-medium">Nothing to sell this month</p>
      <p className="text-muted-foreground">{NOTHING_TO_SELL_TEXT[reason]}</p>
    </div>
  );
}

/** The empty state of the plan screen when no yearly target is set (this year or next year). */
export function NoTargetState({ title, description }: { title: string; description: string }) {
  return (
    <Card>
      <EmptyState
        icon={CalendarDays}
        title={title}
        description={description}
        actions={
          <Button asChild>
            <Link {...SETTINGS_LINK}>Set yearly target</Link>
          </Button>
        }
        note="Opens Settings › Withdrawal. You can change the target any time."
        className="py-16"
      />
    </Card>
  );
}
