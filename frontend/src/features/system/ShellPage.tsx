import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LogOutButton } from "@/features/auth/LogOutButton";
import { BackendStatus } from "./BackendStatus";

export function ShellPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold">Stock Price Projector</h1>
        {/* Temporary: ticket 04 moves log out into the app shell. */}
        <LogOutButton />
      </div>
      <Card>
        <CardHeader>
          <CardTitle>System status</CardTitle>
          <CardDescription>Reported by the backend API.</CardDescription>
        </CardHeader>
        <CardContent>
          <BackendStatus />
        </CardContent>
      </Card>
    </main>
  );
}
