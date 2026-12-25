"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import {
  type Access,
  type Brief,
  type HindiBrief,
  createCall,
  createDemo,
  getAccess,
  messageOf,
  readComplaint,
  saveCallKey,
  savePasscode,
  writeInHindi,
} from "@/lib/api";
import { HINDI, LANGUAGES, webCode } from "@/lib/languages";
import { allowSound } from "@/lib/listen";
import { Hero } from "./sheet";

const FIELDS: { name: keyof Brief; label: string; long?: boolean }[] = [
  { name: "caller_name", label: "Name" },
  { name: "consumer_number", label: "Consumer number" },
  { name: "address", label: "Address", long: true },
  { name: "problem", label: "Problem", long: true },
];

export default function Home() {
  const router = useRouter();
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
    getAccess().then(setAccess, () => setAccess({ is_public: false, calls_left: 0 }));
  }, []);
  const isOpen = !!access?.is_public && access.calls_left > 0;
  const usedUp = !!access?.is_public && access.calls_left === 0;
  const askPasscode = hasPasscode || (access !== null && !isOpen);

  const example = LANGUAGES.find(({ code }) => code === language)!.example;
  const lang = language === HINDI ? undefined : webCode(language);

  function pickLanguage(code: string) {
    setLanguage(code);
    if (complaint === example) setComplaint("");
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

  async function watchCall() {
    allowSound();
    setBusy(true);
    try {
      const { id, key } = await createDemo(passcode);
      saveCallKey(id, key);
      router.push(`/calls/${id}`);
    } catch {
      // Too many live calls for today, or no server. The recorded call always works.
      router.push("/demo");
    }
  }

  function writeBrief(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      setBrief(await readComplaint(complaint, passcode));
      setBusy(false);
    });
  }

  function goBack() {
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
      <Hero title="Which call have you been putting off?">
        <p>Write it in your language, like a text to a friend. Pukaar makes the call in Hindi.</p>
        <div className="watch">
          <button type="button" disabled={busy || access === null} onClick={watchCall}>
            Watch Pukaar make a call
          </button>
          <p>A live call with an AI helpline. Turn your sound on.</p>
        </div>
        <form onSubmit={writeBrief} className="frame">
          <label className="language">
            Your language
            <select value={language} onChange={(event) => pickLanguage(event.target.value)}>
              {LANGUAGES.map(({ code, name }) => (
                <option key={code} value={code} lang={webCode(code)}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label className="field letter">
            <span className="sr-only">Your complaint</span>
            <textarea
              required
              minLength={10}
              maxLength={2000}
              rows={5}
              lang={lang}
              value={complaint}
              placeholder={example}
              onChange={(event) => setComplaint(event.target.value)}
            />
            {!complaint && (
              <button type="button" className="link" onClick={() => setComplaint(example)}>
                Use this made-up example
              </button>
            )}
          </label>
          {usedUp && (
            <p>All of today&apos;s public calls are used. Please try again tomorrow.</p>
          )}
          {error && <p role="alert">{error}</p>}
          <div className="action">
            {askPasscode ? (
              <label className="passcode">
                Passcode
                <input
                  required
                  type="password"
                  autoComplete="off"
                  value={passcode}
                  onChange={(event) => setPasscode(event.target.value)}
                />
              </label>
            ) : (
              <button type="button" className="quiet" onClick={() => setHasPasscode(true)}>
                I have a passcode
              </button>
            )}
            <button disabled={busy || access === null}>
              {busy ? "Reading your complaint…" : "Write the call brief"}
            </button>
          </div>
        </form>
      </Hero>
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
    <Hero title="Check the call brief">
      <p>Pukaar only uses what is written here. For anything else, it says that it does not know.</p>
      <form onSubmit={startCall} className="frame">
        <div className="fields">
          {FIELDS.map(({ name, label, long }) => {
            const field = {
              required: true,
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
          <button disabled={busy}>
            {busy ? step.busy : step.ready}
          </button>
        </div>
      </form>
    </Hero>
  );
}
