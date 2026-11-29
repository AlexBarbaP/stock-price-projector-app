// A throwaway Compose project for the screenshot run: own project name, volume and ports, the
// offline fake market data provider, a random database password, always torn down.
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

const REPO_ROOT = path.resolve(import.meta.dirname, "../../..");

export function startStack(env = process.env) {
  const webPort = env.SHOTS_WEB_PORT ?? "19480";
  const dir = mkdtempSync(path.join(tmpdir(), "projector-shots-"));
  const backups = path.join(dir, "backups");
  mkdirSync(backups);
  const project = env.SHOTS_PROJECT ?? "projector-shots";
  const envFile = path.join(dir, "shots.env");
  writeFileSync(
    envFile,
    [
      `COMPOSE_PROJECT_NAME=${project}`,
      `DB_VOLUME=${project}-db-data`,
      "DB_NAME=projector_shots",
      "DB_USER=projector",
      `DB_PASSWORD=${randomBytes(12).toString("hex")}`,
      `DB_PORT=${env.SHOTS_DB_PORT ?? "19832"}`,
      "DB_HOST=127.0.0.1",
      `API_PORT=${env.SHOTS_API_PORT ?? "19400"}`,
      `WEB_PORT=${webPort}`,
      `BACKUP_DIR=${backups}`,
      "MARKET_DATA_PROVIDER=fake",
      "MARKETDATA_SCHEDULER_ENABLED=true",
      "",
    ].join("\n"),
  );

  const compose = (...args) =>
    execFileSync("docker", ["compose", "--env-file", envFile, ...args], {
      cwd: REPO_ROOT,
      stdio: "inherit",
    });

  // One SQL statement in the stack's database (fake data only: the notifications seed has no API).
  const sql = (statement) =>
    execFileSync(
      "docker",
      [
        "compose",
        "--env-file",
        envFile,
        "exec",
        "-T",
        "db",
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "projector",
        "-d",
        "projector_shots",
        "-c",
        statement,
      ],
      { cwd: REPO_ROOT, stdio: "inherit" },
    );

  const stop = () => {
    try {
      compose("down", "-v", "--remove-orphans");
    } catch (error) {
      console.error("teardown failed:", String(error).split("\n")[0]);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  };

  try {
    compose("up", "-d", "--build", "--wait");
  } catch (error) {
    stop();
    throw error;
  }
  return { baseUrl: `http://127.0.0.1:${webPort}`, stop, sql };
}
