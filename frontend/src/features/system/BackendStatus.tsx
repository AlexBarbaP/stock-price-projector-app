import { useQuery } from "@tanstack/react-query";
import { getSystemStatusOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Badge } from "@/components/ui/badge";

export function BackendStatus() {
  const { data, isPending, isError } = useQuery(getSystemStatusOptions());

  if (isPending) {
    return (
      <p role="status">
        <Badge variant="secondary">Checking backend…</Badge>
      </p>
    );
  }
  if (isError) {
    return (
      <p role="alert">
        <Badge variant="error">Backend unreachable</Badge>
      </p>
    );
  }
  if (data.database === "unavailable") {
    return (
      <p role="status">
        <Badge variant="error">Database unavailable</Badge>
      </p>
    );
  }
  return (
    <p role="status">
      <Badge variant="success">Backend ready</Badge>
    </p>
  );
}
