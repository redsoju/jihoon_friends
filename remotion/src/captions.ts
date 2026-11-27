import type { CaptionStyle, Word } from "./types";

export type CaptionWord = Word & { highlight: boolean };
export type CaptionGroup = { start: number; end: number; words: CaptionWord[] };

const strip = (s: string) => s.replace(/[\s.,!?~…"'“”‘’()\[\]·:;]/g, "").toLowerCase();
const endsSentence = (s: string) => /[.!?…~]$/.test(s.trim());

/** 강조 문구(예: "다섯 가지")가 걸치는 단어들을 표시한다. */
export function markHighlights(words: Word[], highlights: string[]): CaptionWord[] {
  const flags = words.map(() => false);
  const targets = highlights.map(strip).filter(Boolean);
  for (const target of targets) {
    for (let i = 0; i < words.length; i++) {
      let joined = "";
      for (let j = i; j < Math.min(words.length, i + 5); j++) {
        joined += strip(words[j].text);
        if (joined.includes(target)) {
          // i 에서 시작해 j 에서 처음 완성되면 i..j 가 최소 구간
          for (let k = i; k <= j; k++) flags[k] = true;
          break;
        }
        // 첫 단어가 강조 문구의 시작이 아니면 이 위치에서는 볼 필요가 없다
        if (!target.startsWith(joined) && !joined.startsWith(target)) break;
      }
    }
  }
  return words.map((w, i) => ({ ...w, highlight: flags[i] }));
}

/** 단어들을 화면에 한 번에 보일 묶음(2~4단어)으로 나눈다. */
export function groupWords(words: CaptionWord[], style: CaptionStyle): CaptionGroup[] {
  const groups: CaptionGroup[] = [];
  let cur: CaptionWord[] = [];
  const flush = () => {
    if (cur.length) groups.push({ start: cur[0].start, end: cur[cur.length - 1].end, words: cur });
    cur = [];
  };
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    const prev = cur[cur.length - 1];
    const chars = cur.reduce((n, x) => n + x.text.length, 0) + w.text.length;
    if (prev && (w.start - prev.end > 0.25 || cur.length >= style.maxWords || chars > style.maxChars)) flush();
    cur.push(w);
    if (endsSentence(w.text)) flush();
  }
  flush();
  // 묶음 사이 짧은 공백은 앞 묶음을 늘려 깜빡임을 없앤다
  for (let i = 0; i < groups.length - 1; i++) {
    const gap = groups[i + 1].start - groups[i].end;
    if (gap < 0.5) groups[i].end = groups[i + 1].start;
    else groups[i].end += 0.2;
  }
  if (groups.length) groups[groups.length - 1].end += 0.4;
  return groups;
}
