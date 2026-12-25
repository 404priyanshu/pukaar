import Link from "next/link";
import type { CallState, Result, Turn } from "@/lib/api";
import { HINDI, webCode } from "@/lib/languages";
import type { Levels } from "@/lib/listen";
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
  children,
}: {
  call: CallState;
  levels?: () => Levels;
  recorded?: boolean;
  children?: React.ReactNode;
}) {
  const { status, result } = call;
  const lang = call.language === HINDI ? undefined : webCode(call.language);
  const started = status !== "waiting" && status !== "ringing";
  return (
    <div className={started ? "call-first" : undefined}>
      <Sheet
        title={recorded && !result ? "Recorded call" : titleOf(call)}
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
                <Transcript turns={call.transcript} lang={lang} />
              ) : (
                <p className="quiet-text">
                  {call.is_demo
                    ? "The two voices are talking. Their words appear here as they finish."
                    : "Waiting for the first words…"}
                </p>
              )}
            </div>
          ) : (
            children
          )}
        </div>
        <NumberRow check={call.number_check} missing={!!result} />
      </Sheet>
    </div>
  );
}

function Transcript({ turns, lang }: { turns: Turn[]; lang?: string }) {
  return (
    <ol className="transcript">
      {turns.map((turn, index) => (
        <li key={index} className={turn.speaker}>
          <strong>{turn.speaker === "agent" ? "Pukaar" : "Operator"}</strong>
          <span>
            <span lang="hi">{turn.text}</span>
            {turn.translation && (
              <span className="translation" lang={lang}>
                {turn.translation}
              </span>
            )}
          </span>
        </li>
      ))}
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
      {result.reasons.length > 0 && (
        <div className="field">
          <span className="label">Please check</span>
          <ul className="red">
            {result.reasons.map((reason) => (
              <li key={reason} lang={lang}>
                {reason}
              </li>
            ))}
          </ul>
        </div>
      )}
      <Field label="Follow up on">
        {date ? <p className="date" lang={lang}>{date}</p> : <p className="red">Not clear</p>}
      </Field>
      <Field label="Summary">
        <p lang={lang}>{result.summary}</p>
      </Field>
      <details>
        <summary>Read the full call</summary>
        {result.transcript.length === 0 && <p>Nobody spoke on this call.</p>}
        <Transcript turns={result.transcript} lang={lang} />
      </details>
      <Link href="/">{isDemo ? "Try it with your own complaint" : "Make another call"}</Link>
    </div>
  );
}
