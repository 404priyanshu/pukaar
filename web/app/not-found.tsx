import Link from "next/link";
import { IconArrowRight } from "./icons";
import { Hero } from "./sheet";

export default function NotFound() {
  return (
    <Hero
      title="Nobody picked up here"
      eyebrow={<span className="status-badge mono">404</span>}
    >
      <div className="not-found-graphic" aria-hidden="true">
        <svg viewBox="0 0 280 56" fill="none">
          <path
            d="M8 28h74c10 0 14-14 22-14s10 28 18 28"
            stroke="#C81D5E"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="122" cy="42" r="3.5" fill="#C81D5E" />
          <path
            d="M132 28h16"
            stroke="#877B8E"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeDasharray="3 5"
          />
          <circle cx="158" cy="28" r="3.5" fill="#0D6E76" />
          <path
            d="M158 28h114"
            stroke="#0D6E76"
            strokeWidth="2.5"
            strokeLinecap="round"
            opacity="0.7"
          />
        </svg>
      </div>
      <p className="hero-lead">
        This page does not exist. The link may be old, expired, or mistyped.
      </p>
      <Link href="/" className="btn-primary">
        <span>Go to the start page</span>
        <IconArrowRight size={16} />
      </Link>
    </Hero>
  );
}
