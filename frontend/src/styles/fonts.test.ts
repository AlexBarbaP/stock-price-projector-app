import path from "node:path";
import { build, type Rollup } from "vite";

/** Fonts are self-hosted (@fontsource): the built CSS must reach no external host. */
async function builtAssets() {
  const root = path.resolve(import.meta.dirname, "../..");
  const result = (await build({
    root,
    logLevel: "silent",
    build: { write: false, outDir: path.join(root, "dist-fonts-test") },
  })) as Rollup.RollupOutput | Rollup.RollupOutput[];
  return (Array.isArray(result) ? result : [result]).flatMap((r) => r.output);
}

describe("self-hosted fonts", () => {
  it("builds CSS that loads only bundled font files, never an external host", async () => {
    const assets = await builtAssets();
    const css = assets.find((a) => a.fileName.endsWith(".css"));
    expect(css?.type).toBe("asset");
    const source = String((css as Rollup.OutputAsset).source);

    const urls = [...source.matchAll(/url\(\s*["']?([^)"']+)["']?\s*\)/g)].map((m) => m[1]);
    const fonts = urls.filter((u) => /\.(woff2?|ttf|otf)$/.test(u));
    expect(fonts.length).toBeGreaterThanOrEqual(4);
    for (const url of urls) {
      expect(url, url).not.toMatch(/^(https?:)?\/\//);
      expect(url, url).not.toMatch(/^data:/);
    }
    expect(source).not.toMatch(/@import\s+(url\()?["']?(https?:)?\/\//);

    const bundled = new Set(assets.map((a) => a.fileName));
    for (const font of fonts) expect(bundled.has(font.replace(/^\/+/, "")), font).toBe(true);
    expect(source).toContain("IBM Plex Sans");
    expect(source).toContain("IBM Plex Mono");
    expect(source).not.toMatch(/Inter[,"']/);
  }, 60_000);

  it("references no font host in the HTML", async () => {
    const assets = await builtAssets();
    const html = assets.find((a) => a.fileName === "index.html");
    expect(String((html as Rollup.OutputAsset).source)).not.toMatch(
      /fonts\.(googleapis|gstatic)\.com/,
    );
  }, 60_000);
});
