import {
  AlertTriangle,
  Bell,
  CalendarDays,
  CloudOff,
  Target,
  OctagonAlert,
  RefreshCwOff,
  Scale,
  type LucideIcon,
} from "lucide-react";

export type KindStyle = {
  /** Used as the icon's test id suffix and accessible label. */
  key: string;
  label: string;
  icon: LucideIcon;
  /** Tailwind classes for the icon badge. */
  tone: string;
  /** Actionable kinds (something needs the owner's attention) stand out in the list. */
  actionable: boolean;
};

const kinds: Record<string, KindStyle> = {
  event_dead_lettered: {
    key: "event_dead_lettered",
    label: "Background task failed",
    icon: OctagonAlert,
    tone: "bg-destructive/10 text-destructive",
    actionable: true,
  },
  unexpected_error: {
    key: "unexpected_error",
    label: "Unexpected error",
    icon: AlertTriangle,
    tone: "bg-destructive/10 text-destructive",
    actionable: true,
  },
  price_update_failed: {
    key: "price_update_failed",
    label: "Price update failed",
    icon: RefreshCwOff,
    tone: "bg-amber-500/10 text-amber-600",
    actionable: false,
  },
  provider_unavailable: {
    key: "provider_unavailable",
    label: "Provider unavailable",
    icon: CloudOff,
    tone: "bg-amber-500/10 text-amber-600",
    actionable: false,
  },
  valuation_label_changed: {
    key: "valuation_label_changed",
    label: "Valuation label changed",
    icon: Scale,
    tone: "bg-sky-500/10 text-sky-600",
    actionable: false,
  },
  plan_month_started: {
    key: "plan_month_started",
    label: "New plan month",
    icon: CalendarDays,
    tone: "bg-sky-500/10 text-sky-600",
    actionable: false,
  },
  limit_price_reached: {
    key: "limit_price_reached",
    label: "Limit price reached",
    icon: Target,
    tone: "bg-emerald-500/10 text-emerald-600",
    actionable: true,
  },
};

const fallback: KindStyle = {
  key: "default",
  label: "Notification",
  icon: Bell,
  tone: "bg-muted text-muted-foreground",
  actionable: false,
};

/** Icon and tone of a notification kind; a kind this build does not know gets the default. */
export function kindStyle(kind: string): KindStyle {
  return kinds[kind] ?? fallback;
}
