import React from "react";
import {
  AbsoluteFill,
  Html5Audio,
  Img,
  interpolate,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Captions } from "./Captions";
import type { Insert, ShortProps } from "./types";

const RAMP = 0.22; // 분할 화면 전환 시간(초)

/** 0(전체 화면) ~ 1(위/아래 분할) 사이 진행도. 붙어 있는 인서트는 하나로 이어 본다. */
function splitProgress(t: number, inserts: Insert[]): number {
  const windows: [number, number][] = [];
  for (const ins of [...inserts].filter((i) => i.layout === "split").sort((a, b) => a.start - b.start)) {
    const last = windows[windows.length - 1];
    if (last && ins.start - last[1] < 0.4) last[1] = Math.max(last[1], ins.end);
    else windows.push([ins.start, ins.end]);
  }
  let p = 0;
  for (const [s, e] of windows) {
    const v = Math.min(
      interpolate(t, [s, s + RAMP], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
      interpolate(t, [e - RAMP, e], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
    );
    p = Math.max(p, v);
  }
  return p;
}

const ease = (x: number) => 1 - Math.pow(1 - x, 3);

const Media: React.FC<{ ins: Insert; fit?: "cover" | "contain" }> = ({ ins, fit = "cover" }) => {
  const style: React.CSSProperties = { width: "100%", height: "100%", objectFit: fit };
  return ins.kind === "image" ? (
    <Img src={staticFile(ins.src)} style={style} />
  ) : (
    <OffthreadVideo src={staticFile(ins.src)} style={style} muted={!ins.audio} />
  );
};

export const Short: React.FC<ShortProps> = (props) => {
  const { style, inserts, zooms, words, highlights, hook, music, sfx } = props;
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;

  const progress = style.layout === "full" ? 0 : ease(splitProgress(t, inserts));
  const panelH = Math.round(height * style.panel.height);
  const speakerTop = panelH * progress;

  const punch = zooms.find((z) => t >= z.start && t < z.end)?.scale ?? 1;
  const speakerScale = interpolate(progress, [0, 1], [style.speaker.fullZoom * punch, 1]);
  const focusY = interpolate(progress, [0, 1], [35, style.speaker.splitFocusY * 100]);

  const captionY = interpolate(progress, [0, 1], [style.caption.fullY * height, style.caption.splitY * height]);
  const fullInsert = inserts.find((i) => i.layout === "full" && t >= i.start && t < i.end);

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {/* 화자 영상 (아래쪽) */}
      <div style={{ position: "absolute", left: 0, top: speakerTop, width, height: height - speakerTop, overflow: "hidden" }}>
        {props.video ? (
        <OffthreadVideo
          src={staticFile(props.video)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: `50% ${focusY}%`,
            transform: `scale(${speakerScale})`,
            transformOrigin: `50% ${focusY}%`,
          }}
        />
        ) : (
          <AbsoluteFill style={{ background: "linear-gradient(180deg, #4a4a5a, #1d1d26)" }} />
        )}
      </div>

      {/* 위 패널: 인서트(HyperFrames 카드, B-roll, 이미지) */}
      {progress > 0 && (
        <div
          style={{
            position: "absolute",
            left: 0,
            top: 0,
            width,
            height: panelH,
            transform: `translateY(${-(1 - progress) * panelH}px)`,
            overflow: "hidden",
            background: `linear-gradient(160deg, ${style.panel.background[0]}, ${style.panel.background[1]})`,
            boxShadow: "0 12px 40px rgba(0,0,0,0.45)",
          }}
        >
          {inserts
            .filter((i) => i.layout === "split")
            .map((ins, idx) => (
              <Sequence
                key={idx}
                from={Math.round(ins.start * fps)}
                durationInFrames={Math.max(1, Math.round((ins.end - ins.start) * fps))}
                layout="none"
              >
                <AbsoluteFill>
                  <Media ins={ins} />
                </AbsoluteFill>
              </Sequence>
            ))}
        </div>
      )}

      {/* 전체 화면 인서트 */}
      {inserts
        .filter((i) => i.layout === "full")
        .map((ins, idx) => (
          <Sequence
            key={`f${idx}`}
            from={Math.round(ins.start * fps)}
            durationInFrames={Math.max(1, Math.round((ins.end - ins.start) * fps))}
          >
            <AbsoluteFill
              style={{
                opacity: fullInsert === ins ? interpolate(t, [ins.start, ins.start + 0.12], [0, 1], { extrapolateRight: "clamp" }) : 0,
              }}
            >
              <Media ins={ins} />
            </AbsoluteFill>
          </Sequence>
        ))}

      {/* 훅 문구 (영상 첫 몇 초 상단 제목) */}
      {hook && t >= hook.start && t < hook.end && progress < 0.5 && (
        <AbsoluteFill>
          <div
            style={{
              position: "absolute",
              top: style.hook.y * height,
              left: 60,
              right: 60,
              display: "flex",
              justifyContent: "center",
              opacity: interpolate(t, [hook.start, hook.start + 0.2, hook.end - 0.2, hook.end], [0, 1, 1, 0]),
            }}
          >
            <div
              style={{
                fontFamily: style.caption.fontFamily,
                fontWeight: 800,
                fontSize: style.hook.fontSize,
                color: style.hook.color,
                background: style.hook.background,
                padding: "14px 28px",
                borderRadius: 16,
                textAlign: "center",
                lineHeight: 1.25,
                wordBreak: "keep-all",
                whiteSpace: "pre-line",
              }}
            >
              {hook.text}
            </div>
          </div>
        </AbsoluteFill>
      )}

      <Captions words={words} highlights={highlights} style={style.caption} centerY={captionY} />

      {music && <Html5Audio src={staticFile(music.src)} volume={music.volume} loop />}
      {sfx.map((s, i) => (
        <Sequence key={`s${i}`} from={Math.round(s.at * fps)} layout="none">
          <Html5Audio src={staticFile(s.src)} volume={s.volume ?? 0.6} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
