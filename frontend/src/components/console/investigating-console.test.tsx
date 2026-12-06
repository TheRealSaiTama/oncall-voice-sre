import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { InvestigationConsoleIntent } from "@/lib/presentation/console-state";
import { s03LocalPresentationProvider } from "@/lib/presentation/s03-local-provider";

import { InvestigatingConsole } from "./investigating-console";

afterEach(cleanup);

const state = s03LocalPresentationProvider.getState();

function renderConsole(onIntent?: (intent: InvestigationConsoleIntent) => void) {
  return render(<InvestigatingConsole onIntent={onIntent} state={state} />);
}

test("matches the approved S03 reference hierarchy and investigation state", () => {
  const { container } = renderConsole();

  expect(container.querySelectorAll(".investigating-service-card")).toHaveLength(3);
  expect(container.querySelectorAll(".voice-orb-ring")).toHaveLength(3);
  expect(container.querySelector(".voice-orb")).toBeTruthy();
  expect(screen.getByText("WebRTC · 48 kHz")).toBeTruthy();
  expect(screen.getByText("turn latency 0.9 s")).toBeTruthy();
  expect(screen.getByText("Mic on · Hinglish (hi-IN) · Sarvam TTS")).toBeTruthy();
  expect(screen.getByText('◌ investigate(deployment="orders") · running 1.4 s')).toBeTruthy();

  expect(container.querySelectorAll(".investigation-card--complete")).toHaveLength(1);
  expect(container.querySelectorAll(".investigation-card--current")).toHaveLength(1);
  expect(container.querySelectorAll(".investigation-card--pending")).toHaveLength(4);

  const workflowSteps = Array.from(
    container.querySelectorAll(".workflow-step"),
    (step) => step.textContent,
  );
  expect(workflowSteps).toEqual([
    "✓Alert",
    "✓Call",
    "3Investigate",
    "4Propose",
    "5Consent",
    "6Apply",
    "7Verify",
  ]);
  expect(container.querySelector(".workflow-step--current")?.textContent).toBe(
    "3Investigate",
  );
});

test("records local S03 control intents without changing operational state", () => {
  const intents: InvestigationConsoleIntent[] = [];
  renderConsole((intent) => {
    intents.push(intent);
  });

  fireEvent.click(screen.getByRole("button", { name: "Mute microphone" }));
  fireEvent.click(screen.getByRole("button", { name: "Hang up call" }));
  fireEvent.click(screen.getByRole("link", { name: "Replays" }));

  expect(intents).toEqual([
    { type: "toggle-mute", payload: { incidentId: "INC-1205-2222" } },
    { type: "end-call", payload: { incidentId: "INC-1205-2222" } },
    { type: "navigate", payload: { href: "#replays" } },
  ]);
});

test("opens evidence details and returns to the incident with typed drawer intents", async () => {
  const intents: InvestigationConsoleIntent[] = [];
  renderConsole((intent) => {
    intents.push(intent);
  });

  const trigger = screen.getByRole("button", { name: "Open evidence drawer" });
  fireEvent.click(trigger);

  const drawer = screen.getByRole("dialog", { name: "Evidence details" });
  const close = screen.getByRole("button", { name: "Close evidence drawer" });

  expect(drawer.getAttribute("aria-modal")).toBe("true");
  expect(drawer.getAttribute("aria-describedby")).toBe(
    "evidence-drawer-description",
  );
  expect(screen.getByText("Observed signals")).toBeTruthy();
  expect(screen.getByText("Evidence is presented from local reference state only. No cluster action is available from this drawer.")).toBeTruthy();
  expect(intents).toEqual([
    { type: "open-evidence", payload: { collectionId: "D7F3A1" } },
  ]);

  await waitFor(() => expect(document.activeElement).toBe(close));
  fireEvent.click(screen.getByRole("button", { name: "Return to incident" }));

  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(document.activeElement).toBe(trigger);
  expect(screen.getByRole("status").textContent).toBe(
    "Evidence drawer closed. Returned to incident.",
  );
  expect(intents).toEqual([
    { type: "open-evidence", payload: { collectionId: "D7F3A1" } },
    { type: "close-evidence", payload: { collectionId: "D7F3A1" } },
  ]);
});

test("keeps evidence-drawer keyboard focus contained and closes it with Escape", async () => {
  renderConsole();

  const trigger = screen.getByRole("button", { name: "Open evidence drawer" });
  fireEvent.click(trigger);

  const close = screen.getByRole("button", { name: "Close evidence drawer" });
  const returnToIncident = screen.getByRole("button", {
    name: "Return to incident",
  });
  await waitFor(() => expect(document.activeElement).toBe(close));

  fireEvent.keyDown(close, { key: "Tab", shiftKey: true });
  expect(document.activeElement).toBe(returnToIncident);
  fireEvent.keyDown(returnToIncident, { key: "Tab" });
  expect(document.activeElement).toBe(close);

  fireEvent.keyDown(close, { key: "Escape" });
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(document.activeElement).toBe(trigger);
});
