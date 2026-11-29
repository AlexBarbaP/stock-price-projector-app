import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";
import { listHoldingsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { useRecordSale } from "./useRecordSale";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

describe("useRecordSale", () => {
  it("invalidates the holdings query after a recorded sale, so Portfolio value updates", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : new Request(String(input), init);
        if (request.method === "POST") return json({ plan_pending: false }, 201);
        return json({ items: [], next_cursor: null });
      }),
    );
    const queryClient = new QueryClient();
    const key = listHoldingsOptions().queryKey;
    queryClient.setQueryData(key, { rows: [] } as never);
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
    const { result, unmount } = renderHook(() => useRecordSale(), { wrapper });

    await act(() =>
      result.current.submit({
        type: "sell",
        symbol_id: "sym-1",
        trade_date: "2026-11-20",
        quantity: "20",
        price: "98.4000",
        fees: "0",
      } as never),
    );

    expect(queryClient.getQueryState(key)?.isInvalidated).toBe(true);
    unmount();
  });
});
