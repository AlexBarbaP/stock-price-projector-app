import {
  Bell,
  CalendarCheck,
  CircleAlert,
  OctagonAlert,
  Tag,
  Target,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

export type KindStyle = {
  /** Used as the icon's test id suffix and accessible label. */
  key: string;
  label: string;
  icon: LucideIcon;
  /** Tailwind classes for the icon tile (.ep-note .kind): act, warn, err or neutral. */
  tone: string;
};

// The tile tones of the design: act (something to do), warn, err and the neutral default.
const act = "bg-target-source-subtle text-primary";
const warn = "bg-status-warning-subtle text-status-warning-text";
const err = "bg-status-error-subtle text-status-error-text";
const neutral = "bg-muted text-muted-foreground";

const kinds: Record<string, KindStyle> = {
  event_dead_lettered: {
    key: "event_dead_lettered",
    label: "Background task failed",
    icon: CircleAlert,
    tone: err,
  },
  unexpected_error: {
    key: "unexpected_error",
    label: "Unexpected error",
    icon: OctagonAlert,
    tone: err,
  },
  price_update_failed: {
    key: "price_update_failed",
    label: "Price update failed",
    icon: TriangleAlert,
    tone: warn,
  },
  provider_unavailable: {
    key: "provider_unavailable",
    label: "Provider unavailable",
    icon: TriangleAlert,
    tone: warn,
  },
  valuation_label_changed: {
    key: "valuation_label_changed",
    label: "Valuation label changed",
    icon: Tag,
    tone: neutral,
  },
  plan_month_started: {
    key: "plan_month_started",
    label: "New plan month",
    icon: CalendarCheck,
    tone: act,
  },
  limit_price_reached: {
    key: "limit_price_reached",
    label: "Limit price reached",
    icon: Target,
    tone: act,
  },
};

const fallback: KindStyle = {
  key: "default",
  label: "Notification",
  icon: Bell,
  tone: neutral,
};

/** Icon and tone of a notification kind; a kind this build does not know gets the default. */
export function kindStyle(kind: string): KindStyle {
  return kinds[kind] ?? fallback;
}
