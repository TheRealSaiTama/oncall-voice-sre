import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { ConsentConsoleIntent } from "@/lib/presentation/console-state";
import { s04LocalPresentationProvider } from "@/lib/presentation/s04-local-provider";

import { ConsentConsole } from "./consent-console";

afterEach(cleanup);

const state = s04LocalPresentationProvider.getState();

function renderConsole(onIntent?: (intent: ConsentConsoleIntent) => void) {
  return render(<ConsentConsole onIntent={onIntent} state={state} />);
}

test("matches the approved S04 consent-gate hierarchy and reference content", () => {
  const { container } = renderConsole();

  expect(state.workflowStage).toBe("consent");
  expect(state.incident.investigation.proposedFix.consent.state).toBe("awaiting");
  expect(container.querySelectorAll(".investigating-service-card")).toHaveLength(3);
  expect(container.querySelectorAll(".voice-orb-ring")).toHaveLength(3);
  expect(screen.getByText("Listening · waiting for your answer")).toBeTruthy();
  expect(
    screen.getByText("Say “haan apply kar do” to approve · “ruko” to stop"),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Live transcript" })).toBeTruthy();
  expect(
    screen.getByText(/Ye main nahi karunga, ye policy mein blocked hai/),
  ).toBeTruthy();
  expect(
    screen.getByText("set env CACHE_WARM_MB=16 on deploy/orders"),
  ).toBeTruthy();
  expect(screen.getByText("patch_hash a3f9c2e81b7d4e60")).toBeTruthy();
  expect(screen.getByText("dry-run=server ✓")).toBeTruthy();

  const workflowSteps = Array.from(
    container.querySelectorAll(".workflow-step"),
    (step) => step.textContent,
  );
  expect(workflowSteps).toEqual([
    "✓Alert",
    "✓Call",
    "✓Investigate",
    "✓Propose",
    "5Consent",
    "6Apply",
    "7Verify",
  ]);
  expect(container.querySelector(".workflow-step--current")?.textContent).toBe(
    "5Consent",
  );
});

test("exposes consent and blocked destructive-request states semantically", () => {
  renderConsole();

  expect(
    screen.getByRole("status", {
      name: "Consent status: Awaiting spoken yes",
    }),
  ).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toContain(
    "engineer_request · refused: destructive mass action",
  );
  expect(
    screen.getByRole("status", { name: /Blocked request:.*bhai sab pods delete kar do/ })
      .textContent,
  ).toContain("refused · spoken_deny");

  const navigation = screen.getByRole("navigation", {
    name: "Primary navigation",
  });
  expect(screen.getByRole("link", { name: "Console" }).getAttribute("aria-current")).toBe(
    "page",
  );
  expect(navigation.textContent).toContain("ConsoleIncidentsReplaysPolicy");
  expect(screen.getByLabelText("Live incident status").textContent).toContain(
    "INC-1205-2222",
  );
});

test("keeps S04 call controls and navigation keyboard reachable and emits local intents", () => {
  const intents: ConsentConsoleIntent[] = [];
  renderConsole((intent) => {
    intents.push(intent);
  });

  const mute = screen.getByRole("button", { name: "Mute microphone" });
  const hangUp = screen.getByRole("button", { name: "Hang up call" });
  const replays = screen.getByRole("link", { name: "Replays" });

  expect(mute.getAttribute("tabindex")).toBeNull();
  expect(hangUp.getAttribute("tabindex")).toBeNull();
  expect(replays.getAttribute("tabindex")).toBeNull();

  mute.focus();
  expect(document.activeElement).toBe(mute);
  hangUp.focus();
  expect(document.activeElement).toBe(hangUp);
  replays.focus();
  expect(document.activeElement).toBe(replays);

  fireEvent.click(mute);
  fireEvent.click(hangUp);
  fireEvent.click(replays);

  expect(intents).toEqual([
    { type: "toggle-mute", payload: { incidentId: "INC-1205-2222" } },
    { type: "end-call", payload: { incidentId: "INC-1205-2222" } },
    { type: "navigate", payload: { href: "#replays" } },
  ]);
});
