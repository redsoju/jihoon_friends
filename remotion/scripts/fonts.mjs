// 저장소의 assets/fonts 를 public/fonts 로 복사한다 (Studio·check 용).
import { copyFileSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
mkdirSync(join(root, "public/fonts"), { recursive: true });
for (const f of readdirSync(join(root, "../assets/fonts"))) {
  if (f.endsWith(".woff2")) copyFileSync(join(root, "../assets/fonts", f), join(root, "public/fonts", f));
}
console.log("[remotion] fonts → public/fonts");
