import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { redirect, type AnyRouter } from "@tanstack/react-router";
import { getSessionOptions } from "@/api/generated/@tanstack/react-query.gen";

/** Pages reachable without a session; every other page requires one. */
const PUBLIC_PATHS = new Set(["/login", "/register"]);

/** Query meta of the guard's own session check: its 401 is handled by the guard. */
const SESSION_CHECK = { sessionCheck: true };

/** Meta of a call that ends the session itself (log out): a 401 there is not an expiry. */
export const ENDS_SESSION = { endsSession: true };

function isUnauthorized(error: unknown): boolean {
  return typeof error === "object" && error !== null && "status" in error && error.status === 401;
}

/** `beforeLoad` of the authenticated layout: no live session sends the visit to Login. */
export async function requireSession(queryClient: QueryClient, href: string): Promise<void> {
  try {
    await queryClient.ensureQueryData({ ...getSessionOptions(), meta: SESSION_CHECK });
  } catch (error) {
    if (!isUnauthorized(error)) throw error;
    throw redirect({ to: "/login", search: { redirect: href, expired: false } });
  }
}

/** The app's query client. A 401 from any call made on an authenticated page means the
 * session ended during use: forget the cached session and go to Login with the notice. */
export function createQueryClient(getRouter: () => AnyRouter): QueryClient {
  const onUnauthorized = (error: unknown, meta: Record<string, unknown> | undefined) => {
    const router = getRouter();
    const { pathname, href } = router.state.location;
    if (
      !isUnauthorized(error) ||
      meta?.sessionCheck ||
      meta?.endsSession ||
      PUBLIC_PATHS.has(pathname)
    )
      return;
    queryClient.removeQueries({ queryKey: getSessionOptions().queryKey });
    void router.navigate({ to: "/login", search: { redirect: href, expired: true } });
  };
  const queryClient: QueryClient = new QueryClient({
    // Local single-user app: fail fast instead of retrying.
    defaultOptions: { queries: { retry: false } },
    queryCache: new QueryCache({ onError: (error, query) => onUnauthorized(error, query.meta) }),
    mutationCache: new MutationCache({
      onError: (error, _variables, _context, mutation) => onUnauthorized(error, mutation.meta),
    }),
  });
  return queryClient;
}
