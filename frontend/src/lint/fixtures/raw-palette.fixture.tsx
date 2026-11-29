// Planted violations for the raw-palette rule; one per line, line numbers are asserted.
const noop = (..._args: unknown[]) => undefined;
const state = "x";
noop("bg-red-500");
noop("text-amber-900 font-medium");
noop("hover:border-emerald-300");
noop("sm:bg-black/40");
noop(`bg-sky-500/10 ${state}`);
noop(`${state} text-white`);
noop("border-b-slate-200");
noop("ring-offset-blue-600");
noop("from-label-underpriced/30 to-zinc-50");
noop("bg-[#0f172a]");
noop("#64748b");
noop("#fff");
noop("rgb(15, 23, 32)");
noop("oklch(0.5 0.1 240)");
noop("hsl(210 40% 98%)");
export const Violating = () => (
  <div className="rounded-md bg-gray-100 p-2" style={{ color: "#123456" }} />
);
noop("inset-shadow-red-500");
noop("drop-shadow-sky-600/50");
noop("bg-" + "red-500");
noop("text-amber-" + "900");
noop(`${state} red-500`);
export const NamedColour = () => <div style={{ color: "red", background: "navy" }} />;
noop("text-[13px] font-medium");
noop("hover:text-[14px]");
