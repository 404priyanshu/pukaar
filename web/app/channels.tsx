"use client";
import { useLayoutEffect, useRef } from "react";
import { Globe, MessageSquare, Phone, PhoneMissed, type LucideProps } from "lucide-react";

export function WhatsApp({ size = 16 }: LucideProps) {
  return (
    <svg
      aria-hidden
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinejoin="round"
    >
      <path d="M3 21l1.4-5A9.3 9.3 0 1 1 8 19.9z" />
      <path
        d="M8 7q-2 1 0 5t7 5q2 0 2-2l-3-1.5-1.2 1Q10 13 9.5 11l1-1L9 7Z"
        fill="currentColor"
        strokeWidth=".6"
      />
    </svg>
  );
}

const channels = [
  { name: "Web", Icon: Globe },
  { name: "Call", Icon: Phone },
  { name: "Missed call", Icon: PhoneMissed },
  { name: "SMS", Icon: MessageSquare },
  { name: "WhatsApp", Icon: WhatsApp },
] as const;
type Channel = (typeof channels)[number]["name"];
export type Entry = Exclude<Channel, "Web">;
export function Channels({
  value,
  onChange,
  disabled,
}: {
  value: Channel;
  onChange: (c: Channel) => void;
  disabled: boolean;
}) {
  const selected = useRef<HTMLSpanElement>(null);
  const before = useRef<DOMRect | null>(null);
  useLayoutEffect(() => {
    const el = selected.current;
    if (!el || !before.current || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const target = el.getBoundingClientRect();
    const x = before.current.left - target.left;
    el.animate(
      [
        { transform: `translateX(${x}px) scaleX(${before.current.width / target.width})` },
        { transform: "none" },
      ],
      { duration: 270, easing: "cubic-bezier(.23,1,.32,1)" },
    );
  }, [value]);
  return (
    <div className="channels" role="group" aria-label="Ways to reach Pukaar">
      {channels.map(({ name, Icon }) => (
        <button
          key={name}
          type="button"
          aria-pressed={name === value}
          disabled={disabled}
          onClick={() => {
            before.current = selected.current?.getBoundingClientRect() ?? null;
            onChange(name);
          }}
        >
          {name === value && <span ref={selected} aria-hidden className="channel-selection" />}
          <Icon size={15} />
          <span>{name}</span>
        </button>
      ))}
    </div>
  );
}

export type { Channel };
