import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { toast } from "sonner";
import { afterEach, vi } from "vitest";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  // sonner keeps its toasts in a module store; a test's toast must not reach the next test's page.
  toast.dismiss();
});

// Browsers resolve the generated client's same-origin "/api/..." URLs against the page
// origin; Node's Request does not, so give the client the jsdom origin in tests.
import { client } from "@/api/generated/client.gen";

client.setConfig({ baseUrl: window.location.origin });
window.scrollTo = () => {};

// jsdom lacks the layout APIs Radix (Select, Tooltip) and sonner call; these stand-ins do nothing.
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub;
Element.prototype.hasPointerCapture ??= () => false;
Element.prototype.setPointerCapture ??= () => {};
Element.prototype.releasePointerCapture ??= () => {};
Element.prototype.scrollIntoView ??= () => {};
window.matchMedia ??= (query: string) =>
  ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }) as MediaQueryList;
