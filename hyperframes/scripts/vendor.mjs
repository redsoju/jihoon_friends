// gsap 와 한글 폰트를 assets/ 로 복사한다 (인터넷 CDN 없이도 렌더되도록).
import { copyFileSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
mkdirSync(join(root, "assets/vendor"), { recursive: true });
copyFileSync(join(root, "node_modules/gsap/dist/gsap.min.js"), join(root, "assets/vendor/gsap.min.js"));
mkdirSync(join(root, "assets/fonts"), { recursive: true });
for (const f of readdirSync(join(root, "../assets/fonts"))) {
  if (f.endsWith(".woff2")) copyFileSync(join(root, "../assets/fonts", f), join(root, "assets/fonts", f));
}
console.log("[hyperframes] gsap + fonts → assets/");
