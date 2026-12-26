"use client";

import Image from "next/image";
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
import {
  IconAlertCircle,
  IconArrowLeft,
  IconArrowRight,
  IconCheck,
  IconChevronDown,
  IconFileText,
  IconGlobe,
  IconHash,
  IconLock,
  IconMapPin,
  IconPlay,
  IconShieldCheck,
  IconSparkles,
  IconUser,
} from "./icons";
import { Hero } from "./sheet";

const FIELDS: {
  name: keyof Brief;
  label: string;
  long?: boolean;
  icon: React.ReactNode;
}[] = [
  { name: "caller_name", label: "Name", icon: <IconUser size={13} /> },
  { name: "consumer_number", label: "Consumer number", icon: <IconHash size={13} /> },
  { name: "address", label: "Address", long: true, icon: <IconMapPin size={13} /> },
  { name: "problem", label: "Problem", long: true, icon: <IconFileText size={13} /> },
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

  const selectedLanguage = LANGUAGES.find(({ code }) => code === language)!;
  const example = selectedLanguage.example;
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
    const headerRight = isOpen ? (
      <span className="availability-pill">
        <span className="dot-live" aria-hidden="true" />
        {access.calls_left} {access.calls_left === 1 ? "call" : "calls"} left today
      </span>
    ) : null;

    return (
      <Hero wide title="Which call have you been putting off?" headerRight={headerRight}>
        <div className="home-grid">
          <div className="home-pitch">
            <div className="eyebrow">
              <span className="dot-live" aria-hidden="true" />
              <span>AI Voice Agent</span>
              <span className="sep">·</span>
              <span>Hindi Helpline</span>
              <span className="sep">·</span>
              <span>11 Languages</span>
            </div>

            <h1 className="hero-title">
              Which call have you been <em>putting off?</em>
            </h1>

            <p className="hero-lead">
              Write what went wrong like a text to a friend. Pukaar speaks to the helpline in
              Hindi, verifies the complaint number three times, and brings back your follow-up
              date.
            </p>

            <div className="demo-card">
              <Image
                src="/images/hero-acoustic.jpg"
                alt=""
                width={640}
                height={360}
                priority
                className="demo-card-art"
              />
              <div className="demo-card-content">
                <div className="demo-card-top">
                  <div className="duo-pill">
                    <span className="duo-agent" lang="hi">पुकार</span>
                    <span className="mini-eq" aria-hidden="true">
                      <i />
                      <i />
                      <i />
                    </span>
                    <span className="duo-operator" lang="hi">हेल्पलाइन</span>
                  </div>
                  <span className="verified-tag">
                    <IconShieldCheck size={13} />
                    Verified 3×
                  </span>
                </div>

                <div className="demo-card-actions">
                  <button
                    type="button"
                    className="btn-primary demo-btn"
                    disabled={busy || access === null}
                    onClick={watchCall}
                  >
                    <IconPlay size={16} />
                    <span>Watch Pukaar make a call</span>
                  </button>
                  <p className="demo-caption">
                    A live call with an AI helpline. Turn your sound on.
                  </p>
                </div>
              </div>
            </div>

            <ol className="proof-strip" aria-label="How it works">
              <li>
                <span className="proof-num mono">01</span>
                <span className="proof-text">Write in any of 11 Indian languages</span>
              </li>
              <li>
                <span className="proof-num mono">02</span>
                <span className="proof-text">Review the exact Hindi script first</span>
              </li>
              <li>
                <span className="proof-num mono">03</span>
                <span className="proof-text">Code-verified number &amp; follow-up date</span>
              </li>
            </ol>
          </div>

          <form onSubmit={writeBrief} className="composer">
            <div className="composer-accent" aria-hidden="true" />
            <div className="composer-head">
              <h2 className="composer-title">Your complaint</h2>
              <label className="language-pill">
                <IconGlobe size={15} className="lang-icon" />
                <span className="sr-only">Your language</span>
                <span className="lang-label" lang={lang}>
                  {selectedLanguage.name}
                </span>
                <IconChevronDown size={14} className="lang-chevron" />
                <select value={language} onChange={(event) => pickLanguage(event.target.value)}>
                  {LANGUAGES.map(({ code, name }) => (
                    <option key={code} value={code} lang={webCode(code)}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="field letter">
              <span className="sr-only">Your complaint</span>
              <textarea
                required
                minLength={10}
                maxLength={2000}
                rows={6}
                lang={lang}
                value={complaint}
                placeholder={example}
                onChange={(event) => setComplaint(event.target.value)}
              />
              <div className="letter-meta">
                {!complaint ? (
                  <button
                    type="button"
                    className="example-pill"
                    onClick={() => setComplaint(example)}
                  >
                    <IconSparkles size={14} />
                    <span>Use made-up example</span>
                  </button>
                ) : (
                  <span className="char-count mono">{complaint.length} / 2000</span>
                )}
              </div>
            </label>

            {usedUp && (
              <div className="banner banner-warn">
                <IconAlertCircle size={16} />
                <span>All of today&apos;s public calls are used. Please try again tomorrow.</span>
              </div>
            )}
            {error && (
              <div className="banner banner-error" role="alert">
                <IconAlertCircle size={16} />
                <span>{error}</span>
              </div>
            )}

            <div className="action">
              {askPasscode ? (
                <label className="passcode">
                  <IconLock size={14} />
                  <span className="sr-only">Passcode</span>
                  <input
                    required
                    type="password"
                    autoComplete="off"
                    placeholder="Passcode"
                    value={passcode}
                    onChange={(event) => setPasscode(event.target.value)}
                  />
                </label>
              ) : (
                <button type="button" className="btn-quiet" onClick={() => setHasPasscode(true)}>
                  <IconLock size={14} />
                  <span>I have a passcode</span>
                </button>
              )}
              <button className="btn-primary" disabled={busy || access === null}>
                {busy ? (
                  <>
                    <span className="spinner" aria-hidden="true" />
                    <span>Reading…</span>
                  </>
                ) : (
                  <>
                    <span>Write the call brief</span>
                    <IconArrowRight size={17} />
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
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
    <Hero
      title="Check the call brief"
      eyebrow={
        <ol className="flow-stepper" aria-label="Setup steps">
          <li className="is-done">
            <span className="flow-dot">
              <IconCheck size={11} />
            </span>
            <span>Write complaint</span>
          </li>
          <li className="is-active">
            <span className="flow-dot">2</span>
            <span>Review brief</span>
          </li>
          <li>
            <span className="flow-dot">3</span>
            <span>Make call</span>
          </li>
        </ol>
      }
    >
      <p className="hero-lead">
        Pukaar only uses what is written here. For anything else, it says that it does not know.
      </p>

      <form onSubmit={startCall} className="frame brief-card">
        <div className="composer-accent" aria-hidden="true" />
        <div className="fields">
          {FIELDS.map(({ name, label, long, icon }) => {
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
                <span className="label">
                  {icon}
                  <span>{label}</span>
                </span>
                {long ? (
                  <textarea
                    rows={2}
                    minLength={5}
                    maxLength={name === "address" ? 200 : 600}
                    {...field}
                  />
                ) : name === "consumer_number" ? (
                  <input
                    className="digits mono"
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
              <div className="spoken-head">
                <h2>Pukaar will tell the operator this</h2>
                <span className="spoken-chip">Spoken in Hindi</span>
              </div>
              <p className="spoken-check" lang={lang}>
                {hindi.check.problem}
              </p>
              <p className="spoken-check muted" lang={lang}>
                {hindi.check.caller_name}, {hindi.check.address}
              </p>
              <div className="spoken-divider" aria-hidden="true" />
              <p className="hindi" lang="hi">
                {hindi.spoken.problem} {hindi.spoken.caller_name}, {hindi.spoken.address}
              </p>
              <p className="spoken-note">Not right? Change the words above and check again.</p>
            </div>
          )}
        </div>

        {missing.length > 0 && (
          <div className="banner banner-error">
            <IconAlertCircle size={16} />
            <span>
              Please fill in: {missing.map(({ label }) => label.toLowerCase()).join(", ")}.
            </span>
          </div>
        )}
        {error && (
          <div className="banner banner-error" role="alert">
            <IconAlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <div className="action">
          <button type="button" className="btn-quiet" disabled={busy} onClick={goBack}>
            <IconArrowLeft size={16} />
            <span>Back</span>
          </button>
          <button className="btn-primary" disabled={busy}>
            {busy ? (
              <>
                <span className="spinner" aria-hidden="true" />
                <span>{step.busy}</span>
              </>
            ) : (
              <>
                <span>{step.ready}</span>
                <IconArrowRight size={17} />
              </>
            )}
          </button>
        </div>
      </form>
    </Hero>
  );
}
