// Writes the fingerprint of the source next to the build. tests/test_bi.py compares the two.
import { createHash } from "node:crypto"
import { readdirSync, readFileSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { join } from "node:path"

const root = fileURLToPath(new URL("..", import.meta.url))
const files = readdirSync(join(root, "src"), { recursive: true, withFileTypes: true })
  .filter((entry) => entry.isFile())
  .map((entry) => join(entry.parentPath, entry.name).slice(root.length))
const all = [...files, "package.json", "vite.config.ts"].filter((name) => !name.includes(".test."))
// Same order as Python's sorted(Path): compare part by part.
all.sort((a, b) => {
  const left = a.split("/"), right = b.split("/")
  for (let i = 0; i < Math.min(left.length, right.length); i++) if (left[i] !== right[i]) return left[i] < right[i] ? -1 : 1
  return left.length - right.length
})
const digest = createHash("sha256")
for (const name of all) digest.update(name + "\0").update(readFileSync(join(root, name)))
writeFileSync(join(root, "../engine/bi_dist/stamp.txt"), digest.digest("hex") + "\n")
