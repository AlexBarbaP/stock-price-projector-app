import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

// Browsers resolve the generated client's same-origin "/api/..." URLs against the page
// origin; Node's Request does not, so give the client the jsdom origin in tests.
import { client } from "@/api/generated/client.gen";

client.setConfig({ baseUrl: window.location.origin });
window.scrollTo = () => {};
