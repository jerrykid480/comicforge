export default async function globalTeardown() {
  const { rmSync } = await import("node:fs");
  const { tmpdir } = await import("node:os");
  const { join } = await import("node:path");

  const root = process.env.COMICFORGE_E2E_ROOT;
  const allowedPrefix = join(tmpdir(), "comicforge-e2e-");
  if (root?.startsWith(allowedPrefix)) {
    rmSync(root, { recursive: true, force: true });
  }
}
