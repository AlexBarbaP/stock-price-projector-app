import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { Toaster } from "@/components/ui/sonner";
import { router as appRouter } from "./router";

export function App({ router = appRouter }: { router?: typeof appRouter }) {
  const { queryClient } = router.options.context;
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} context={{ queryClient }} />
      {/* One toast region for the app (D00 Toast); screens call showToast. */}
      <Toaster />
    </QueryClientProvider>
  );
}
