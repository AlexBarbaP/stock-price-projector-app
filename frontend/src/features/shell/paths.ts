/** Paths of the shell's own pages: shared by the nav registry and the router. */
export type AppPath =
  "/" | "/wallet" | "/withdrawal-plan" | "/import" | "/notifications" | "/settings";

/** Paths served by a placeholder page until their spec ships. */
export type PlaceholderPath = Exclude<AppPath, "/" | "/wallet" | "/settings" | "/notifications">;
