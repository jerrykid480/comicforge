import { rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const root = process.env.COMICFORGE_E2E_ROOT;
const allowedPrefix = join(tmpdir(), "comicforge-e2e-");
if (root?.startsWith(allowedPrefix)) {
  rmSync(root, { recursive: true, force: true });
}
