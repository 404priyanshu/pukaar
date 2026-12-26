"use client";

import { useEffect, useRef, useState, type RefObject } from "react";
import { Pause, Play } from "lucide-react";
import type { Levels } from "@/lib/listen";

export type SoundSource = RefObject<(() => Levels) | undefined>;

function fit(canvas: HTMLCanvasElement) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const scale = Math.min(devicePixelRatio, 2);
  canvas.width = width * scale;
  canvas.height = height * scale;
  const pen = canvas.getContext("2d")!;
  pen.scale(scale, scale);
  return { pen, width, height };
}

// Each side of the paper is one speaker. Ribbons fold as the phase shifts
// across the depth of the surface, with a soft taper toward the editor.
function ribbons(
  { pen, width: w, height: h }: ReturnType<typeof fit>,
  t: number,
  left: number,
  right: number,
  pointer: number,
) {
  pen.clearRect(0, 0, w, h);
  const reach = Math.min(w * 0.48, 850);
  const depth = Math.min(h * 0.17, 145, w * 0.21);
  for (const side of [0, 1]) {
    pen.save();
    pen.translate(side ? w : 0, h * (side ? 0.5 : 0.54));
    if (side) pen.scale(-1, 1);
    const energy = side ? right : left;
    const gradient = pen.createLinearGradient(0, 0, reach, 0);
    gradient.addColorStop(0, "#ff652e");
    gradient.addColorStop(0.27, "#ff7238");
    gradient.addColorStop(0.72, "#ff9f5780");
    gradient.addColorStop(1, "#ffb89200");
    pen.strokeStyle = gradient;
    const phase = t * 0.54 + side * 2.6 + pointer * 0.65;
    const swell = 1 + 0.12 * Math.cos(phase * 1.5) + energy * 0.65;
    for (let i = 0; i < 62; i++) {
      const v = (i - 31) / 31;
      pen.beginPath();
      pen.globalAlpha = (i % 5 === 0 ? 0.34 : 0.19) * (1 - 0.7 * Math.abs(v) ** 3);
      pen.lineWidth = i % 5 === 0 ? 0.85 : 0.7;
      for (let j = 0; j <= 104; j++) {
        const u = j / 104;
        const turn = u * 7 + phase * 0.28 + v * 0.88;
        const bend =
          0.82 * Math.sin(5.7 * u + side * 3.2 - 1.65 + 0.48 * Math.sin(phase) + v * 1.76);
        const twist = 0.4 * Math.sin(turn + 0.9 * Math.sin(phase) + v * 2.6);
        const wave = 0.13 * Math.cos(13 * u - phase + v * 1.8);
        const y = depth * (bend + twist + wave + v * 0.57) * (1 - u * 0.62) * swell;
        pen.lineTo(u * reach, y);
      }
      pen.stroke();
    }
    pen.restore();
  }
}

// A bundle of offset rings. The two voices pull at different edges.
function orb(
  { pen, width }: ReturnType<typeof fit>,
  t: number,
  left: number,
  right: number,
  pointer: number,
) {
  pen.clearRect(0, 0, width, width);
  pen.save();
  pen.translate(width / 2, width / 2);
  const radius = width * (0.365 + 0.014 * Math.sin(t * 1.9) + 0.058 * (left + right));
  pen.rotate(0.28 * Math.sin(t * 0.7) + pointer * 0.3 - 0.47);
  const color = pen.createLinearGradient(-radius, -radius, radius, radius);
  color.addColorStop(0, "#ffb249");
  color.addColorStop(0.36, "#ff7028");
  color.addColorStop(0.66, "#ff3e0a");
  color.addColorStop(1, "#d72e04");
  pen.strokeStyle = color;
  pen.lineWidth = width * 0.012;
  for (let i = 0; i < 48; i++) {
    const p = i / 48;
    const a = p * Math.PI * 2;
    const r = radius * (0.67 + 0.055 * Math.sin(a * 3 + t * 1.6));
    pen.globalAlpha = 0.68 + 0.19 * Math.cos(a + t);
    pen.beginPath();
    pen.ellipse(
      radius * (0.32 + left * 0.1) * Math.cos(a),
      radius * (0.28 + right * 0.1) * Math.sin(a),
      r * (0.82 + 0.17 * Math.sin(t + a * 2)),
      r,
      a + t * 0.26,
      0,
      Math.PI * 2,
    );
    pen.stroke();
  }
  pen.restore();
}

export function Soundscape({ source }: { source: SoundSource }) {
  const field = useRef<HTMLCanvasElement>(null);
  const core = useRef<HTMLCanvasElement>(null);
  const [paused, setPaused] = useState(false);
  const running = useRef(true);
  const resume = useRef<() => void>(() => {});
  useEffect(() => {
    const paper = field.current!,
      sphere = core.current!;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)");
    let bg = fit(paper),
      ball = fit(sphere);
    let frame = 0,
      last = 0,
      clock = 0,
      aim = 0,
      pointer = 0,
      impulse = 0,
      left = 0,
      right = 0;
    const move = (event: PointerEvent) => {
      if (event.pointerType === "mouse") aim = (event.clientX / innerWidth) * 2 - 1;
    };
    const pulse = () => {
      impulse = 0.48;
    };
    function draw(now: number) {
      const delta = Math.min((now - last) / 1000, 0.06);
      if (delta >= 1 / 31 || !last) {
        last = now;
        const level = source.current?.();
        pointer += (aim - pointer) * delta * 4;
        impulse *= Math.exp(-delta * 4);
        left += ((level?.agent ?? 0) + impulse - left) * delta * 9;
        right += ((level?.operator ?? 0) + impulse - right) * delta * 9;
        clock += delta * (1 + (left + right) * 1.3);
        ribbons(bg, clock, left, right, pointer);
        if (ball.width) orb(ball, clock, left, right, pointer);
      }
      if (running.current && !reduce.matches && !document.hidden)
        frame = requestAnimationFrame(draw);
    }
    function restart() {
      cancelAnimationFrame(frame);
      last = 0;
      bg = fit(paper);
      ball = fit(sphere);
      draw(performance.now());
    }
    resume.current = restart;
    const observer = new ResizeObserver(restart);
    observer.observe(paper);
    observer.observe(sphere);
    reduce.addEventListener("change", restart);
    document.addEventListener("visibilitychange", restart);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerdown", pulse);
    window.addEventListener("input", pulse);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      reduce.removeEventListener("change", restart);
      document.removeEventListener("visibilitychange", restart);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerdown", pulse);
      window.removeEventListener("input", pulse);
    };
  }, [source]);

  return (
    <>
      <canvas className="sound-paper" ref={field} aria-hidden />
      <canvas className="sound-core" ref={core} aria-hidden />
      <button
        type="button"
        className="motion-toggle"
        aria-label={paused ? "Resume animation" : "Pause animation"}
        title={paused ? "Resume animation" : "Pause animation"}
        onClick={() => {
          running.current = paused;
          setPaused(!paused);
          if (running.current) resume.current();
        }}
      >
        {paused ? <Play size={14} /> : <Pause size={14} />}
      </button>
    </>
  );
}
