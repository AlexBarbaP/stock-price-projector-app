import { getRegistrationStatus } from "@/api/generated";

/** Whether registration is open; `undefined` when the backend cannot say. */
export async function registrationOpen(): Promise<boolean | undefined> {
  try {
    const { data } = await getRegistrationStatus();
    return data?.open;
  } catch {
    return undefined;
  }
}
