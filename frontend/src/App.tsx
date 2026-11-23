import { useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { createQueryClient } from "@/features/auth/session";
import { router as appRouter } from "./router";

export function App({ router = appRouter }: { router?: typeof appRouter }) {
  const [queryClient] = useState(() => createQueryClient(() => router));
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} context={{ queryClient }} />
    </QueryClientProvider>
  );
}
