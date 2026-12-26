"use client";

import { useEffect, useRef } from "react";
import type { Levels } from "@/lib/listen";

/* A pure, mathematically smooth acoustic wire bridging Pukaar (rose, left) and
   the helpline operator (teal, right). Both names render as crisp native DOM
   typography beside the wire so Devanagari glyphs and shirorekha bars stay
   razor-sharp while the wire itself moves with real audio levels. */

const PINK = [200, 29, 94];
const TEAL = [13, 110, 118];
const REST = [212, 203, 214];
const STRANDS = 5;
const ANCHOR_PAD = 14;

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
  last?: "agent" | "operator";
};

const mix = (a: number[], b: number[], t: number) => a.map((v, i) => v + (b[i] - v) * t);
const css = (color: number[], alpha = 1) =>
  `rgb(${color.map(Math.round).join(" ")} / ${alpha.toFixed(3)})`;

/** C² smooth wave displacement between the two anchor dots (u in [0, 1]). */
function wave(u: number, time: number, strand: number, energy: Levels, waves: number) {
  const shift = strand * 0.48;
  // Smooth Hann-style window tapers slope & amplitude gracefully to zero at both ends.
  const clamped = Math.max(0, Math.min(1, u));
  const envelope = Math.sin(Math.PI * clamped) ** 1.35;
  const from = (distance: number, power: number) => {
    const height = Math.exp(-distance * 1.45);
    const phase = distance * waves - time * 7.2 + shift;
    return (
      1.35 *
      power *
      height *
      (Math.sin(phase) * 0.65 + Math.sin(phase * 1.85 + 1.1) * 0.35)
    );
  };
  return envelope * (from(clamped, energy.agent) + from(1 - clamped, energy.operator));
}

/** Draw a polyline as a silky quadratic spline through segment midpoints. */
function traceSmoothPath(pen: CanvasRenderingContext2D, points: { x: number; y: number }[]) {
  if (points.length < 2) return;
  pen.beginPath();
  pen.moveTo(points[0].x, points[0].y);
  for (let i = 1; i < points.length - 1; i++) {
    const mx = (points[i].x + points[i + 1].x) / 2;
    const my = (points[i].y + points[i + 1].y) / 2;
    pen.quadraticCurveTo(points[i].x, points[i].y, mx, my);
  }
  const last = points[points.length - 1];
  pen.lineTo(last.x, last.y);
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

    function measure() {
      const ratio = window.devicePixelRatio || 1;
      const w = Math.max(1, element.clientWidth);
      const h = Math.max(1, element.clientHeight);
      element.width = Math.round(w * ratio);
      element.height = Math.round(h * ratio);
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
        loud.agent = beat < 0.4 || (beat > 0.6 && beat < 1) ? 0.58 : 0;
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
      const height = element.clientHeight;
      if (width <= 0 || height <= 0) return;

      const pad = Math.min(ANCHOR_PAD, width * 0.12);
      const span = Math.max(1, width - pad * 2);
      const centerY = height * 0.5;
      const reach = still.matches ? 0 : Math.max(4, height * 0.42);
      const waves = Math.min(14, Math.max(6, span / 52));

      pen.clearRect(0, 0, width, height);

      const breath = (u: number) =>
        still.matches || !latest.current.live
          ? 0
          : Math.sin(time * 1.45 + u * 4.5) * 0.9 * Math.sin(Math.PI * u);

      const samplePoints = (strand: number) => {
        const pts: { x: number; y: number }[] = [];
        const stepX = 3;
        for (let dx = 0; dx < span; dx += stepX) {
          const u = dx / span;
          const y =
            centerY + wave(u, time, strand, energy, waves) * reach * (1 - strand * 0.12) + breath(u);
          pts.push({ x: pad + dx, y });
        }
        pts.push({ x: pad + span, y: centerY });
        return pts;
      };

      const balance = energy.agent - energy.operator;
      const reachOf = (power: number) => Math.max(colour, Math.min(1, power * 1.65));
      const paint = (alpha: number) => {
        const gradient = pen.createLinearGradient(pad, 0, pad + span, 0);
        const meet = Math.min(0.84, Math.max(0.16, 0.5 + 0.3 * balance));
        gradient.addColorStop(0, css(PINK, alpha));
        gradient.addColorStop(Math.max(0, meet - 0.14), css(mix(REST, PINK, reachOf(energy.agent)), alpha));
        gradient.addColorStop(Math.min(1, meet + 0.14), css(mix(REST, TEAL, reachOf(energy.operator)), alpha));
        gradient.addColorStop(1, css(TEAL, alpha));
        return gradient;
      };

      // Concentric acoustic pulse rings emanating from the speaking anchor dot.
      if (!still.matches) {
        for (const speaker of ["agent", "operator"] as const) {
          const level = energy[speaker];
          if (level < 0.08) continue;
          const cx = speaker === "agent" ? pad : pad + span;
          const color = speaker === "agent" ? PINK : TEAL;
          for (let ring = 0; ring < 2; ring++) {
            const phase = (time * 1.3 + ring * 0.5) % 1;
            const radius = 5 + phase * Math.min(height * 0.42, 16 + level * 14);
            const alpha = (1 - phase) * Math.min(0.32, level * 0.36);
            pen.beginPath();
            pen.arc(cx, centerY, radius, 0, Math.PI * 2);
            pen.strokeStyle = css(color, alpha);
            pen.lineWidth = 1.15;
            pen.stroke();
          }
        }
      }

      pen.lineCap = "round";
      pen.lineJoin = "round";
      const power = Math.min(1, energy.agent + energy.operator);

      // 4 delicate translucent harmonic overtone strands.
      for (let strand = STRANDS - 1; strand > 0; strand--) {
        if (power < 0.02) break;
        traceSmoothPath(pen, samplePoints(strand));
        const alpha = power * (0.42 - strand * 0.08);
        pen.strokeStyle = paint(Math.max(0.04, alpha));
        pen.lineWidth = Math.max(0.9, 1.65 - strand * 0.2);
        pen.stroke();
      }

      // Main smooth acoustic wire.
      traceSmoothPath(pen, samplePoints(0));
      if (power > 0.05 || colour > 0.1) {
        const glowColor =
          energy.operator > energy.agent + 0.06
            ? TEAL
            : energy.agent > energy.operator + 0.06
              ? PINK
              : mix(PINK, TEAL, 0.5);
        pen.shadowColor = css(glowColor, Math.min(0.42, Math.max(power * 0.45, colour * 0.25)));
        pen.shadowBlur = 9;
      }
      pen.strokeStyle = paint(1);
      pen.lineWidth = 2.4;
      pen.stroke();
      pen.shadowColor = "transparent";
      pen.shadowBlur = 0;

      // Crisp terminal anchor dots on left (Pukaar) and right (Helpline).
      pen.beginPath();
      pen.arc(pad, centerY, 3.5, 0, Math.PI * 2);
      pen.fillStyle = css(PINK);
      pen.fill();

      pen.beginPath();
      pen.arc(pad + span, centerY, 3.5, 0, Math.PI * 2);
      pen.fillStyle = css(TEAL);
      pen.fill();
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
    measure();
    draw(performance.now() / 1000);
    resize.observe(element);
    wake.current();

    return () => {
      gone = true;
      resize.disconnect();
      cancelAnimationFrame(frame);
    };
  }, []);

  return <canvas ref={canvas} className="voice-line" aria-hidden="true" />;
}
