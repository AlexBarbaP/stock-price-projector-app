import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { showToast, Toaster } from "./sonner";

afterEach(() => {
  vi.useRealTimers();
});

describe("Toast", () => {
  it("shows a success toast with its title, detail line and success icon", async () => {
    render(<Toaster />);

    act(() => {
      showToast({ tone: "success", title: "Sale recorded.", description: "Plan updated." });
    });

    const title = await screen.findByText("Sale recorded.");
    const toast = title.closest("[data-sonner-toast]");
    expect(toast).toHaveTextContent("Plan updated.");
    expect(
      toast?.querySelector("[data-tone='success'] svg, svg[data-tone='success']"),
    ).not.toBeNull();
  });

  it("dismisses a success toast after 5 seconds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(<Toaster />);

    act(() => {
      showToast({ tone: "success", title: "Settings saved" });
    });
    // sonner mounts a toast hidden and reveals it on the next frame; wait for that, not just the text.
    await waitFor(() => expect(screen.getByText("Settings saved")).toBeVisible());

    act(() => {
      vi.advanceTimersByTime(4_000);
    });
    expect(screen.getByText("Settings saved")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(2_000);
    });

    await waitFor(() => expect(screen.queryByText("Settings saved")).toBeNull());
  });

  it("keeps an error toast until it is closed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(<Toaster />);

    act(() => {
      showToast({ tone: "error", title: "Could not save", description: "Reference 01HX7" });
    });
    expect(await screen.findByText("Could not save")).toBeVisible();
    act(() => {
      vi.advanceTimersByTime(60_000);
    });
    expect(screen.getByText("Could not save")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /close/i }));

    await waitFor(() => expect(screen.queryByText("Could not save")).toBeNull());
  });
});
