"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import {
  ApiError,
  type CallState,
  type Result,
  type Turn,
  getCall,
  messageOf,
  savePasscode,
  savedPasscode,
} from "@/lib/api";

const STATUS_TEXT = {
  waiting: "Waiting for the operator to join",
  in_call: "On the call",
  writing_result: "Writing your result card",
  finished: "Finished",
};

export default function CallPage() {
  const { id } = useParams<{ id: string }>();
  const [passcode, setPasscode] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const [call, setCall] = useState<CallState | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      let next = 1500;
      try {
        const state = await getCall(id, passcode ?? savedPasscode());
        if (stopped) return;
        setCall(state);
        setError(null);
        if (state.status === "finished" || state.link_expired) return;
        if (state.status === "in_call") next = 700;
      } catch (problem) {
        if (stopped) return;
        const failure = problem instanceof ApiError ? problem : new ApiError(0, messageOf(problem));
        setError(failure);
        if (failure.status === 401 || failure.status === 404) return;
        next = 4000;
      }
      timer = setTimeout(poll, next);
    }
    void poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id, passcode]);

  if (error?.status === 401) {
    const unlock = (event: FormEvent) => {
      event.preventDefault();
      savePasscode(typed);
      setPasscode(typed);
    };
    return (
      <form onSubmit={unlock} className="stack">
        <h1>Enter the passcode to see this call</h1>
        <label>
          Passcode
          <input
            required
            type="password"
            autoComplete="off"
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
          />
        </label>
        {passcode !== null && <p role="alert">{error.message}</p>}
        <button>Show the call</button>
      </form>
    );
  }
  if (error?.status === 404) {
    return (
      <Ended title="This call was not found">
        Calls are kept only while the server is running.
      </Ended>
    );
  }
  if (call?.link_expired) {
    return <Ended title="The operator link has expired">Nobody joined within 30 minutes.</Ended>;
  }
  if (call?.result) return <ResultCard result={call.result} />;

  return (
    <div className="stack">
      <h1 aria-live="polite">{call ? STATUS_TEXT[call.status] : "Loading…"}</h1>
      {error && <p role="alert">{error.message} Trying again…</p>}
      {call?.status === "waiting" && <OperatorLink id={id} />}
      {(call?.status === "in_call" || call?.status === "writing_result") && (
        <>
          <p className="lead">
            Each line appears after it is spoken. The result card comes when the call ends.
          </p>
          <div className="card live" role="log" aria-label="Live transcript" tabIndex={0}>
            {call.transcript.length > 0 ? (
              <Transcript turns={call.transcript} />
            ) : (
              <p className="lead">Waiting for the first words…</p>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function Ended({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="stack">
      <h1>{title}</h1>
      <p className="lead">{children}</p>
      <Link href="/">Start again</Link>
    </div>
  );
}

function OperatorLink({ id }: { id: string }) {
  const [copied, setCopied] = useState(false);
  const link = `${window.location.origin}/operator/${id}`;
  return (
    <>
      <p className="lead">
        Send this link to the friend who plays the helpline operator. It works for one call.
      </p>
      <label>
        Operator link
        <input readOnly value={link} onFocus={(event) => event.target.select()} />
      </label>
      <button
        onClick={() =>
          navigator.clipboard.writeText(link).then(
            () => setCopied(true),
            () => setCopied(false),
          )
        }
      >
        {copied ? "Copied" : "Copy the link"}
      </button>
    </>
  );
}

function Transcript({ turns }: { turns: Turn[] }) {
  return (
    <ol className="transcript">
      {turns.map((turn, index) => (
        <li key={index}>
          <strong>{turn.speaker === "agent" ? "Pukaar" : "Operator"}</strong>
          <span lang="hi">{turn.text}</span>
        </li>
      ))}
    </ol>
  );
}

function ResultCard({ result }: { result: Result }) {
  const done = result.status === "Done";
  const date =
    result.follow_up_date &&
    new Date(`${result.follow_up_date}T00:00:00`).toLocaleDateString("en-IN", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  return (
    <div className="stack">
      <article className="card">
        <p className={done ? "status done" : "status needs"}>{result.status}</p>
        <h1>{done ? "Your complaint is registered" : "Please check this call"}</h1>
        {result.reasons.length > 0 && (
          <ul>
            {result.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        )}
        <dl>
          <dt>Complaint number</dt>
          <dd className={result.complaint_number ? "number" : "missing"}>
            {result.complaint_number ?? "Not confirmed"}
          </dd>
          <dt>Follow up on</dt>
          <dd className={date ? undefined : "missing"}>{date || "Not clear"}</dd>
          <dt>Summary</dt>
          <dd>{result.summary}</dd>
        </dl>
        <details open={!done}>
          <summary>Transcript</summary>
          {result.transcript.length === 0 && <p>Nobody spoke on this call.</p>}
          <Transcript turns={result.transcript} />
        </details>
      </article>
      <Link href="/">Make another call</Link>
    </div>
  );
}
