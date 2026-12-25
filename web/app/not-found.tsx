import Link from "next/link";
import { Hero } from "./sheet";

export default function NotFound() {
  return (
    <Hero title="Nobody picked up here">
      <p>This page does not exist. The link may be old or cut off.</p>
      <Link href="/">Go to the start page</Link>
    </Hero>
  );
}
