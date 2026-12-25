import type { Brief, NumberCheck } from "@/lib/api";

const clock = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

function Head({ children }: { children?: React.ReactNode }) {
  return (
    <header className="head">
      <p className="name" lang="hi">
        पुकार
      </p>
      {children}
    </header>
  );
}

/** A page with one headline and, below it, the thing to do. The operator's pages are teal. */
export function Hero({
  title,
  operator = false,
  children,
}: {
  title: string;
  operator?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <div className={operator ? "page for-operator" : "page"}>
      <Head />
      <div className="hero">
        <h1 aria-live="polite">{title}</h1>
        {children}
      </div>
    </div>
  );
}

/** The call page. It keeps the same layout from waiting to result, so nothing jumps. */
export function Sheet({
  title,
  live = false,
  seconds,
  children,
}: {
  title: string;
  live?: boolean;
  seconds?: number;
  children: React.ReactNode;
}) {
  return (
    <div className="page sheet">
      <Head>
        <h1 aria-live="polite" className={live ? "live" : undefined}>
          {title}
        </h1>
        <p className="time" role={live ? "timer" : undefined}>
          {seconds !== undefined && (
            <>
              <span className="sr-only">Call time </span>
              {clock(seconds)}
            </>
          )}
        </p>
      </Head>
      <div className="frame">{children}</div>
    </div>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="field">
      <span className="label">{label}</span>
      {children}
    </div>
  );
}

export function FilledBrief({ brief, lang }: { brief: Brief; lang?: string }) {
  return (
    <div className="side">
      <Field label="Name">
        <p lang={lang}>{brief.caller_name}</p>
      </Field>
      <Field label="Address">
        <p lang={lang}>{brief.address}</p>
      </Field>
      <Field label="Consumer number">
        <p className="digits">{brief.consumer_number}</p>
      </Field>
      <Field label="Problem">
        <p lang={lang}>{brief.problem}</p>
      </Field>
    </div>
  );
}

const STEPS = [
  { key: "said", text: "The operator said it" },
  { key: "read_back", text: "Pukaar read it back" },
  { key: "confirmed", text: "The operator said yes" },
] as const;

/** The number is an outline until the operator says yes. Then it is solid. */
export function NumberRow({ check, missing }: { check: NumberCheck; missing: boolean }) {
  return (
    <div className="number-row">
      <div className={`complaint-number ${check.confirmed ? "confirmed" : ""}`}>
        <span className="label">Complaint number</span>
        {check.number ? (
          <>
            <span className="sr-only">
              {check.number}, {check.confirmed ? "confirmed" : "not confirmed yet"}
            </span>
            <div
              className="tiles"
              aria-hidden
              style={{ "--count": check.number.length } as React.CSSProperties}
            >
              {[...check.number].map((character, i) => (
                <span key={`${i}${character}`} style={{ "--i": i } as React.CSSProperties}>
                  {character}
                </span>
              ))}
            </div>
          </>
        ) : missing ? (
          <p className="no-number red">Not confirmed</p>
        ) : (
          <p className="no-number">Appears when the operator says it</p>
        )}
      </div>
      <ol className="steps">
        {STEPS.map(({ key, text }) => (
          <li key={key} className={check[key] ? "ticked" : undefined}>
            <svg viewBox="0 0 24 24" aria-hidden>
              <circle cx="12" cy="12" r="11" />
              {check[key] && <path d="M7 12.500l3.500 3.500L17 8.800" />}
            </svg>
            <span>
              {text}
              <span className="sr-only">{check[key] ? ": done" : ": not yet"}</span>
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}
