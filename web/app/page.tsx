"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { type Brief, createCall, messageOf, readComplaint, savePasscode } from "@/lib/api";

const EXAMPLE =
  "Kal raat 8 baje se ghar mein bijli nahi hai, pados mein aa rahi hai. " +
  "Mera naam Amit Verma hai, consumer number 4021778536, " +
  "address Flat 12, Surya Apartment, Nehru Nagar.";

const FIELDS: { name: keyof Brief; label: string; long?: boolean }[] = [
  { name: "caller_name", label: "Name" },
  { name: "address", label: "Address" },
  { name: "consumer_number", label: "Consumer number" },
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
      <form onSubmit={writeBrief} className="stack">
        <h1>Which call have you been putting off?</h1>
        <p className="lead">
          Write the complaint the way you would text a friend. Pukaar makes the call in Hindi and
          brings back the complaint number.
        </p>
        <label>
          Your complaint
          <textarea
            required
            minLength={10}
            maxLength={2000}
            rows={6}
            value={complaint}
            placeholder={EXAMPLE}
            onChange={(event) => setComplaint(event.target.value)}
          />
        </label>
        <button type="button" className="link" onClick={() => setComplaint(EXAMPLE)}>
          Use the made-up example
        </button>
        <label>
          Passcode
          <input
            required
            type="password"
            autoComplete="off"
            value={passcode}
            onChange={(event) => setPasscode(event.target.value)}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button disabled={busy}>{busy ? "Reading your complaint…" : "Write the call brief"}</button>
      </form>
    );
  }

  const missing = FIELDS.filter(({ name }) => !brief[name].trim());
  return (
    <form onSubmit={startCall} className="stack">
      <h1>Check the call brief</h1>
      <p className="lead">Pukaar will only use what is written here.</p>
      {missing.length > 0 && (
        <p className="note">
          Please fill in: {missing.map(({ label }) => label.toLowerCase()).join(", ")}.
        </p>
      )}
      {FIELDS.map(({ name, label, long }) => {
        const field = {
          required: true,
          value: brief[name],
          onChange: (event: { target: { value: string } }) =>
            setBrief({ ...brief, [name]: event.target.value }),
        };
        return (
          <label key={name}>
            {label}
            {long ? (
              <textarea rows={3} minLength={5} maxLength={600} {...field} />
            ) : name === "consumer_number" ? (
              <input inputMode="numeric" pattern="[0-9 \-]{6,20}" title="6 to 15 digits" {...field} />
            ) : (
              <input minLength={name === "address" ? 5 : 2} maxLength={200} {...field} />
            )}
          </label>
        );
      })}
      {error && <p role="alert">{error}</p>}
      <div className="row">
        <button disabled={busy}>{busy ? "Setting up…" : "Set up the call"}</button>
        <button type="button" className="quiet" disabled={busy} onClick={() => setBrief(null)}>
          Back
        </button>
      </div>
    </form>
  );
}
