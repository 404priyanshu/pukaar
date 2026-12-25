"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { type Brief, createCall, messageOf, readComplaint, savePasscode } from "@/lib/api";
import { Hero } from "./sheet";

const EXAMPLE =
  "Kal raat 8 baje se ghar mein bijli nahi hai, pados mein aa rahi hai. " +
  "Mera naam Amit Verma hai, consumer number 4021778536, " +
  "address Flat 12, Surya Apartment, Nehru Nagar.";

const FIELDS: { name: keyof Brief; label: string; long?: boolean }[] = [
  { name: "caller_name", label: "Name" },
  { name: "consumer_number", label: "Consumer number" },
  { name: "address", label: "Address", long: true },
  { name: "problem", label: "Problem", long: true },
];

export default function Home() {
  const router = useRouter();
  const [complaint, setComplaint] = useState("");
  const [passcode, setPasscode] = useState("");
  const [brief, setBrief] = useState<Brief | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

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
    void run(async () => {
      setBrief(await readComplaint(complaint, passcode));
      setBusy(false);
    });
  }

  function startCall(event: FormEvent) {
    event.preventDefault();
    if (!brief) return;
    void run(async () => {
      const { id } = await createCall(brief, passcode);
      savePasscode(passcode);
      router.push(`/calls/${id}`);
    });
  }

  if (!brief) {
    return (
      <Hero title="Which call have you been putting off?">
        <p>Write it the way you would text a friend. Pukaar makes the call in Hindi.</p>
        <form onSubmit={writeBrief} className="frame">
          <label className="field letter">
            <span className="sr-only">Your complaint</span>
            <textarea
              required
              minLength={10}
              maxLength={2000}
              rows={5}
              value={complaint}
              placeholder={EXAMPLE}
              onChange={(event) => setComplaint(event.target.value)}
            />
            {!complaint && (
              <button type="button" className="link" onClick={() => setComplaint(EXAMPLE)}>
                Use this made-up example
              </button>
            )}
          </label>
          {error && <p role="alert">{error}</p>}
          <div className="action">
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
            <button disabled={busy}>
              {busy ? "Reading your complaint…" : "Write the call brief"}
            </button>
          </div>
        </form>
      </Hero>
    );
  }

  const missing = FIELDS.filter(({ name }) => !brief[name].trim());
  return (
    <Hero title="Check the call brief">
      <p>Pukaar only uses what is written here. For anything else, it says that it does not know.</p>
      <form onSubmit={startCall} className="frame">
        <div className="fields">
          {FIELDS.map(({ name, label, long }) => {
            const field = {
              required: true,
              value: brief[name],
              onChange: (event: { target: { value: string } }) =>
                setBrief({ ...brief, [name]: event.target.value }),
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
        {missing.length > 0 && (
          <p className="red">
            Please fill in: {missing.map(({ label }) => label.toLowerCase()).join(", ")}.
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <div className="action">
          <button type="button" className="quiet" disabled={busy} onClick={() => setBrief(null)}>
            Back
          </button>
          <button disabled={busy}>{busy ? "Setting up…" : "Set up the call"}</button>
        </div>
      </form>
    </Hero>
  );
}
