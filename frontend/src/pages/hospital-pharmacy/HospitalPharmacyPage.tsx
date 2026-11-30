// Feature 019: the simulated hospital pharmacy's daily medicine availability
// digest, its medicine interests, settings, review steps and local e-mail
// deliveries. Every change is recorded with the person's initials.
import { useCallback, useEffect, useId, useState } from "react";
import NewSinceVisit, { NewBadge } from "../../app/NewSinceVisit";
import { isNewSince } from "../../app/lastVisit";
import { usePreviousVisit } from "../../app/useLastVisit";
import TimestampDisplay from "../open-review-cases/evidence/TimestampDisplay";
import {
  ITEM_KINDS,
  addInterest,
  fetchDeliveries,
  fetchDigest,
  fetchDigests,
  fetchOverview,
  generateDigest,
  recordStep,
  removeInterest,
  saveSettings,
  type ConfigurationChange,
  type Delivery,
  type Digest,
  type DigestItem,
  type DigestStep,
  type DigestSummary,
  type InterestKind,
  type ItemKind,
  type PharmacyOverview,
  type SourceValue,
  type StepKind,
} from "./hospitalPharmacyApi";
import "./HospitalPharmacyPage.css";

const KIND_TITLES: Record<ItemKind, string> = {
  NEW: "New shortage reports",
  CHANGED: "Changed shortage reports",
  ENDED: "No longer in the shortage file",
  ONGOING: "Ongoing (unchanged)",
  LISTED: "Listed (no earlier file to compare with)",
};

const KIND_SHORT: Record<ItemKind, string> = {
  NEW: "new",
  CHANGED: "changed",
  ENDED: "ended",
  ONGOING: "ongoing",
  LISTED: "listed",
};

const INTEREST_KINDS: Record<InterestKind, string> = {
  ATC_PREFIX: "ATC code starts with",
  SUBSTANCE_CODE: "Active-substance code",
  VNR: "VNR",
};

const STEP_LABELS: Record<StepKind, string> = {
  REVIEWED: "Reviewed",
  COMMUNICATED: "Communicated",
  NO_COMMUNICATION_NEEDED: "No communication needed",
};

const ACTION_LABELS: Record<string, string> = {
  SETTINGS_CHANGED: "Settings changed",
  INTEREST_ADDED: "Interest added",
  INTEREST_REMOVED: "Interest removed",
};

const COLUMN_LABELS: Record<string, string> = {
  Valid: "Valid",
  UnavailableFrom: "Unavailable from",
  EndingDate: "Estimated end",
  DateOfTheNotification: "Notified",
  Updated: "Updated",
  Company: "Company",
};

function shown(value: SourceValue | undefined): string {
  if (!value) return "not in source";
  return value.value || value.attributes.value || "not in source";
}

function Time({ value }: { value: string | null }) {
  if (!value) return <>–</>;
  return <TimestampDisplay value={value} fallback={value} />;
}

function countsText(counts: Record<ItemKind, number>): string {
  const parts = ITEM_KINDS.filter((kind) => counts[kind] > 0).map(
    (kind) => `${counts[kind]} ${KIND_SHORT[kind]}`,
  );
  return parts.length ? parts.join(", ") : "nothing listed";
}

function errorText(reason: unknown, fallback: string): string {
  return reason instanceof Error ? reason.message : fallback;
}

// --- digest items -----------------------------------------------------------

function ItemName({ item }: { item: DigestItem }) {
  const first = item.packages[0];
  if (!first) return <>VNR {item.vnr}</>;
  const strength = first.strength.value ?? "";
  return (
    <>
      <span className="medicine-name">{shown(first.name)}</span>
      {strength && ` ${strength}`}
    </>
  );
}

