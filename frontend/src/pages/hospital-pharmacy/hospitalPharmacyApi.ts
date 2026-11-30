// Feature 019: client for /api/hospital-pharmacy (simulated hospital pharmacy).
// Writes always carry the person's initials; the backend records each one.

export type SourceValue = {
  state: "value" | "empty" | "missing" | "none";
  value: string | null;
  attributes: Record<string, string>;
};

export type InterestKind = "ATC_PREFIX" | "SUBSTANCE_CODE" | "VNR";

export type Interest = {
  interestId: string;
  kind: InterestKind;
  value: string;
  label: string;
  createdAt?: string;
  createdBy?: string;
};

export type ConfigurationChange = {
  occurredAt: string;
  initials: string;
  action: string;
  detail: Record<string, unknown>;
};

export type PharmacyOverview = {
  pharmacy: {
    pharmacyId: string;
    name: string;
    recipients: string[];
    enabled: boolean;
    updatedAt: string;
    updatedBy: string | null;
  };
  interests: Interest[];
  configurationChanges: ConfigurationChange[];
  notice: string;
};

export type ItemKind = "NEW" | "CHANGED" | "ENDED" | "ONGOING" | "LISTED";
export const ITEM_KINDS: ItemKind[] = [
  "NEW",
  "CHANGED",
  "ENDED",
  "ONGOING",
  "LISTED",
];

export type ShortageRow = {
  line: number;
  vnr: string;
  valid: string;
  unavailableFrom: string;
  endingDate: string;
  notificationDate: string;
  updated: string;
  company: string;
};

export type DigestItem = {
  itemId: string;
  vnr: string;
  kind: ItemKind;
  changedColumns: string[];
  row: ShortageRow | null;
  previousRow: ShortageRow | null;
  packages: {
    pakkaustunnus: string;
    productReference: string | null;
    name: SourceValue;
    strength: SourceValue;
    form: SourceValue;
    packageSizeText: SourceValue;
  }[];
  matchedInterests: Interest[];
  sameSubstance: {
    certainty: "VERIFIED" | "POSSIBLE" | "MISSING";
    basis: string;
    total: number;
    items: {
      productReference: string;
      name: SourceValue;
      strength: SourceValue;
      form: SourceValue;
      routes: SourceValue[];
      sameStrength: boolean;
      sameForm: boolean;
      sameRoute: boolean;
      packageCount: number;
    }[];
  };
  uncertain: string[];
};

export type StepKind = "REVIEWED" | "COMMUNICATED" | "NO_COMMUNICATION_NEEDED";

export type DigestStep = {
  stepId: string;
  itemId: string;
  step: StepKind;
  department: string | null;
  initials: string;
  note: string | null;
  occurredAt: string;
};

export type Delivery = {
  deliveryId: string;
  digestId: string;
  recipient: string;
  status: "PENDING" | "SENT" | "FAILED";
  attempts: number;
  lastAttemptAt: string | null;
  sentAt: string | null;
  error: string | null;
  outboxFile: string | null;
};

export type Counts = Record<ItemKind, number>;

export type DigestSummary = {
  digestId: string;
  digestDate: string;
  createdAt: string;
  trigger: string;
  sourceStatus: "CURRENT" | "NOT_CURRENT";
  counts: Counts;
};

export type Digest = DigestSummary & {
  algorithmVersion: string;
  sourceProblems: string[];
  source: {
    catalogueRelease: { releaseId: string; releaseDate: string | null } | null;
    shortageFile: { captureReference: string; lastRetrievedAt: string } | null;
    previousShortageFile: { captureReference: string } | null;
  };
  interests: Interest[];
  notice: string;
  pharmacyName: string;
  recipients: string[];
  items: DigestItem[];
  steps: DigestStep[];
  deliveries: Delivery[];
};

export type GenerateResult = {
  digestId: string;
  created: boolean;
  sourceStatus: "CURRENT" | "NOT_CURRENT";
  counts: Counts;
  deliveries: { recipient: string; status: string; attempts: number }[];
};

const BASE = "/api/hospital-pharmacy";

async function request<T>(
  url: string,
  what: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    let message = `${what} (HTTP ${response.status}).`;
    try {
      const body = await response.json();
      const detail = body?.detail;
      if (typeof detail?.message === "string") message = detail.message;
      else if (Array.isArray(detail) && typeof detail[0]?.msg === "string")
        message = `${what}: ${detail[0].msg}.`;
    } catch {
      // keep the HTTP message
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

function send(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export const fetchOverview = (signal?: AbortSignal) =>
  request<PharmacyOverview>(BASE, "The pharmacy could not be loaded", {
    signal,
  }).then((body) => {
    if (!body?.pharmacy || !Array.isArray(body.interests)) {
      throw new Error("The pharmacy could not be loaded (unexpected answer).");
    }
    return body;
  });

export const fetchDigests = (signal?: AbortSignal) =>
  request<{ digests: DigestSummary[] }>(
    `${BASE}/digests`,
    "Digests could not be loaded",
    { signal },
  ).then((body) => (Array.isArray(body?.digests) ? body.digests : []));

export const fetchDigest = (digestId: string, signal?: AbortSignal) =>
  request<Digest>(
    `${BASE}/digests/${encodeURIComponent(digestId)}`,
    "The digest could not be loaded",
    { signal },
  );

export const fetchDeliveries = (signal?: AbortSignal) =>
  request<{ deliveries: Delivery[] }>(
    `${BASE}/deliveries`,
    "Deliveries could not be loaded",
    { signal },
  ).then((body) => (Array.isArray(body?.deliveries) ? body.deliveries : []));

export const generateDigest = () =>
  request<GenerateResult>(
    `${BASE}/digests/generate`,
    "The digest could not be made",
    { method: "POST" },
  );

export const saveSettings = (settings: {
  name: string;
  recipients: string[];
  enabled: boolean;
  initials: string;
}) =>
  request<PharmacyOverview>(
    BASE,
    "The settings could not be saved",
    send("PUT", settings),
  );

export const addInterest = (interest: {
  kind: InterestKind;
  value: string;
  label: string;
  initials: string;
}) =>
  request<PharmacyOverview>(
    `${BASE}/interests`,
    "The interest could not be added",
    send("POST", interest),
  );

export const removeInterest = (interestId: string, initials: string) =>
  request<PharmacyOverview>(
    `${BASE}/interests/${encodeURIComponent(interestId)}?initials=${encodeURIComponent(initials)}`,
    "The interest could not be removed",
    { method: "DELETE" },
  );

export const recordStep = (
  digestId: string,
  itemId: string,
  step: {
    step: StepKind;
    initials: string;
    department: string | null;
    note: string | null;
  },
) =>
  request<DigestStep>(
    `${BASE}/digests/${encodeURIComponent(digestId)}/items/${encodeURIComponent(itemId)}/steps`,
    "The step could not be recorded",
    send("POST", step),
  );
