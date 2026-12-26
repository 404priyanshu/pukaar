"use client";

import { useEffect, useRef } from "react";
import type { Levels, Speaker } from "@/lib/listen";

/* Hindi letters hang from a line on top, the shirorekha. Here that line is also the phone line
   between the two voices. It moves with the voice that is speaking, away from the speaker, and
   the letters move with it. */

// Each part keeps its vowel signs, so the letters can move one by one.
const NAMES: Record<Speaker, string[]> = {
  agent: ["पु", "का", "र"],
  operator: ["हे", "ल्प", "ला", "इ", "न"],
};
const RED = [228, 56, 20];
const INK = [32, 32, 30];
const REST = [196, 194, 186];
const STRANDS = 13;

export type LineState = {
  /** The real loudness of each voice. Without it, the line is plucked by each new sentence. */
  levels?: () => Levels;
  live: boolean;
  /** A recording moves the line too, but it has no red "live" dot. */
  recorded?: boolean;
  ringing: boolean;
  /** Both voices agreed on the number, so the whole line has colour. */
  agreed: boolean;
  turns: number;
  last?: Speaker;
};

const mix = (a: number[], b: number[], t: number) => a.map((v, i) => v + (b[i] - v) * t);
const css = (color: number[], alpha = 1) =>
  `rgb(${color.map(Math.round).join(" ")} / ${alpha.toFixed(3)})`;

/** Where the font draws its top line: how far above the baseline, and how thick. */
function findHeadline(font: string, size: number) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size * 2;
  const pen = canvas.getContext("2d", { willReadFrequently: true })!;
  pen.font = font;
  pen.fillText("र", size / 2, size * 1.4);
  const width = pen.measureText("र").width;
  const { data } = pen.getImageData(0, 0, canvas.width, canvas.height);
  const rows: number[] = [];
  for (let y = 0; y < canvas.height; y++) {
    let filled = 0;
    for (let x = 0; x < canvas.width; x++)
      filled += data[(y * canvas.width + x) * 4 + 3] > 127 ? 1 : 0;
    if (filled > width * 0.8) rows.push(y);
  }
  if (!rows.length) return { above: size * 0.62, thick: size * 0.12 };
  return { above: size * 1.4 - (rows[0] + rows[rows.length - 1] + 1) / 2, thick: rows.length };
}

/** How far the line moves between the names. `u` is 0 where Pukaar's name ends and 1 where the
    operator's begins. Outside that, the names only sway. */
function wave(u: number, time: number, strand: number, energy: Levels, waves: number) {
  const shift = strand * 0.245;
  // The names hold the line, as hands hold a string.
  const inside = Math.max(0, Math.min(u, 1 - u));
  const free = 0.05 + 0.95 * Math.min(1, inside * 7) ** 1.4;
  const from = (distance: number, power: number) => {
    // Highest near the speaker, then fading on the way to the listener.
    const height = Math.exp(-Math.max(0, distance) * 1.5);
    const phase = distance * waves - time * 8 + shift;
    return 1.7 * power * height * (Math.sin(phase) * 0.66 + Math.sin(phase * 1.83 + 1.1) * 0.34);
  };
  const moved = free * (from(u, energy.agent) + from(1 - u, energy.operator));
  // Less room below, because the state of the call is written there.
  return moved > 0 ? moved * 0.5 : moved;
}

