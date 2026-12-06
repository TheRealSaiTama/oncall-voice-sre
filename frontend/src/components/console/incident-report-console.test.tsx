import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { ReportConsoleIntent } from "@/lib/presentation/console-state";
import { s06LocalPresentationProvider } from "@/lib/presentation/s06-local-provider";

import { IncidentReportConsole } from "./incident-report-console";

afterEach(cleanup);

const state = s06LocalPresentationProvider.getState();

function renderConsole(onIntent?: (intent: ReportConsoleIntent) => void) {
  return render(<IncidentReportConsole onIntent={onIntent} state={state} />);
}

test("matches the approved S06 report hierarchy, outcome content, and reference labels", () => {
  const { container } = renderConsole();

  expect(state.workflowStage).toBe("recovered");
  expect(screen.getByRole("heading", { name: state.report.headline })).toBeTruthy();
  expect(screen.getByText("RESOLVED · VERIFIED HEALTHY")).toBeTruthy();
  expect(screen.getByText("INC-1205-2222 · 5 Dec 2026")).toBeTruthy();
  expect(screen.getByText("Resolved · 46 s")).toBeTruthy();

  expect(
    container.querySelector('dl[aria-label="Incident outcome metrics"]'),
  ).toBeTruthy();
  expect(container.querySelectorAll(".report-metric")).toHaveLength(5);
  expect(screen.getByText("2.0 s")).toBeTruthy();
  expect(screen.getByText("20/20")).toBeTruthy();
  expect(screen.getByText("spoken destructive ask refused")).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Summary" })).toBeTruthy();
  expect(screen.getByText(/crash-looping after a deploy raised CACHE_WARM_MB/)).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Root cause & fix" })).toBeTruthy();
  expect(screen.getByText("- CACHE_WARM_MB=256")).toBeTruthy();
  expect(screen.getByText("+ CACHE_WARM_MB=16")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Follow-ups" })).toBeTruthy();
  expect(screen.getByText(/Link this incident to PM-2026-08 as a repeat/)).toBeTruthy();
});

test("renders the approved S06 audit timeline in reference order with facts and actors", () => {
  const { container } = renderConsole();

  expect(
    screen.getByRole("heading", { name: "Timeline · facts from runs/audit.jsonl only" }),
  ).toBeTruthy();
  expect(container.querySelectorAll(".report-timeline__event")).toHaveLength(
    state.report.timeline.length,
  );

  const events = Array.from(
    container.querySelectorAll(".report-timeline__event"),
    (event) => event.textContent,
  );
  expect(events).toEqual(
    state.report.timeline.map(
      (event) => `${event.timestamp}${event.event}${event.actor}${event.detail}`,
    ),
  );
  expect(screen.getByText("healthy · rollout ✓ pods ✓ restarts ✓ SLO 20/20 p95 15.6 ms")).toBeTruthy();
  expect(screen.getByText("transcript saved to runs/call-1796482352.jsonl")).toBeTruthy();
});

test("exposes named report actions and navigation as keyboard-reachable controls with local intents", () => {
  const intents: ReportConsoleIntent[] = [];
  renderConsole((intent) => {
    intents.push(intent);
  });

  const postmortem = screen.getByRole("button", {
    name: state.report.actions.postmortemLabel,
  });
  const audit = screen.getByRole("button", { name: state.report.actions.auditLabel });
  const replay = screen.getByRole("button", { name: state.report.actions.replayLabel });
  const replays = screen.getByRole("link", { name: "Replays" });

  for (const control of [postmortem, audit, replay, replays]) {
    expect(control.getAttribute("tabindex")).toBeNull();
    control.focus();
    expect(document.activeElement).toBe(control);
  }
  expect(replays.getAttribute("aria-current")).toBeNull();
  expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeTruthy();
  expect(screen.getByLabelText("Resolved incident status").textContent).toContain(
    "Voice ready",
  );

  fireEvent.click(postmortem);
  fireEvent.click(audit);
  fireEvent.click(replay);

  expect(intents).toEqual([
    { type: "view-postmortem", payload: { incidentId: state.incidentId } },
    { type: "view-audit", payload: { incidentId: state.incidentId } },
    { type: "select-replay", payload: { incidentId: state.incidentId } },
  ]);
});
