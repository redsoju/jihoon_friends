import React from "react";
import { Composition } from "remotion";
import defaultStyle from "../../styles/default.json";
import "./fonts";
import { Short } from "./Short";
import type { ShortProps, Style } from "./types";

// Studio 에서 열었을 때 보이는 예시 값. 실제 렌더는 render.py 가 --props 로 넘긴다.
const sample: ShortProps = {
  video: "", // 비워두면 배경색만. remotion/public/ 에 영상을 넣고 경로를 적으면 Studio 에서 미리보기 가능
  sourceWidth: 1080,
  sourceHeight: 1920,
  durationInFrames: 150,
  fps: 30,
  width: 1080,
  height: 1920,
  style: defaultStyle as unknown as Style,
  words: [
    { text: "영상", start: 0.3, end: 0.6 },
    { text: "편집", start: 0.6, end: 0.9 },
    { text: "도구", start: 0.9, end: 1.3 },
    { text: "다섯", start: 1.5, end: 1.8 },
    { text: "가지가", start: 1.8, end: 2.4 },
  ],
  highlights: ["다섯 가지"],
  inserts: [],
  zooms: [],
  hook: null,
  music: null,
  sfx: [],
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Short"
    component={Short}
    defaultProps={sample}
    calculateMetadata={({ props }) => ({
      durationInFrames: props.durationInFrames,
      fps: props.fps,
      width: props.width,
      height: props.height,
    })}
  />
);
