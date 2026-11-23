/** The `redirect` target if it is a path inside this app, else the start page.
 * Refuses absolute and protocol-relative URLs so a crafted link cannot send the owner away. */
export function safeRedirect(target: unknown): string {
  if (typeof target !== "string") return "/";
  if (!target.startsWith("/") || target.startsWith("//") || target.startsWith("/\\")) return "/";
  return target;
}
