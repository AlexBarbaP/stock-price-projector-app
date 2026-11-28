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

const stack = startStack();
// An interrupted run must not leave the Compose project and its volume behind.
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    stack.stop();
    process.exit(130);
  });
}
let exitCode = 0;
try {
  const { written, failed } = await capture({ baseUrl: stack.baseUrl, outDir });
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