function RowFacts({ item }: { item: DigestItem }) {
  const row = item.row ?? item.previousRow;
  if (!row) return null;
  const before = item.kind === "CHANGED" ? item.previousRow : null;
  const fields: [string, keyof typeof row][] = [
    ["UnavailableFrom", "unavailableFrom"],
    ["EndingDate", "endingDate"],
    ["Valid", "valid"],
    ["DateOfTheNotification", "notificationDate"],
    ["Updated", "updated"],
    ["Company", "company"],
  ];
  return (
    <dl className="digest-facts">
      {fields.map(([column, key]) => {
        const changed = before && item.changedColumns.includes(column);
        return (
          <div
            key={column}
            className={
              [
                changed ? "digest-fact--changed" : "",
                column === "Company" ? "digest-fact--wide" : "",
              ]
                .filter(Boolean)
                .join(" ") || undefined
            }
          >
            <dt>
              {COLUMN_LABELS[column]}
              {item.kind === "ENDED" && " (last listed)"}
            </dt>
            <dd>
              {changed ? (
                <>
                  <span className="digest-before">
                    {String(before[key]) || "empty"}
                  </span>{" "}
                  → <strong>{String(row[key]) || "empty"}</strong>
                </>
              ) : (
                String(row[key]) || "empty"
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function SameSubstance({ item }: { item: DigestItem }) {
  const same = item.sameSubstance;
  if (same.certainty === "MISSING") {
    return (
      <p className="digest-note">
        Other products with the same active substance: cannot be linked (no
        active-substance codes in the source).
      </p>
    );
  }
  if (same.total === 0) {
    return (
      <p className="digest-note">
        No other product in the catalogue has the same active-substance codes.
      </p>
    );
  }
  const mark = (equal: boolean) => (
    <span className={`digest-same digest-same--${equal ? "yes" : "no"}`}>
      {equal ? "Same" : "Differs"}
    </span>
  );
  return (
    <>
      <p className="digest-caption">
        Other products with the same active substance ({same.total}
        {same.total > same.items.length
          ? `, first ${same.items.length} shown`
          : ""}
        ). {same.basis}
      </p>
      <div className="digest-table-wrap">
        <table className="digest-table">
          <thead>
            <tr>
              <th scope="col">Product</th>
              <th scope="col">Strength</th>
              <th scope="col">Form</th>
              <th scope="col">Route</th>
            </tr>
          </thead>
          <tbody>
            {same.items.map((product) => (
              <tr key={product.productReference}>
                <th scope="row">
                  <span className="medicine-name">{shown(product.name)}</span>
                  <span className="digest-ref monospace-value">
                    {product.productReference}
                  </span>
                </th>
                <td>
                  {shown(product.strength)} {mark(product.sameStrength)}
                </td>
                <td>
                  {shown(product.form)} {mark(product.sameForm)}
                </td>
                <td>
                  {product.routes.map(shown).join(", ") || "not in source"}{" "}
                  {mark(product.sameRoute)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function StepHistory({ steps }: { steps: DigestStep[] }) {
  if (steps.length === 0) return null;
  return (
    <ol className="review-history" aria-label="Steps">
      {steps.map((step) => (
        <li key={step.stepId}>
          <span className="review-history-time">
            <Time value={step.occurredAt} />
          </span>
          <span className="review-history-step">
            {STEP_LABELS[step.step]}
            {step.department && `: ${step.department}`}
          </span>
          <span className="review-history-who">by {step.initials}</span>
          {step.note && <p className="review-history-note">{step.note}</p>}
        </li>
      ))}
    </ol>
  );
}

function StepRecorder({
  digestId,
  item,
  initials,
  onRecorded,
}: {
  digestId: string;
  item: DigestItem;
  initials: string;
  onRecorded: (step: DigestStep) => void;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [department, setDepartment] = useState("");
  const [note, setNote] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function record(step: StepKind) {
    setPending(true);
    setError(null);
    try {
      const saved = await recordStep(digestId, item.itemId, {
        step,
        initials: initials.trim(),
        department: step === "COMMUNICATED" ? department.trim() || null : null,
        note: note.trim() || null,
      });
      setDepartment("");
      setNote("");
      setOpen(false);
      onRecorded(saved);
    } catch (reason) {
      setError(errorText(reason, "The step could not be recorded."));
    } finally {
      setPending(false);
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        className="digest-secondary"
        onClick={() => setOpen(true)}
      >
        Record a step
      </button>
    );
  }
  return (
    <div className="digest-step-form">
      <div className="review-fields digest-step-fields">
        <div className="review-field">
          <label htmlFor={`${id}-department`}>Department</label>
          <input
            id={`${id}-department`}
            type="text"
            value={department}
            maxLength={80}
            aria-describedby={`${id}-department-help`}
            onChange={(event) => setDepartment(event.target.value)}
          />
          <p id={`${id}-department-help`} className="review-field-help">
            Needed for “Communicated”.
          </p>
        </div>
        <div className="review-field">
          <label htmlFor={`${id}-note`}>Note</label>
          <textarea
            id={`${id}-note`}
            value={note}
            maxLength={1000}
            rows={2}
            aria-describedby={`${id}-note-help`}
            onChange={(event) => setNote(event.target.value)}
          />
          <p id={`${id}-note-help`} className="review-field-help">
            Needed for “No communication needed”.
          </p>
        </div>
      </div>
      <div className="review-actions">
        {(Object.keys(STEP_LABELS) as StepKind[]).map((step) => (
          <button
            key={step}
            type="button"
            className="review-action"
            disabled={pending}
            onClick={() => record(step)}
          >
            {STEP_LABELS[step]}
          </button>
        ))}
        <button
          type="button"
          className="digest-secondary"
          disabled={pending}
          onClick={() => {
            setOpen(false);
            setError(null);
          }}
        >
          Cancel
        </button>
      </div>
      {error && (
        <p className="review-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

function ItemCard({
  digestId,
  item,
  steps,
  initials,
  onRecorded,
}: {
  digestId: string;
  item: DigestItem;
  steps: DigestStep[];
  initials: string;
  onRecorded: (step: DigestStep) => void;
}) {
  return (
    <article
      className={`digest-item digest-item--${item.kind.toLowerCase()}`}
      aria-label={`VNR ${item.vnr}`}
    >
      <header className="digest-item-heading">
        <h4>
          <ItemName item={item} />
        </h4>
        <span className="digest-vnr monospace-value">VNR {item.vnr}</span>
        {steps.length > 0 && (
          <span className="history-badge">
            {STEP_LABELS[steps[steps.length - 1].step]}
          </span>
        )}
      </header>
      <p className="digest-matched">
        Matches:{" "}
        {item.matchedInterests.map((interest) => (
          <span key={interest.interestId} className="digest-chip">
            {interest.label}
          </span>
        ))}
      </p>
      <RowFacts item={item} />
      {item.packages.length > 0 && (
        <p className="digest-packages">
          Catalogue packages:{" "}
          {item.packages
            .map(
              (pkg) =>
                `${pkg.pakkaustunnus} (${shown(pkg.form)}, ${shown(pkg.packageSizeText)})`,
            )
            .join("; ")}
        </p>
      )}
      {item.uncertain.map((note) => (
        <p key={note} className="history-note">
          {note}
        </p>
      ))}
      <SameSubstance item={item} />
      <StepHistory steps={steps} />
      <StepRecorder
        digestId={digestId}
        item={item}
        initials={initials}
        onRecorded={onRecorded}
      />
    </article>
  );
}

function DigestView({
  digest,
  initials,
  onRecorded,
}: {
  digest: Digest;
  initials: string;
  onRecorded: (step: DigestStep) => void;
}) {
  const current = digest.sourceStatus === "CURRENT";
  return (
    <article className="history-card digest-card" aria-label="Selected digest">
      <header className="history-card-heading">
        <h3>Digest for {digest.digestDate}</h3>
        <span
          className={`check-status check-status--${current ? "passed" : "attention"}`}
        >
          {current ? "Source current" : "Source not current"}
        </span>
      </header>
      <p className="history-meta">
        Made <Time value={digest.createdAt} /> (
        {digest.trigger === "SCHEDULE" ? "daily update" : "button"}) for{" "}
        {digest.pharmacyName}. Shortage file downloaded{" "}
        <Time value={digest.source.shortageFile?.lastRetrievedAt ?? null} />;
        catalogue release{" "}
        {digest.source.catalogueRelease?.releaseDate ?? "none"}.
      </p>
      {digest.sourceProblems.map((problem) => (
        <p key={problem} className="history-warning digest-problem">
          {problem}
        </p>
      ))}
      <p className="digest-notice" role="note">
        {digest.notice}
      </p>
      {digest.items.length === 0 && (
        <p className="history-empty">
          No shortage report matches the pharmacy’s medicine interests.
        </p>
      )}
      {ITEM_KINDS.map((kind) => {
        const items = digest.items.filter((item) => item.kind === kind);
        if (items.length === 0) return null;
        const quiet = kind === "ONGOING" || kind === "LISTED";
        return (
          <details key={kind} className="digest-group" open={!quiet}>
            <summary>
              {KIND_TITLES[kind]} ({items.length})
            </summary>
            <div className="digest-items">
              {items.map((item) => (
                <ItemCard
                  key={item.itemId}
                  digestId={digest.digestId}
                  item={item}
                  steps={digest.steps.filter(
                    (step) => step.itemId === item.itemId,
                  )}
                  initials={initials}
                  onRecorded={onRecorded}
                />
              ))}
            </div>
          </details>
        );
      })}
    </article>
  );
}

// --- configuration ----------------------------------------------------------

function InterestsSection({
  overview,
  initials,
  onChanged,
}: {
  overview: PharmacyOverview;
  initials: string;
  onChanged: (overview: PharmacyOverview) => void;
}) {
  const id = useId();
  const [kind, setKind] = useState<InterestKind>("ATC_PREFIX");
  const [value, setValue] = useState("");
  const [label, setLabel] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<PharmacyOverview>) {
    setPending(true);
    setError(null);
    try {
      onChanged(await action());
      return true;
    } catch (reason) {
      setError(errorText(reason, "The change could not be saved."));
      return false;
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="history-section" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>
        Medicine interests ({overview.interests.length})
      </h2>
      <p className="history-intro">
        The medicines the digest follows: an ATC code prefix, an
        active-substance code or a VNR. An interest is a list to monitor, not
        hospital stock.
      </p>
      {overview.interests.length === 0 ? (
        <p className="history-empty">
          No interests yet, so the digest lists nothing.
        </p>
      ) : (
        <ul className="interest-list">
          {overview.interests.map((interest) => (
            <li key={interest.interestId}>
              <span className="interest-kind">
                {INTEREST_KINDS[interest.kind]}
              </span>
              <span className="monospace-value interest-value">
                {interest.value}
              </span>
              <span className="interest-label">{interest.label}</span>
              <button
                type="button"
                className="digest-secondary"
                disabled={pending}
                onClick={() =>
                  run(() =>
                    removeInterest(interest.interestId, initials.trim()),
                  )
                }
              >
                Remove {interest.value}
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="interest-add">
        <div className="review-field">
          <label htmlFor={`${id}-kind`}>Interest type</label>
          <select
            id={`${id}-kind`}
            value={kind}
            onChange={(event) => setKind(event.target.value as InterestKind)}
          >
            {(Object.keys(INTEREST_KINDS) as InterestKind[]).map((key) => (
              <option key={key} value={key}>
                {INTEREST_KINDS[key]}
              </option>
            ))}
          </select>
        </div>
        <div className="review-field">
          <label htmlFor={`${id}-value`}>Code</label>
          <input
            id={`${id}-value`}
            type="text"
            value={value}
            maxLength={40}
            spellCheck={false}
            onChange={(event) => setValue(event.target.value)}
          />
        </div>
        <div className="review-field">
          <label htmlFor={`${id}-label`}>Label</label>
          <input
            id={`${id}-label`}
            type="text"
            value={label}
            maxLength={80}
            onChange={(event) => setLabel(event.target.value)}
          />
        </div>
        <button
          type="button"
          className="review-action"
          disabled={pending}
          onClick={async () => {
            const ok = await run(() =>
              addInterest({ kind, value, label, initials: initials.trim() }),
            );
            if (ok) {
              setValue("");
              setLabel("");
            }
          }}
        >
          Add interest
        </button>
      </div>
      {error && (
        <p className="review-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

function SettingsSection({
  overview,
  initials,
  onChanged,
}: {
  overview: PharmacyOverview;
  initials: string;
  onChanged: (overview: PharmacyOverview) => void;
}) {
  const id = useId();
  const pharmacy = overview.pharmacy;
  const [name, setName] = useState(pharmacy.name);
  const [recipients, setRecipients] = useState(pharmacy.recipients.join("\n"));
  const [enabled, setEnabled] = useState(pharmacy.enabled);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setPending(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await saveSettings({
        name: name.trim(),
        recipients: recipients
          .split(/[\n,;]+/)
          .map((address) => address.trim())
          .filter(Boolean),
        enabled,
        initials: initials.trim(),
      });
      onChanged(updated);
      setRecipients(updated.pharmacy.recipients.join("\n"));
      setMessage("Settings saved.");
    } catch (reason) {
      setError(errorText(reason, "The settings could not be saved."));
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="history-section" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>Settings</h2>
      <p className="history-intro">
        E-mails are written to a local outbox folder only, and only to simulated
        addresses (ending in .invalid or .example, or at example.com, .org or
        .net).
        {pharmacy.updatedBy && (
          <>
            {" "}
            Last changed by {pharmacy.updatedBy},{" "}
            <Time value={pharmacy.updatedAt} />.
          </>
        )}
      </p>
      <div className="settings-fields">
        <div className="review-field">
          <label htmlFor={`${id}-name`}>Pharmacy name</label>
          <input
            id={`${id}-name`}
            type="text"
            value={name}
            maxLength={120}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div className="review-field">
          <label htmlFor={`${id}-recipients`}>Recipients</label>
          <textarea
            id={`${id}-recipients`}
            value={recipients}
            rows={3}
            spellCheck={false}
            aria-describedby={`${id}-recipients-help`}
            onChange={(event) => setRecipients(event.target.value)}
          />
          <p id={`${id}-recipients-help`} className="review-field-help">
            One address per line.
          </p>
        </div>
        <label className="settings-check">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(event) => setEnabled(event.target.checked)}
          />
          Write the daily digest to the local outbox (simulated e-mail)
        </label>
      </div>
      <div className="review-actions">
        <button
          type="button"
          className="review-action"
          disabled={pending}
          onClick={save}
        >
          Save settings
        </button>
      </div>
      {message && (
        <p className="digest-saved" role="status">
          {message}
        </p>
      )}
      {error && (
        <p className="review-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

function describeChange(change: ConfigurationChange): string {
  const detail = change.detail as Record<string, unknown>;
  if (change.action === "SETTINGS_CHANGED") {
    const fields = Object.keys(detail).join(", ");
    return fields ? `changed ${fields}` : "";
  }
  const value = typeof detail.value === "string" ? detail.value : "";
  const label = typeof detail.label === "string" ? detail.label : "";
  return [value, label].filter(Boolean).join(" – ");
}

function ChangesSection({ changes }: { changes: ConfigurationChange[] }) {
  const id = useId();
  return (
    <section className="history-section" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>Recorded changes</h2>
      {changes.length === 0 ? (
        <p className="history-empty">No change recorded yet.</p>
      ) : (
        <ol className="review-history" aria-label="Recorded changes">
          {changes.map((change, index) => (
            <li key={`${change.occurredAt}-${index}`}>
              <span className="review-history-time">
                <Time value={change.occurredAt} />
              </span>
              <span className="review-history-step">
                {ACTION_LABELS[change.action] ?? change.action}
              </span>
              <span className="review-history-who">by {change.initials}</span>
              {describeChange(change) && (
                <p className="review-history-note">{describeChange(change)}</p>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function DeliveriesSection({ deliveries }: { deliveries: Delivery[] }) {
  const id = useId();
  return (
    <section className="history-section" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>
        Simulated e-mail outbox ({deliveries.length})
      </h2>
      {deliveries.length === 0 ? (
        <p className="history-empty">Nothing saved to the outbox yet.</p>
      ) : (
        <div className="digest-table-wrap">
          <table className="digest-table">
            <thead>
              <tr>
                <th scope="col">Recipient</th>
                <th scope="col">Status</th>
                <th scope="col">Attempts</th>
                <th scope="col">Last attempt</th>
                <th scope="col">Outbox file</th>
              </tr>
            </thead>
            <tbody>
              {deliveries.map((delivery) => (
                <tr key={delivery.deliveryId}>
                  <th scope="row">{delivery.recipient}</th>
                  <td>
                    <span
                      className={`check-status check-status--${delivery.status === "SENT" ? "passed" : "attention"}`}
                    >
                      {delivery.status === "SENT"
                        ? "Saved to outbox"
                        : "Failed"}
                    </span>
                    {delivery.error && (
                      <span className="digest-delivery-error">
                        {delivery.error}
                      </span>
                    )}
                  </td>
                  <td>{delivery.attempts}</td>
                  <td>
                    <Time value={delivery.lastAttemptAt} />
                  </td>
                  <td className="monospace-value">
                    {delivery.outboxFile?.split(/[\\/]/).pop() ?? "–"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

// --- page ----------------------------------------------------------------------

export default function HospitalPharmacyPage() {
  const id = useId();
  const previousVisit = usePreviousVisit();
  const [overview, setOverview] = useState<PharmacyOverview | null>(null);
  const [digests, setDigests] = useState<DigestSummary[] | null>(null);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  // The e-mail links to /hospital-pharmacy?digest=<id>.
  const [selected, setSelected] = useState<string | null>(() =>
    new URLSearchParams(window.location.search).get("digest"),
  );
  const [digest, setDigest] = useState<Digest | null>(null);
  const [initials, setInitials] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [digestError, setDigestError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [generated, setGenerated] = useState<string | null>(null);

  const loadLists = useCallback(async () => {
    const [list, sent] = await Promise.all([fetchDigests(), fetchDeliveries()]);
    setDigests(list);
    setDeliveries(sent);
    return list;
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      fetchOverview(controller.signal),
      fetchDigests(controller.signal),
      fetchDeliveries(controller.signal),
    ])
      .then(([loaded, list, sent]) => {
        setOverview(loaded);
        setDigests(list);
        setDeliveries(sent);
        setSelected((current) => current ?? list[0]?.digestId ?? null);
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted)
          setError(errorText(reason, "The pharmacy could not be loaded."));
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    fetchDigest(selected, controller.signal)
      .then(setDigest)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted)
          setDigestError(errorText(reason, "The digest could not be loaded."));
      });
    return () => controller.abort();
  }, [selected]);

  async function generate() {
    setGenerating(true);
    setGenerated(null);
    setDigestError(null);
    try {
      const result = await generateDigest();
      await loadLists();
      setSelected(result.digestId);
      setDigest(null);
      const written = result.deliveries.filter(
        (delivery) => delivery.status === "SENT",
      ).length;
      const mail =
        result.deliveries.length === 0
          ? result.created
            ? "Nothing saved to the outbox (writing is off or there are no recipients)."
            : "Its e-mails were already written."
          : `E-mails written to the outbox: ${written} of ${result.deliveries.length}.`;
      setGenerated(
        `${result.created ? "Today’s digest made" : "Today’s digest was already made"}: ${countsText(result.counts)}. ${mail}`,
      );
    } catch (reason) {
      setDigestError(errorText(reason, "The digest could not be made."));
    } finally {
      setGenerating(false);
    }
  }

  const newCount = (digests ?? []).filter((item) =>
    isNewSince(previousVisit, item.createdAt),
  ).length;

  return (
    <div className="history-page hospital-page">
      <header className="page-header">
        <p className="eyebrow brand-eyebrow">Medicine Change Care Loop</p>
        <h1>Hospital Pharmacy</h1>
        <p className="page-description">
          A daily digest of Fimea’s shortage reports for the medicines a
          simulated hospital pharmacy follows, for the pharmacists’ own review.
          Each change on this page is recorded with your initials.
        </p>
      </header>

      {error && (
        <p className="history-error" role="alert">
          {error}
        </p>
      )}
      {!overview && !error && (
        <p className="history-loading" role="status">
          Loading the hospital pharmacy…
        </p>
      )}

      {overview && digests && (
        <>
          <p className="digest-notice" role="note">
            {overview.notice}
          </p>
          <div className="review-field hospital-initials">
            <label htmlFor={`${id}-initials`}>Your initials</label>
            <input
              id={`${id}-initials`}
              type="text"
              value={initials}
              maxLength={10}
              autoComplete="off"
              spellCheck={false}
              aria-describedby={`${id}-initials-help`}
              onChange={(event) => setInitials(event.target.value)}
            />
            <p id={`${id}-initials-help`} className="review-field-help">
              Recorded with every step and change you make here.
            </p>
          </div>

          <section
            className="history-section"
            aria-labelledby={`${id}-digests`}
          >
            <h2 id={`${id}-digests`}>Daily digests ({digests.length})</h2>
            <NewSinceVisit
              count={newCount}
              noun={["digest is", "digests are"]}
            />
            <p className="history-intro">
              The daily update makes one digest a day and writes it to the
              outbox. The button makes today’s digest now; a digest is stored
              once and never rewritten.
            </p>
            <div className="review-actions">
              <button
                type="button"
                className="review-action digest-primary"
                disabled={generating}
                onClick={generate}
              >
                Generate today’s digest
              </button>
            </div>
            {generating && (
              <p className="history-loading" role="status">
                Making the digest… the first one after a restart can take a few
                seconds.
              </p>
            )}
            {generated && (
              <p className="digest-saved" role="status">
                {generated}
              </p>
            )}
            {digestError && (
              <p className="history-error" role="alert">
                {digestError}
              </p>
            )}
            {digests.length === 0 ? (
              <p className="history-empty">
                No digest yet. Press the button or wait for the daily update.
              </p>
            ) : (
              <ul className="digest-list" aria-label="Digests">
                {digests.map((item) => (
                  <li key={item.digestId}>
                    <button
                      type="button"
                      className={`digest-pick${item.digestId === selected ? " digest-pick--current" : ""}`}
                      aria-pressed={item.digestId === selected}
                      onClick={() => {
                        setDigestError(null);
                        setSelected(item.digestId);
                      }}
                    >
                      <span className="digest-pick-date">
                        {item.digestDate}
                      </span>
                      <span className="digest-pick-counts">
                        {countsText(item.counts)}
                        {item.sourceStatus !== "CURRENT" &&
                          " · source not current"}
                      </span>
                    </button>
                    {isNewSince(previousVisit, item.createdAt) && <NewBadge />}
                  </li>
                ))}
              </ul>
            )}
            {digest && digest.digestId === selected && (
              <DigestView
                digest={digest}
                initials={initials}
                onRecorded={(step) =>
                  setDigest((current) =>
                    current && current.digestId === digest.digestId
                      ? { ...current, steps: [...current.steps, step] }
                      : current,
                  )
                }
              />
            )}
          </section>

          <InterestsSection
            overview={overview}
            initials={initials}
            onChanged={setOverview}
          />
          <SettingsSection
            overview={overview}
            initials={initials}
            onChanged={setOverview}
          />
          <DeliveriesSection deliveries={deliveries} />
          <ChangesSection changes={overview.configurationChanges} />
        </>
      )}
    </div>
  );
}
