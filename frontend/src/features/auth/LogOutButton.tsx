import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { logOutMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";

/** Ends the session, forgets cached data and goes to Login. */
export function LogOutButton() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const logOut = useMutation({
    ...logOutMutation(),
    onSettled: () => {
      queryClient.clear();
      return navigate({ to: "/login" });
    },
  });
  return (
    <Button variant="outline" disabled={logOut.isPending} onClick={() => logOut.mutate({})}>
      Log out
    </Button>
  );
}
