import { useQuery } from "@tanstack/react-query";
import { getUnreadNotificationCountOptions } from "@/api/generated/@tanstack/react-query.gen";

/**
 * The one query for the unread count, shared by the nav badge, the Dashboard tile and the
 * Notifications screen (same key, so one cache entry). Refetches on window focus and every
 * 60 seconds; mark-read mutations invalidate its key.
 */
export const unreadCountOptions = {
  ...getUnreadNotificationCountOptions(),
  refetchOnWindowFocus: true,
  refetchInterval: 60_000,
};

export function useUnreadCount() {
  return useQuery(unreadCountOptions);
}
