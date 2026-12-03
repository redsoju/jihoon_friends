import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { groupWords, markHighlights } from "./captionUtils";
import type { CaptionStyle, Word } from "./types";

type Props = {
  words: Word[];
  highlights: string[];
  style: CaptionStyle;
  /** 현재 프레임에서 자막 중심의 y 좌표 (px) */
  centerY: number;
};

export const Captions: React.FC<Props> = ({ words, highlights, style, centerY }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const t = frame / fps;
  const groups = useMemo(() => groupWords(markHighlights(words, highlights), style), [words, highlights, style]);
  const group = groups.find((g) => t >= g.start && t < g.end);
  if (!group) return null;

  const local = frame - Math.round(group.start * fps);
  const pop = spring({ frame: local, fps, config: { damping: 14, stiffness: 220, mass: 0.6 } });
  const fadeIn = interpolate(local, [0, 4], [0, 1], { extrapolateRight: "clamp" });
  let transform = "";
  let opacity = 1;
  switch (style.animation) {
    case "pop":
      transform = `scale(${interpolate(pop, [0, 1], [0.82, 1])})`;
      opacity = fadeIn;
      break;
    case "slide":
      transform = `translateY(${interpolate(pop, [0, 1], [28, 0])}px)`;
      opacity = fadeIn;
      break;
    case "fade":
      opacity = fadeIn;
      break;
  }

  const gradient =
    style.highlightColors.length > 1
      ? `linear-gradient(180deg, ${style.highlightColors.join(", ")})`
      : null;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: 0,
          width,
          top: centerY,
          transform: "translateY(-50%)",
          display: "flex",
          justifyContent: "center",
          padding: "0 60px",
          boxSizing: "border-box",
        }}
      >
        <div
          style={{
            transform: `${transform} skewX(${style.skewDeg}deg)`,
            opacity,
            fontFamily: style.fontFamily,
            fontWeight: style.fontWeight,
            fontSize: style.fontSize,
            letterSpacing: `${style.letterSpacing}em`,
            lineHeight: 1.15,
            textAlign: "center",
            wordBreak: "keep-all",
            background: style.background ?? undefined,
            padding: style.background ? "10px 26px" : undefined,
            borderRadius: style.background ? 18 : undefined,
          }}
        >
          {group.words.map((w, i) => {
            const active = style.activeWordColor && t >= w.start && t < w.end + 0.05;
            const base: React.CSSProperties = {
              color: style.color,
              WebkitTextStroke: style.strokeWidth ? `${style.strokeWidth}px ${style.strokeColor}` : undefined,
              paintOrder: "stroke fill",
              textShadow: style.shadow,
            };
            if (w.highlight) {
              if (gradient) {
                // 그라디언트 글자는 text-shadow 대신 drop-shadow 로 그림자를 준다
                Object.assign(base, {
                  backgroundImage: gradient,
                  WebkitBackgroundClip: "text",
                  backgroundClip: "text",
                  color: "transparent",
                  textShadow: "none",
                  filter: `drop-shadow(0 5px 10px rgba(0,0,0,0.55))`,
                });
              } else {
                base.color = style.highlightColors[0] ?? style.color;
              }
            } else if (active) {
              base.color = style.activeWordColor!;
            }
            return (
              <span key={i} style={base}>
                {w.text}
                {i < group.words.length - 1 ? " " : ""}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