export function VoiceLine({ state }: { state: LineState }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const latest = useRef(state);
  const wake = useRef(() => {});

  useEffect(() => {
    latest.current = state;
    wake.current();
  });

  useEffect(() => {
    const element = canvas.current!;
    const pen = element.getContext("2d")!;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    const energy: Levels = { agent: 0, operator: 0 };
    let turns = latest.current.turns;
    let colour = latest.current.agreed ? 1 : 0;
    let frame = 0;
    let before = 0;
    let gone = false;
    let look = { font: "", size: 0, above: 0, thick: 0 };

    function measure() {
      const style = getComputedStyle(element);
      const size = parseFloat(style.fontSize);
      const font = `700 ${size}px ${style.fontFamily}`;
      if (font !== look.font) look = { font, size, ...findHeadline(font, size) };
      const ratio = window.devicePixelRatio || 1;
      element.width = element.clientWidth * ratio;
      element.height = element.clientHeight * ratio;
      pen.setTransform(ratio, 0, 0, ratio, 0, 0);
    }

    function step(now: number) {
      const { levels, live, ringing, agreed, last } = latest.current;
      const seconds = Math.min(0.05, (now - before) / 1000);
      before = now;
      if (latest.current.turns > turns && !levels && last) energy[last] = 1;
      turns = latest.current.turns;
      const loud = live && levels ? levels() : { agent: 0, operator: 0 };
      if (ringing) {
        // An Indian ring: two short bursts, then a pause.
        const beat = (now / 1000) % 3;
        loud.agent = beat < 0.4 || (beat > 0.6 && beat < 1) ? 0.55 : 0;
      }
      for (const speaker of ["agent", "operator"] as const) {
        const target = loud[speaker];
        const speed = target > energy[speaker] ? 16 : levels || ringing ? 6 : 1.8;
        energy[speaker] += (target - energy[speaker]) * Math.min(1, seconds * speed);
      }
      colour += ((agreed ? 1 : 0) - colour) * Math.min(1, seconds * 3);
      draw(now / 1000);
      const moving = live || ringing || energy.agent + energy.operator > 0.01;
      const settling = Math.abs((agreed ? 1 : 0) - colour) > 0.01;
      frame = moving || settling ? requestAnimationFrame(step) : 0;
    }

    function draw(time: number) {
      const width = element.clientWidth;
      const { size, above, thick, font } = look;
      const y = element.clientHeight * 0.5;
      const reach = still.matches ? 0 : y - thick;

      pen.clearRect(0, 0, width, element.clientHeight);
      pen.font = font;
      const names = {
        agent: NAMES.agent.map((part) => pen.measureText(part).width),
        operator: NAMES.operator.map((part) => pen.measureText(part).width),
      };
      const total = (widths: number[]) => widths.reduce((sum, value) => sum + value, 0);
      const begin = total(names.agent);
      const between = Math.max(1, width - begin - total(names.operator));
      // On a narrow screen there is room for fewer waves.
      const waves = Math.min(17, Math.max(7, between / 45));
      const breath = (u: number) =>
        still.matches || !latest.current.live ? 0 : Math.sin(time * 1.4 + u * 5) * 1.1;
      const at = (x: number, strand = 0) => {
        const u = (x - begin) / between;
        return y + wave(u, time, strand, energy, waves) * reach * (1 - strand * 0.04) + breath(u);
      };

      // The colour comes from the side of the speaker and runs towards the listener.
      const balance = energy.agent - energy.operator;
      const reachOf = (power: number) => Math.max(colour, Math.min(1, power * 1.6));
      const paint = (alpha: number) => {
        const gradient = pen.createLinearGradient(0, 0, width, 0);
        const meet = 0.5 + 0.3 * balance;
        gradient.addColorStop(0, css(RED, alpha));
        gradient.addColorStop(total(names.agent) / width, css(RED, alpha));
        gradient.addColorStop(meet - 0.12, css(mix(REST, RED, reachOf(energy.agent)), alpha));
        gradient.addColorStop(meet + 0.12, css(mix(REST, INK, reachOf(energy.operator)), alpha));
        gradient.addColorStop(1 - total(names.operator) / width, css(INK, alpha));
        gradient.addColorStop(1, css(INK, alpha));
        return gradient;
      };

      pen.lineCap = "round";
      pen.lineJoin = "round";
      const power = Math.min(1, energy.agent + energy.operator);
      for (let strand = STRANDS - 1; strand > 0; strand--) {
        if (power < 0.02) break;
        pen.beginPath();
        for (let x = 0; x <= width; x += 4) pen.lineTo(x, at(x, strand));
        pen.strokeStyle = paint(Math.sqrt(power) * (0.51 - strand * 0.026));
        pen.lineWidth = 1;
        pen.stroke();
      }

      // The main line is as thick as the font's own line at the names, and thinner between them.
      pen.beginPath();
      const middle = thick * 0.42;
      const thickness = (x: number) => {
        const left = x - total(names.agent);
        const right = width - total(names.operator) - x;
        const away = Math.max(0, Math.min(left, right) / (size * 1.6));
        return middle + (thick - middle) * Math.max(0, 1 - away) ** 2;
      };
      for (let x = 0; x <= width; x += 3) pen.lineTo(x, at(x) - thickness(x) / 2);
      for (let x = width; x >= 0; x -= 3) pen.lineTo(x, at(x) + thickness(x) / 2);
      pen.closePath();
      pen.fillStyle = paint(1);
      pen.fill();

      for (const speaker of ["agent", "operator"] as const) {
        let x = speaker === "agent" ? 0 : width - total(names.operator);
        pen.fillStyle = css(speaker === "agent" ? RED : INK);
        NAMES[speaker].forEach((part, i) => {
          pen.fillText(part, x, at(x + names[speaker][i] / 2) + above);
          x += names[speaker][i];
        });
      }
    }

    wake.current = () => {
      if (!frame && !gone) {
        before = performance.now();
        frame = requestAnimationFrame(step);
      }
    };
    const resize = new ResizeObserver(() => {
      measure();
      draw(performance.now() / 1000);
    });
    // The letters are only right after their font has loaded.
    document.fonts.load(`700 40px ${getComputedStyle(element).fontFamily}`, "पुकार").finally(() => {
      if (gone) return;
      resize.observe(element);
      wake.current();
    });
    return () => {
      gone = true;
      resize.disconnect();
      cancelAnimationFrame(frame);
    };
  }, []);

  return <canvas ref={canvas} className="voice-line" aria-hidden />;
}
