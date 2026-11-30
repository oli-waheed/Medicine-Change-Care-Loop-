// Feature 019: the Hospital Pharmacy page with responses captured from the
// real backend (synthetic data).
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CLINICAL_WORDS } from "../../test/clinicalWords";
import { hospitalFetch, hospitalResponses } from "../../test/hospitalFixtures";
import HospitalPharmacyPage from "./HospitalPharmacyPage";

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn(async (url: string, init?: RequestInit) =>
    hospitalFetch(url, init),
  );
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function item(vnr: string) {
  return screen.getByRole("article", { name: `VNR ${vnr}` });
}

async function renderPage() {
  render(<HospitalPharmacyPage />);
  await screen.findByRole("article", { name: "Selected digest" });
  return screen.getByRole("textbox", { name: "Your initials" });
}

function posts() {
  return fetchMock.mock.calls
    .filter(([, init]) => (init?.method ?? "GET") !== "GET")
    .map(([url, init]) => [
      init?.method,
      url,
      init?.body ? JSON.parse(String(init.body)) : null,
    ]);
}

describe("Hospital Pharmacy (feature 019)", () => {
  it("shows the newest digest grouped by kind, with differences and steps", async () => {
    await renderPage();
    expect(
      screen.getByRole("heading", { level: 1, name: "Hospital Pharmacy" }),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/not hospital stock/)).not.toHaveLength(0);
    expect(
      screen.getByRole("button", {
        name: /2099-01-06.*1 new, 1 changed, 1 ended/,
      }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      screen.getByRole("button", { name: /2099-01-05.*2 listed/ }),
    ).toHaveAttribute("aria-pressed", "false");

    const digest = screen.getByRole("article", { name: "Selected digest" });
    expect(within(digest).getByText("Source current")).toBeInTheDocument();
    expect(
      within(digest).getByText("New shortage reports (1)"),
    ).toBeInTheDocument();
    expect(
      within(digest).getByText("Changed shortage reports (1)"),
    ).toBeInTheDocument();
    expect(
      within(digest).getByText("No longer in the shortage file (1)"),
    ).toBeInTheDocument();
    expect(
      within(digest).getByText(
        /a medicine not listed is not shown to be available/,
      ),
    ).toBeInTheDocument();

    // The changed estimated end, before and after.
    const changed = item("SIM-VNR-200");
    expect(within(changed).getByText("2099-02-15")).toHaveClass(
      "digest-before",
    );
    expect(within(changed).getByText("2099-03-31")).toBeInTheDocument();
    expect(
      within(changed).getByText(/Followed by VNR \(example\)/),
    ).toBeInTheDocument();

    // The ended item lists its last row and a same-substance product that differs in strength.
    const ended = item("SIM-VNR-L12");
    const table = within(ended).getByRole("table");
    expect(
      within(ended).getByText(/same active substance \(1\)/),
    ).toBeInTheDocument();
    const row = within(table).getByRole("row", { name: /SYN-PROD-L2/ });
    expect(within(row).getAllByText("Differs")).toHaveLength(1);
    expect(within(row).getAllByText("Same")).toHaveLength(2);

    // Steps already recorded on the new item.
    const fresh = item("SIM-VNR-L31");
    const steps = within(fresh).getByRole("list", { name: "Steps" });
    expect(
      within(steps).getByText("Communicated: Cardiology ward 4"),
    ).toBeInTheDocument();
    expect(within(steps).getByText("Sent by phone.")).toBeInTheDocument();

    // Deliveries and recorded changes.
    expect(screen.getByText("Simulated e-mail outbox (2)")).toBeInTheDocument();
    expect(screen.getAllByText("Saved to outbox")).toHaveLength(2);
    expect(screen.getAllByText("Interest added")).toHaveLength(2);
    expect(document.body.textContent).not.toMatch(CLINICAL_WORDS);
    expect(document.querySelectorAll("form")).toHaveLength(0);
  });

  it("records a step with initials and shows the backend's message on a refused one", async () => {
    const initials = await renderPage();
    fireEvent.change(initials, { target: { value: "ab" } });
    const ended = item("SIM-VNR-L12");
    fireEvent.click(
      within(ended).getByRole("button", { name: "Record a step" }),
    );

    fireEvent.click(
      within(ended).getByRole("button", { name: "Communicated" }),
    );
    expect(
      await within(ended).findByText(
        "Name the department the information was communicated to.",
      ),
    ).toBeInTheDocument();

    fireEvent.change(within(ended).getByRole("textbox", { name: "Note" }), {
      target: { value: "Checked the file." },
    });
    fireEvent.click(within(ended).getByRole("button", { name: "Reviewed" }));
    const steps = await within(ended).findByRole("list", { name: "Steps" });
    expect(within(steps).getByText("by AB")).toBeInTheDocument();
    expect(within(steps).getByText("Checked the file.")).toBeInTheDocument();
    expect(
      within(ended).queryByRole("button", { name: "Reviewed" }),
    ).not.toBeInTheDocument();

    const itemId = hospitalResponses.detail.items[2].itemId;
    expect(posts().at(-1)).toEqual([
      "POST",
      `/api/hospital-pharmacy/digests/${hospitalResponses.detail.digestId}/items/${itemId}/steps`,
      {
        step: "REVIEWED",
        initials: "ab",
        department: null,
        note: "Checked the file.",
      },
    ]);
  });

  it("makes today's digest on request and changes interests and settings with initials", async () => {
    const initials = await renderPage();
    fireEvent.change(initials, { target: { value: "OW" } });

    fireEvent.click(
      screen.getByRole("button", { name: "Generate today’s digest" }),
    );
    expect(
      await screen.findByText(
        /Today’s digest was already made: 1 new, 1 changed, 1 ended. E-mails written to the outbox: 1 of 1./,
      ),
    ).toBeInTheDocument();

    fireEvent.change(screen.getByRole("combobox", { name: "Interest type" }), {
      target: { value: "SUBSTANCE_CODE" },
    });
    fireEvent.change(screen.getByRole("textbox", { name: "Code" }), {
      target: { value: "SIM-SA01" },
    });
    fireEvent.change(screen.getByRole("textbox", { name: "Label" }), {
      target: { value: "Example substance" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add interest" }));
    expect(
      await screen.findByText("Medicine interests (6)"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Remove N01" }));
    expect(
      await screen.findByText("Medicine interests (4)"),
    ).toBeInTheDocument();

    fireEvent.change(screen.getByRole("textbox", { name: "Recipients" }), {
      target: { value: "someone@hospital.fi" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    expect(
      await screen.findByText(/Only simulated addresses are allowed/),
    ).toBeInTheDocument();

    expect(posts().map(([method, url]) => `${method} ${url}`)).toEqual([
      "POST /api/hospital-pharmacy/digests/generate",
      "POST /api/hospital-pharmacy/interests",
      `DELETE /api/hospital-pharmacy/interests/${hospitalResponses.overview.interests[2].interestId}?initials=OW`,
      "PUT /api/hospital-pharmacy",
    ]);
    expect(posts()[1][2]).toEqual({
      kind: "SUBSTANCE_CODE",
      value: "SIM-SA01",
      label: "Example substance",
      initials: "OW",
    });
  });

  it("opens an earlier digest", async () => {
    await renderPage();
    fireEvent.click(screen.getByRole("button", { name: /2099-01-05/ }));
    expect(
      await screen.findByText("Listed (no earlier file to compare with) (2)"),
    ).toBeInTheDocument();
    // Listed and ongoing groups start folded.
    expect(
      screen
        .getByText("Listed (no earlier file to compare with) (2)")
        .closest("details"),
    ).not.toHaveAttribute("open");
    expect(
      screen.queryByText("New shortage reports (1)"),
    ).not.toBeInTheDocument();
  });

  it("opens the digest named in the e-mail link", async () => {
    window.history.replaceState(
      null,
      "",
      `/hospital-pharmacy?digest=${hospitalResponses.earlier.digestId}`,
    );
    render(<HospitalPharmacyPage />);
    expect(
      await screen.findByText("Listed (no earlier file to compare with) (2)"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /2099-01-05/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    window.history.replaceState(null, "", "/");
  });
});
