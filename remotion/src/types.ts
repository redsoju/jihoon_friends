// render.py 가 만들어 넘기는 props 의 모양. styles/*.json 의 스키마와 같다.

export type Word = { text: string; start: number; end: number };

export type CaptionStyle = {
  fontFamily: string;
  fontWeight: number;
  fontSize: number; // px (1080 폭 기준)
  color: string;
  highlightColors: string[]; // 강조 단어 그라디언트 (1개면 단색)
  activeWordColor?: string | null; // 지금 말하는 단어 색 (가라오케). null 이면 끔
  strokeColor: string;
  strokeWidth: number;
  shadow: string;
  skewDeg: number; // 기울임 (-8 정도면 광고 영상 같은 이탤릭 느낌)
  letterSpacing: number; // em
  maxWords: number;
  maxChars: number;
  splitY: number; // 분할 화면일 때 자막 세로 위치 (0~1, 보통 패널 경계와 같은 값)
  fullY: number; // 전체 화면일 때 자막 세로 위치 (0~1)
  animation: "pop" | "fade" | "slide" | "none";
  background?: string | null; // 자막 뒤 박스 색 (없으면 null)
};

export type Style = {
  name: string;
  layout: "dynamic" | "full"; // dynamic: 인서트가 있을 때만 위/아래 분할
  panel: {
    height: number; // 분할 시 위 패널 비율 (0~1)
    background: [string, string]; // 위 패널 배경 그라디언트
  };
  speaker: {
    fullZoom: number; // 전체 화면일 때 기본 확대
    splitFocusY: number; // 분할 시 화자 영상 세로 초점 (0=위, 1=아래)
  };
  hook: {
    fontSize: number;
    color: string;
    background: string;
    y: number;
  };
  caption: CaptionStyle;
};

export type Insert = {
  start: number;
  end: number;
  src: string; // public/ 기준 경로
  kind: "video" | "image";
  layout: "split" | "full";
  audio?: boolean;
};

export type Zoom = { start: number; end: number; scale: number };

export type Sfx = { src: string; at: number; volume?: number };

export type ShortProps = {
  video: string;
  sourceWidth: number;
  sourceHeight: number;
  durationInFrames: number;
  fps: number;
  width: number;
  height: number;
  style: Style;
  words: Word[];
  highlights: string[];
  inserts: Insert[];
  zooms: Zoom[];
  hook: { text: string; start: number; end: number } | null;
  music: { src: string; volume: number } | null;
  sfx: Sfx[];
};
