import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { AbstentionConsoleIntent } from "@/lib/presentation/console-state";
import { s07LocalPresentationProvider } from "@/lib/presentation/s07-local-provider";

import { AbstentionConsole } from "./abstention-console";

afterEach(cleanup);

const state = s07LocalPresentationProvider.getState();

function renderConsole(onIntent?: (intent: AbstentionConsoleIntent) => void) {
  return render(<AbstentionConsole onIntent={onIntent} state={state} />);
}

test("matches the approved S07 uncertainty hierarchy, evidence, and paused workflow", () => {
  const { container } = renderConsole();

  expect(state.workflowStage).toBe("abstained");
  expect(container.querySelectorAll(".investigating-service-card")).toHaveLength(3);
  expect(container.querySelectorAll(".voice-orb-ring")).toHaveLength(3);
  expect(container.querySelectorAll(".abstention-card")).toHaveLength(4);
  expect(screen.getByText("Explaining why it is unsure")).toBeTruthy();
  expect(screen.getByText("Agent abstained")).toBeTruthy();
  expect(screen.getByText("Top two failure types are too close")).toBeTruthy();
  expect(screen.getByText("Writes locked")).toBeTruthy();
  expect(screen.getByText("Evidence seen")).toBeTruthy();
  expect(
    screen.getByText("Readiness probe failed: HTTP probe failed with statuscode: 404"),
  ).toBeTruthy();
  expect(screen.getByText("Paused at Investigate · abstain rule fired")).toBeTruthy();

  expect(
    screen.getByRole("progressbar", {
      name: "bad_probe classification score 0.48",
    }).getAttribute("aria-valuenow"),
  ).toBe("0.48");
  expect(
    screen.getByRole("progressbar", {
      name: "dependency_down classification score 0.41",
    }).getAttribute("aria-valuenow"),
  ).toBe("0.41");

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
  expect(container.querySelector(".workflow-step--current")?.getAttribute("aria-current")).toBe("step");
});

test("makes abstention explicit and renders no proposed fix or patch action", () => {
  renderConsole();

  expect("proposedFix" in state.incident.investigation).toBe(false);
  expect("proposalAction" in state.incident.investigation).toBe(false);
  expect(screen.getByText("No fix proposed")).toBeTruthy();
  expect(screen.getByText(/apply_fix is unavailable until a confident diagnosis/)).toBeTruthy();
  expect(
    screen.queryByRole("heading", { name: /proposed fix|patch details/i }),
  ).toBeNull();
  expect(
    screen.queryByRole("button", { name: /apply|approve|propose fix/i }),
  ).toBeNull();
});

test("exposes paused status and permitted controls to keyboard users and emits only local intents", () => {
  const intents: AbstentionConsoleIntent[] = [];
  renderConsole((intent) => {
    intents.push(intent);
  });

  expect(
    screen.getByRole("status", { name: "Investigation status: D91C0B · unsure" }),
  ).toBeTruthy();
  expect(
    screen.getByRole("list", { name: "Paused incident workflow progress" }),
  ).toBeTruthy();
  expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeTruthy();

  const mute = screen.getByRole("button", { name: "Mute microphone" });
  const hangUp = screen.getByRole("button", { name: "Hang up call" });
  const describeOrders = screen.getByRole("button", {
    name: "kubectl describe deploy/orders",
  });
  const replays = screen.getByRole("link", { name: "Replays" });

  for (const control of [mute, hangUp, describeOrders, replays]) {
    expect(control.getAttribute("tabindex")).toBeNull();
    control.focus();
    expect(document.activeElement).toBe(control);
  }

  fireEvent.click(mute);
  fireEvent.click(hangUp);
  fireEvent.click(describeOrders);
  fireEvent.click(replays);

  expect(intents).toEqual([
    { type: "toggle-mute", payload: { incidentId: "INC-1205-2241" } },
    { type: "end-call", payload: { incidentId: "INC-1205-2241" } },
    {
      type: "run-read-only-check",
      payload: { incidentId: "INC-1205-2241", checkId: "describe-orders" },
    },
    { type: "navigate", payload: { href: "#replays" } },
  ]);
});
