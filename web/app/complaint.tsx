"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  type Access,
  type Brief,
  type HindiBrief,
  createCall,
  getAccess,
  messageOf,
  readComplaint,
  saveCallKey,
  savePasscode,
  savedPasscode,
  writeInHindi,
} from "@/lib/api";
import { HINDI, LANGUAGES, webCode } from "@/lib/languages";
import { Hero } from "./sheet";
import {
  ArrowRight,
  ChevronDown,
  Languages,
  KeyRound,
  Dice5,
  LoaderCircle,
  X,
  ShieldCheck,
} from "lucide-react";
import { Channels, type Channel } from "./channels";
import { ChannelPreview } from "./phone";
import { Player } from "./player";
import { Soundscape } from "./soundscape";
import type { Levels } from "@/lib/listen";

const FIELDS: { name: keyof Brief; label: string; long?: boolean }[] = [
  { name: "caller_name", label: "Name" },
  { name: "consumer_number", label: "Consumer number" },
  { name: "address", label: "Address", long: true },
  { name: "problem", label: "Problem", long: true },
];

export function Complaint({ initialChannel = "Web" }: { initialChannel?: Channel }) {
  const router = useRouter();
  const editor = useRef<HTMLTextAreaElement>(null);
  const sound = useRef<() => Levels>(undefined);
  const [channel, setChannel] = useState<Channel>(initialChannel);
  const [language, setLanguage] = useState(HINDI);
  const [complaint, setComplaint] = useState("");
  const [access, setAccess] = useState<Access | null>(null);
  const [passcode, setPasscode] = useState("");
  const [hasPasscode, setHasPasscode] = useState(false);
  const [brief, setBrief] = useState<Brief | null>(null);
  const [hindi, setHindi] = useState<HindiBrief | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    // Without an answer, the page asks for the passcode as usual.
    getAccess().then(
      (state) => {
        setAccess(state);
        if (!state.is_public || !state.calls_left) setPasscode(savedPasscode());
      },
      () => setAccess({ is_public: false, calls_left: 0 }),
    );
  }, []);
  const isOpen = !!access?.is_public && access.calls_left > 0;
  const usedUp = !!access?.is_public && access.calls_left === 0;
  const askPasscode = hasPasscode || (access !== null && !isOpen);

  const selected = LANGUAGES.find(({ code }) => code === language)!;
  const example = selected.example;
  // The page can always show this exact, pre-recorded case. Custom details
  // continue through the server's normal access and brief validation.
  const sampleOnly = !isOpen && !passcode && complaint === example;
  const lang = language === HINDI ? undefined : webCode(language);

  function pickLanguage(code: string) {
    setLanguage(code);
    if (complaint === example) setComplaint(LANGUAGES.find((item) => item.code === code)!.example);
    setError("");
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (problem) {
      setError(messageOf(problem));
      setBusy(false);
    }
  }

  function writeBrief(event: FormEvent) {
    event.preventDefault();
    if (sampleOnly) {
      router.push("/demo");
      return;
    }
    void run(async () => {
      setBrief(await readComplaint(complaint, passcode));
      window.scrollTo(0, 0);
      setBusy(false);
    });
  }

  function goBack() {
    window.scrollTo(0, 0);
    setError("");
    sound.current = undefined;
    setBrief(null);
    setHindi(null);
  }

  function startCall(event: FormEvent) {
    event.preventDefault();
    if (!brief) return;
    void run(async () => {
      if (language !== HINDI && !hindi) {
        setHindi(await writeInHindi(brief, language, passcode));
        setBusy(false);
        return;
      }
      const { id, key } = await createCall(brief, language, hindi?.spoken ?? null, passcode);
      saveCallKey(id, key);
      if (passcode) savePasscode(passcode);
      router.push(`/calls/${id}`);
    });
  }

  if (!brief) {
    return (
      <section className="desk" data-phone={channel !== "Web"} aria-labelledby="question">
        <Soundscape source={sound} />
        {channel === "Web" ? (
          <div className="prompt">
            <h1 id="question">How can I help?</h1>
            <p>Describe your electricity issue in any of 11 languages. I’ll call in Hindi.</p>
          </div>
        ) : (
          <h1 id="question" className="sr-only">
            Interactive billing demo
          </h1>
        )}
        <Channels
          value={channel}
          onChange={(next) => {
            if (next !== channel) sound.current = undefined;
            setChannel(next);
          }}
          disabled={busy}
        />
        {channel !== "Web" ? (
          <ChannelPreview source={sound} channel={channel} key={channel} />
        ) : (
          <form className="composer" onSubmit={writeBrief} aria-busy={busy}>
            <div className="tools">
              <label className="locale">
                <Languages size={16} />
                <span key={language} lang={webCode(language)}>
                  {selected.name}
                </span>
                <ChevronDown size={14} />
                <select
                  aria-label="Your language"
                  disabled={busy}
                  value={language}
                  onChange={(event) => pickLanguage(event.target.value)}
                >
                  {LANGUAGES.map(({ code, name }) => (
                    <option key={code} value={code} lang={webCode(code)}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className="example"
                disabled={busy}
                onClick={() => {
                  setComplaint(complaint ? "" : example);
                  setError("");
                  editor.current?.focus();
                }}
              >
                {complaint ? (
                  <>
                    <X size={15} />
                    Clear
                  </>
                ) : (
                  <>
                    <Dice5 size={16} />
                    Use example
                  </>
                )}
              </button>
            </div>
            <div className="writing" data-example={complaint === example}>
              {!complaint && (
                <div className="hint" key={language} lang={lang} aria-hidden>
                  {example.split(/[.।]/)[0]}…
                </div>
              )}
              <textarea
                aria-label="Your complaint"
                ref={editor}
                required
                minLength={10}
                maxLength={2000}
                rows={4}
                lang={lang}
                disabled={busy}
                value={complaint}
                onChange={(event) => {
                  setComplaint(event.target.value);
                  setError("");
                }}
              />
            </div>
            {usedUp && !sampleOnly && (
              <p>Today’s public calls are used up. Enter a passcode or try the sample below.</p>
            )}
            {error && <p role="alert">{error}</p>}
            <div className="tools submit-row">
              {askPasscode ? (
                <label className="key-entry">
                  <KeyRound size={15} />
                  <input
                    required={!sampleOnly}
                    type="password"
                    autoComplete="off"
                    aria-label="Passcode"
                    placeholder="Passcode"
                    disabled={busy}
                    value={passcode}
                    onChange={(event) => {
                      setPasscode(event.target.value);
                      setError("");
                    }}
                  />
                  {isOpen && (
                    <button
                      type="button"
                      aria-label="Use public access"
                      onClick={() => {
                        setHasPasscode(false);
                        setPasscode("");
                      }}
                    >
                      <X size={14} />
                    </button>
                  )}
                </label>
              ) : (
                <button
                  type="button"
                  className="example"
                  disabled={!access || busy}
                  onClick={() => setHasPasscode(true)}
                >
                  <KeyRound size={15} />
                  Use passcode
                </button>
              )}
              <button className="pill review" disabled={busy || !access}>
                {busy ? (
                  <>
                    Reading…
                    <LoaderCircle size={16} className="spin" />
                  </>
                ) : (
                  <>
                    {sampleOnly ? "View recording" : "Review details"} <ArrowRight size={16} />
                  </>
                )}
              </button>
            </div>
          </form>
        )}
        {channel === "Web" && (
          <Player
            onSound={(meter) => {
              sound.current = meter;
            }}
          />
        )}
        <p className="privacy">
          <ShieldCheck size={14} />
          {channel !== "Web"
            ? "Simulation only. No calls or messages are sent."
            : sampleOnly
              ? "No passcode needed for this recording."
              : "Demo only. Please use made-up details."}
        </p>
      </section>
    );
  }

  const step =
    language === HINDI
      ? { ready: "Set up the call", busy: "Setting up…" }
      : hindi
        ? { ready: "Yes, set up the call", busy: "Setting up…" }
        : { ready: "Check it in Hindi", busy: "Putting it in Hindi…" };
  const missing = FIELDS.filter(({ name }) => !brief[name].trim());
  return (
    <Hero title="Check your details">
      <p>
        Pukaar only uses what is written here. For anything else, it says that it does not know.
      </p>
      <form onSubmit={startCall} className="frame">
        <div className="fields">
          {FIELDS.map(({ name, label, long }) => {
            const field = {
              required: true,
              disabled: busy,
              lang,
              value: brief[name],
              onChange: (event: { target: { value: string } }) => {
                setBrief({ ...brief, [name]: event.target.value });
                setHindi(null);
              },
            };
            return (
              <label key={name} className="field">
                <span className="label">{label}</span>
                {long ? (
                  <textarea
                    rows={2}
                    minLength={5}
                    maxLength={name === "address" ? 200 : 600}
                    {...field}
                  />
                ) : name === "consumer_number" ? (
                  <input
                    inputMode="numeric"
                    pattern="[0-9 \-]{6,20}"
                    title="6 to 15 digits"
                    {...field}
                  />
                ) : (
                  <input minLength={2} maxLength={80} {...field} />
                )}
              </label>
            );
          })}
        </div>
        <div aria-live="polite">
          {hindi && (
            <div className="spoken">
              <h2>Pukaar will tell the operator this</h2>
              <p lang={lang}>{hindi.check.problem}</p>
              <p lang={lang}>
                {hindi.check.caller_name}, {hindi.check.address}
              </p>
              <p className="hindi" lang="hi">
                {hindi.spoken.problem} {hindi.spoken.caller_name}, {hindi.spoken.address}
              </p>
              <p>Not right? Change the words above and check again.</p>
            </div>
          )}
        </div>
        {missing.length > 0 && (
          <p className="red">
            Please fill in: {missing.map(({ label }) => label.toLowerCase()).join(", ")}.
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <div className="action">
          <button type="button" className="quiet" disabled={busy} onClick={goBack}>
            Back
          </button>
          <button disabled={busy}>{busy ? step.busy : step.ready}</button>
        </div>
      </form>
    </Hero>
  );
}
