import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";
import { listHoldingsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { recordSaleOf, sheetValues, useRecordSale } from "./useRecordSale";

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

const sale = {
  symbol_id: "sym-1",
  shares: "200.000000",
  limit_price: "98.4000",
  amount: "19680.00",
};

describe("sheetValues", () => {
  it("prefills clean numbers: whole shares, the price and fees at two decimals", () => {
    expect(sheetValues(sale as never)).toMatchObject({
      type: "sell",
      symbol_id: "sym-1",
      quantity: "200",
      price: "98.40",
      fees: "0.00",
    });
  });

  it("keeps the decimals a fractional share count has", () => {
    expect(sheetValues({ ...sale, shares: "12.500000" } as never).quantity).toBe("12.5");
  });
});

describe("recordSaleOf", () => {
  it("names the plan month and carries the sale as suggested", () => {
    expect(recordSaleOf(sale as never, 11)).toEqual({
      month: "November",
      suggestion: { shares: "200.000000", limit_price: "98.4000", amount: "19680.00" },
    });
  });
});

describe("useRecordSale, onRecorded", () => {
  it("tells the page which sale was recorded and whether the plan is still pending", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : new Request(String(input), init);
        if (request.method === "POST") return json({ plan_pending: true }, 201);
        return json({ items: [], next_cursor: null });
      }),
    );
    const queryClient = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
    const onRecorded = vi.fn();
    const { result, unmount } = renderHook(() => useRecordSale({ onRecorded }), { wrapper });
    const body = {
      type: "sell",
      symbol_id: "sym-1",
      trade_date: "2026-11-20",
      quantity: "20",
      price: "98.4000",
      fees: "0",
    };

    await act(() => result.current.submit(body as never));

    expect(onRecorded).toHaveBeenCalledWith({ symbol_id: "sym-1", shares: "20" }, true);
    unmount();
  });
});

describe("useRecordSale, the plan refresh", () => {
  it("asks for no lifetime snapshots, which nothing on the page shows any more", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "setInterval"] });
    const fetched: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : new Request(String(input), init);
        fetched.push(`${request.method} ${new URL(request.url).pathname}`);
        if (request.method === "POST") return json({ plan_pending: false }, 201);
        return json({ items: [], next_cursor: null });
      }),
    );
    const queryClient = new QueryClient();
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

    // The old code looked for the new snapshot once a second for up to ten seconds.
    await act(() => vi.advanceTimersByTimeAsync(12_000));

    expect(fetched.filter((request) => request.includes("lifetime-snapshots"))).toEqual([]);
    expect(fetched).toEqual(["POST /api/v1/withdrawal/sales"]);
    vi.useRealTimers();
    unmount();
  });
});
