import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { LucideProvider } from "lucide-react";
import { Toaster } from "@/components/ui/sonner";
import { router as appRouter } from "./router";

export function App({ router = appRouter }: { router?: typeof appRouter }) {
  const { queryClient } = router.options.context;
  return (
    <QueryClientProvider client={queryClient}>
      {/* D00 iconography: 16px, stroke 1.75, everywhere. */}
      <LucideProvider size={16} strokeWidth={1.75}>
        <RouterProvider router={router} context={{ queryClient }} />
      </LucideProvider>
      {/* One toast region for the app (D00 Toast); screens call showToast. */}
      <Toaster />
    </QueryClientProvider>
  );
}
