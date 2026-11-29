// Review aid, not part of `make check`: pnpm --dir frontend run screenshots [-- --out DIR]
// Starts a throwaway Compose stack with fake data, captures every route and state at 1440px into
// a git-ignored folder (frontend/screenshots by default) and tears the stack down.
import path from "node:path";
import { capture } from "./capture.mjs";
import { startStack } from "./stack.mjs";

const outArg = process.argv.indexOf("--out");
const outDir = path.resolve(
  outArg > 0 ? process.argv[outArg + 1] : path.resolve(import.meta.dirname, "../../screenshots"),
);

// An interrupted run must not leave the Compose project and its volume behind. The handlers go in
// before `compose up`: Node runs them as soon as the (blocking) startup returns, so a signal that
// arrived during it still tears the stack down. Exit 130 for SIGINT, 143 for SIGTERM (128 + signal).
let stack;
for (const [signal, code] of [
  ["SIGINT", 130],
  ["SIGTERM", 143],
]) {
  process.on(signal, () => {
    stack?.stop();
    process.exit(code);
  });
}
stack = startStack();
let exitCode = 0;
try {
  const { written, failed } = await capture({ baseUrl: stack.baseUrl, outDir, sql: stack.sql });
  console.log(`wrote ${written.length} screenshots to ${outDir}`);
  if (failed.length > 0) {
    console.error(`could not capture: ${failed.join(", ")}`);
    exitCode = 1;
  }
} catch (error) {
  console.error(error);
  exitCode = 1;
} finally {
  stack.stop();
}
process.exit(exitCode);
