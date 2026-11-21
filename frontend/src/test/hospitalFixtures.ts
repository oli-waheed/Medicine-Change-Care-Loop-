// Feature 019: responses captured from the real backend with the synthetic
// links release and two synthetic shortage files (see the backend test
// tests/integration/hospital-pharmacy). One step history is included.
import responses from "./hospitalPharmacyResponses.json";

export const hospitalResponses = responses;

function ok(body: unknown, status = 200) {
  return { ok: true, status, json: async () => structuredClone(body) };
}

export function hospitalFetch(url: string, init?: RequestInit) {
  const method = init?.method ?? "GET";
  const path = url.split("?")[0];
  if (path === "/api/hospital-pharmacy" && method === "GET")
    return ok(responses.overview);
  if (path === "/api/hospital-pharmacy/digests" && method === "GET")
    return ok(responses.digests);
  if (path === "/api/hospital-pharmacy/deliveries")
    return ok(responses.deliveries);
  if (path === "/api/hospital-pharmacy/digests/generate")
    return ok({ ...responses.generated, created: false });
  if (path.startsWith("/api/hospital-pharmacy/digests/") && method === "GET") {
    const id = decodeURIComponent(path.split("/").pop() ?? "");
    if (id === responses.detail.digestId) return ok(responses.detail);
    if (id === responses.earlier.digestId) return ok(responses.earlier);
    return {
      ok: false,
      status: 404,
      json: async () => ({ detail: { code: "DIGEST_NOT_FOUND" } }),
    };
  }
  if (path.endsWith("/steps") && method === "POST") {
    const body = JSON.parse(String(init?.body));
    if (body.step === "COMMUNICATED" && !body.department) {
      return {
        ok: false,
        status: 422,
        json: async () => ({
          detail: {
            code: "INVALID_STEP",
            message: "Name the department the information was communicated to.",
          },
        }),
      };
    }
    return ok(
      {
        stepId: "STEP-test",
        itemId: path.split("/").at(-2),
        step: body.step,
        department: body.department,
        initials: body.initials.toUpperCase(),
        note: body.note,
        occurredAt: "2099-01-06T08:00:00+00:00",
      },
      201,
    );
  }
  if (path === "/api/hospital-pharmacy/interests" && method === "POST") {
    const body = JSON.parse(String(init?.body));
    const overview = structuredClone(responses.overview);
    overview.interests.push({
      interestId: "INT-test",
      kind: body.kind,
      value: body.value,
      label: body.label,
      createdAt: "2099-01-06T08:00:00+00:00",
      createdBy: body.initials,
    });
    return ok(overview, 201);
  }
  if (
    path.startsWith("/api/hospital-pharmacy/interests/") &&
    method === "DELETE"
  ) {
    const id = decodeURIComponent(path.split("/").pop() ?? "");
    const overview = structuredClone(responses.overview);
    overview.interests = overview.interests.filter(
      (interest) => interest.interestId !== id,
    );
    return ok(overview);
  }
  if (path === "/api/hospital-pharmacy" && method === "PUT") {
    const body = JSON.parse(String(init?.body));
    if (body.recipients.some((r: string) => !r.endsWith(".invalid"))) {
      return {
        ok: false,
        status: 422,
        json: async () => ({
          detail: {
            code: "INVALID",
            message: "Only simulated addresses are allowed in the prototype.",
          },
        }),
      };
    }
    const overview = structuredClone(responses.overview);
    overview.pharmacy = {
      ...overview.pharmacy,
      name: body.name,
      recipients: body.recipients,
      enabled: body.enabled,
      updatedBy: body.initials,
    };
    return ok(overview);
  }
  throw new Error(`Unexpected request ${method} ${url}`);
}
