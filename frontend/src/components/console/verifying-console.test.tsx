import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { VerificationConsolePresentationState } from "@/lib/presentation/console-state";
import { s05LocalPresentationProvider } from "@/lib/presentation/s05-local-provider";

import { VerifyingConsole } from "./verifying-console";

afterEach(cleanup);

function createVerificationState(): VerificationConsolePresentationState {
  const baseState = s05LocalPresentationProvider.getState();

  return {
    ...baseState,
    incident: {
      ...baseState.incident,
      verification: {
        ...baseState.incident.verification,
        status: { label: "Recovery checks in progress", tone: "amber" },
        consentStatus: { label: "Voice consent recorded", tone: "blue" },
        healthChecks: [
          { label: "Rollout complete", status: "complete", value: "6.1 s" },
          { label: "SLO probe via svc/web", status: "running", value: "17 / 20 requests" },
        ],
        podRestartWindow: {
          ...baseState.incident.verification.podRestartWindow,
          status: "running",
          progressPercent: 65,
        },
        sloProbe: {
          ...baseState.incident.verification.sloProbe,
          completedRequests: 17,
          metrics: [
            { label: "Success so far", value: "16/17 · 94.1%", tone: "amber" },
            {
              label: "p95 latency",
              value: "350 ms / 500",
              tone: "amber",
              progressPercent: 70,
            },
          ],
        },
      },
    },
  };
}

test("matches the approved S05 hierarchy and marks verification as the current workflow stage", () => {
  const state = s05LocalPresentationProvider.getState();
  const { container } = render(<VerifyingConsole state={state} />);

  expect(state.workflowStage).toBe("verify");
  expect(container.querySelectorAll(".investigating-service-card")).toHaveLength(3);
  expect(container.querySelectorAll(".voice-orb-ring")).toHaveLength(3);
  expect(container.querySelectorAll(".verification-card")).toHaveLength(3);
  expect(screen.getByText("new ReplicaSet 5d458986d4 · 2/2 Ready · old pod terminating")).toBeTruthy();
  expect(screen.getByText("Reporting check results as they arrive")).toBeTruthy();
  expect(screen.getByText('◌ verify(deployment="orders") · SLO probe 13/20')).toBeTruthy();
  expect(screen.getByText("deployment.apps/orders env updated")).toBeTruthy();
  expect(screen.getByText("“Fixed” means all four pass. The model saying it is fixed does not count.")).toBeTruthy();

  const workflowSteps = Array.from(
    container.querySelectorAll(".workflow-step"),
    (step) => step.textContent,
  );
  expect(workflowSteps).toEqual([
    "✓Alert",
    "✓Call",
    "✓Investigate",
    "✓Propose",
    "✓Consent",
    "✓Apply",
    "7Verify",
  ]);
  expect(container.querySelector(".workflow-step--current")?.getAttribute("aria-current")).toBe("step");
  expect(
    screen.getByRole("progressbar", { name: "13 of 20 SLO requests complete" }).getAttribute("aria-valuenow"),
  ).toBe("13");
});

test("renders verification status, checks, and recovery metrics from presentation state", () => {
  render(<VerifyingConsole state={createVerificationState()} />);

  expect(
    screen.getByRole("status", { name: "Verification status: Recovery checks in progress" }),
  ).toBeTruthy();
  expect(
    screen.getByLabelText(
      "Health check: SLO probe via svc/web. Status: running. Value: 17 / 20 requests.",
    ),
  ).toBeTruthy();
  expect(
    screen.getByRole("progressbar", { name: "17 of 20 SLO requests complete" }).getAttribute("aria-valuenow"),
  ).toBe("17");
  expect(screen.getByText("Voice consent recorded")).toBeTruthy();
  expect(screen.getByText("17 / 20 requests")).toBeTruthy();
  expect(screen.getByText("16/17 · 94.1%")).toBeTruthy();
  expect(screen.getByText("350 ms / 500")).toBeTruthy();

  expect(
    screen.getByRole("progressbar", { name: "Pod restart window progress" }).getAttribute("aria-valuenow"),
  ).toBe("65");
  expect(
    screen.getByRole("progressbar", { name: "p95 latency threshold usage" }).getAttribute("aria-valuenow"),
  ).toBe("70");
});
