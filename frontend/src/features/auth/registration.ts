import type { QueryClient } from "@tanstack/react-query";
import { getRegistrationStatusOptions } from "@/api/generated/@tanstack/react-query.gen";

/** The registration status (open, password minimum), fetched fresh and kept in the query cache
 * for the Register screen; `undefined` when the backend cannot say. */
export async function registrationStatus(queryClient: QueryClient) {
  try {
    return await queryClient.fetchQuery({ ...getRegistrationStatusOptions(), staleTime: 0 });
  } catch {
    return undefined;
  }
}

/** Whether registration is open; `undefined` when the backend cannot say. */
export async function registrationOpen(queryClient: QueryClient): Promise<boolean | undefined> {
  return (await registrationStatus(queryClient))?.open;
}
