import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

// render.py 가 assets/fonts 를 public/fonts 로 복사해 둔다
const FONTS: [string, string][] = [
  ["500", "fonts/Pretendard-Medium.woff2"],
  ["800", "fonts/Pretendard-ExtraBold.woff2"],
  ["900", "fonts/Pretendard-Black.woff2"],
];

export const fontsReady = Promise.all(
  FONTS.map(([weight, url]) => loadFont({ family: "Pretendard", url: staticFile(url), weight })),
);
