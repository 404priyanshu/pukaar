import Link from "next/link";
import type { CallState, Result, Turn } from "@/lib/api";
import { HINDI, webCode } from "@/lib/languages";
import type { Levels } from "@/lib/listen";
import {
  IconAlertCircle,
  IconArrowRight,
  IconCalendar,
  IconChevronDown,
  IconFileText,
  IconShieldCheck,
} from "../icons";
import { Field, FilledBrief, NumberRow, Sheet } from "../sheet";

const STATUS_TEXT = {
  waiting: "Waiting for the operator to join",
  ringing: "Ringing",
  in_call: "On the call",
  writing_result: "Filling in the result",
  finished: "Finished",
};

function titleOf({ status, result, contact, contacts, is_demo }: CallState): string {
  if (result) return result.status === "Done" ? "Complaint registered" : "Needs you";
  if (status === "ringing") return `Calling ${contact}`;
  if (status === "waiting" && is_demo) return "Connecting";
  if (status === "waiting" && contacts.length > 0) return "Ready to call";
  return STATUS_TEXT[status];
}

/** One call, from waiting to result. The children fill the page until the call starts. */
export function CallView({
  call,
  levels,
  recorded = false,
  controls,
  children,
}: {
  call: CallState;
  levels?: () => Levels;
  recorded?: boolean;
  controls?: React.ReactNode;
  children?: React.ReactNode;
}) {
  const { status, result } = call;
  const lang = call.language === HINDI ? undefined : webCode(call.language);
  const started = status !== "waiting" && status !== "ringing";
  const isSpeaking = status === "in_call";

  return (
    <div className={started ? "call-first" : undefined}>
      <Sheet
        title={recorded && !result ? (started ? "Demo call" : "Ready to play") : titleOf(call)}
        seconds={started ? call.seconds : undefined}
        line={{
          levels,
          live: status === "in_call",
          recorded,
          ringing: status === "ringing",
          agreed: call.number_check.confirmed,
          turns: call.transcript.length,
          last: call.transcript.at(-1)?.speaker,
        }}
      >
        <div className="body">
          <FilledBrief brief={call.brief} lang={lang} />
          {result ? (
            <ResultPart result={result} lang={lang} isDemo={call.is_demo} />
          ) : started ? (
            <div className="part log" role="log" aria-label="Live transcript" tabIndex={0}>
              {call.transcript.length > 0 ? (
                <Transcript turns={call.transcript} lang={lang} live={isSpeaking} />
              ) : (
                <div className="log-empty">
                  <span className="eq-wave" aria-hidden="true">
                    <i />
                    <i />
                    <i />
                  </span>
                  <p>
                    {call.is_demo
                      ? "The two voices are talking. Their words appear here as they finish."
                      : "Waiting for the first words…"}
                  </p>
                </div>
              )}
            </div>
          ) : (
            children
          )}
        </div>
        <NumberRow check={call.number_check} missing={!!result} />
        {controls}
      </Sheet>
    </div>
  );
}

function Transcript({
  turns,
  lang,
  live = false,
}: {
  turns: Turn[];
  lang?: string;
  live?: boolean;
}) {
  return (
    <ol className="transcript">
      {turns.map((turn, index) => {
        const isLast = index === turns.length - 1;
        return (
          <li key={index} className={turn.speaker}>
            <div className="turn-meta">
              <span className="turn-dot" aria-hidden="true" />
              <strong>{turn.speaker === "agent" ? "Pukaar" : "Operator"}</strong>
              {live && isLast && (
                <span className="turn-eq" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
              )}
            </div>
            <div className="turn-bubble">
              <span className="turn-text" lang="hi">
                {turn.text}
              </span>
              {turn.translation && (
                <span className="translation" lang={lang}>
                  {turn.translation}
                </span>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function ResultPart({
  result,
  lang,
  isDemo,
}: {
  result: Result;
  lang?: string;
  isDemo: boolean;
}) {
  const isDone = result.status === "Done";
  const date =
    result.follow_up_date &&
    new Date(`${result.follow_up_date}T00:00:00`).toLocaleDateString(lang ?? "en-IN", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });

  return (
    <div className="part result">
      <div className={`result-banner ${isDone ? "is-done" : "is-alert"}`}>
        <span className="result-banner-icon" aria-hidden="true">
          {isDone ? <IconShieldCheck size={18} /> : <IconAlertCircle size={18} />}
        </span>
        <div>
          <strong>
            {isDone ? "Verified & registered" : "Needs your attention"}
          </strong>
          <p>
            {isDone
              ? "All three checks passed against the live transcript."
              : "Something on this call was unclear or missing."}
          </p>
        </div>
      </div>

      {result.reasons.length > 0 && (
        <div className="result-reasons">
          <span className="label">Please check</span>
          <ul>
            {result.reasons.map((reason) => (
              <li key={reason} lang={lang}>
                {reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="result-grid">
        <Field label="Follow up on" icon={<IconCalendar size={13} />}>
          {date ? (
            <p className="date" lang={lang}>
              {date}
            </p>
          ) : (
            <p className="date-missing red">Not clear</p>
          )}
        </Field>
        <Field label="Summary" icon={<IconFileText size={13} />}>
          <p className="result-summary" lang={lang}>
            {result.summary}
          </p>
        </Field>
      </div>

      <details className="transcript-drawer">
        <summary>
          <span>Read the full call</span>
          <span className="drawer-meta">
            <span className="drawer-count mono">
              {result.transcript.length} {result.transcript.length === 1 ? "line" : "lines"}
            </span>
            <IconChevronDown size={16} className="drawer-chevron" />
          </span>
        </summary>
        <div className="drawer-body">
          {result.transcript.length === 0 ? (
            <p className="muted">Nobody spoke on this call.</p>
          ) : (
            <Transcript turns={result.transcript} lang={lang} />
          )}
        </div>
      </details>

      <div className="result-actions">
        <Link href="/" className="btn-primary result-cta">
          <span>{isDemo ? "Try it with your own complaint" : "Make another call"}</span>
          <IconArrowRight size={17} />
        </Link>
      </div>
    </div>
  );
}
