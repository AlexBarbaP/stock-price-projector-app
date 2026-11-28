import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { logOutMutation } from "@/api/generated/@tanstack/react-query.gen";
import { LogOut } from "lucide-react";
import { navRow } from "@/features/shell/navRow";
import { ENDS_SESSION } from "./session";

/** Ends the session, forgets cached data and goes to Login. */
export function LogOutButton() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const logOut = useMutation({
    ...logOutMutation(),
    // An already-expired session answers 401; the single navigation below is enough.
    meta: ENDS_SESSION,
    // Navigate first: clearing the cache under still-mounted pages would refetch them
    // and race a second (expiry) redirect against this one.
    onSettled: async () => {
      await navigate({ to: "/login" });
      queryClient.clear();
    },
  });
  return (
    <button
      type="button"
      className={navRow}
      disabled={logOut.isPending}
      onClick={() => logOut.mutate({})}
    >
      <LogOut aria-hidden="true" />
      Log out
    </button>
  );
}
