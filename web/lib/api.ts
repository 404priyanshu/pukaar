export type Brief = {
  caller_name: string;
  address: string;
  consumer_number: string;
  problem: string;
};

export type CallStatus = "waiting" | "ringing" | "in_call" | "writing_result" | "finished";

export type Turn = {
  speaker: "agent" | "operator";
  text: string;
  translation: string | null;
};

/** What the agent will say, and the same words translated back for the user to check. */
export type HindiBrief = { spoken: Brief; check: Brief };

export type Result = {
  status: "Done" | "Needs you";
  reasons: string[];
  complaint_number: string | null;
  follow_up_date: string | null;
  summary: string;
  transcript: Turn[];
};

export type NumberCheck = {
  number: string | null;
  said: boolean;
  read_back: boolean;
  confirmed: boolean;
};

export type CallState = {
  status: CallStatus;
  link_expired: boolean;
  seconds: number;
  language: string;
  brief: Brief;
  transcript: Turn[];
  number_check: NumberCheck;
  result: Result | null;
  /** Who Pukaar may phone for this call. Empty when it cannot call real phones. */
  contacts: string[];
  contact: string | null;
  phone_problem: string | null;
  /** An AI plays the operator, and the page can play the sound of the call. */
  is_demo: boolean;
};

/** Whether people without the passcode can set up calls, and how many are left today. */
export type Access = { is_public: boolean; calls_left: number };

export type OperatorState = {
  status: CallStatus;
  link_expired: boolean;
  cut_short: boolean;
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(
  path: string,
  passcode?: string,
  body?: unknown,
  callKey?: string,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: body === undefined ? "GET" : "POST",
      cache: "no-store",
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(passcode ? { "X-Passcode": encodeURIComponent(passcode) } : {}),
        ...(callKey ? { "X-Call-Key": callKey } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Could not reach the server.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : null;
    throw new ApiError(
      response.status,
      detail ??
        (response.status === 422
          ? "Please check the details and try again."
          : "Something went wrong. Is the server running?"),
    );
  }
  return data as T;
}

export const getAccess = () => request<Access>("/access");

export const readComplaint = (text: string, passcode: string) =>
  request<Brief>("/briefs", passcode, { text });

export const writeInHindi = (brief: Brief, language: string, passcode: string) =>
  request<HindiBrief>("/briefs/hindi", passcode, { brief, language });

export const createCall = (
  brief: Brief,
  language: string,
  spoken: Brief | null,
  passcode: string,
) => request<{ id: string; key: string }>("/calls", passcode, { brief, language, spoken });

/** A call that an AI operator answers. It starts when the call page listens. */
export const createDemo = (passcode: string) =>
  request<{ id: string; key: string }>("/demo", passcode, {});

export const getCall = (id: string, passcode: string) =>
  request<CallState>(`/calls/${encodeURIComponent(id)}`, passcode, undefined, savedCallKey(id));

export const callPhone = (id: string, contact: string) =>
  request<null>(
    `/calls/${encodeURIComponent(id)}/phone`,
    savedPasscode(),
    { contact },
    savedCallKey(id),
  );

export const getOperatorState = (id: string) =>
  request<OperatorState>(`/calls/${encodeURIComponent(id)}/operator`);

export const getRelay = (id: string) =>
  request<RTCIceServer[]>(`/calls/${encodeURIComponent(id)}/relay`);

export const sendOffer = (id: string, sdp: string) =>
  request<{ sdp: string }>(`/calls/${encodeURIComponent(id)}/offer`, undefined, { sdp });

export const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong.";

const PASSCODE_KEY = "pukaar-passcode";
export const savePasscode = (passcode: string) => sessionStorage.setItem(PASSCODE_KEY, passcode);
export const savedPasscode = () => sessionStorage.getItem(PASSCODE_KEY) ?? "";

// The operator link has the call's id but not its key, so the operator cannot open the call page.
const callKeyName = (id: string) => `pukaar-call-${id}`;
export const saveCallKey = (id: string, key: string) =>
  sessionStorage.setItem(callKeyName(id), key);
export const savedCallKey = (id: string) => sessionStorage.getItem(callKeyName(id)) ?? "";
