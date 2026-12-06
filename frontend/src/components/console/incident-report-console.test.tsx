import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { ReportConsoleIntent } from "@/lib/presentation/console-state";
import { s06LocalPresentationProvider } from "@/lib/presentation/s06-local-provider";

import { IncidentReportConsole } from "./incident-report-console";

afterEach(cleanup);

test("emits local presentation intents for postmortem, audit, and replay actions", () => {
  const intents: ReportConsoleIntent[] = [];
  const state = s06LocalPresentationProvider.getState();

  render(
    <IncidentReportConsole
      onIntent={(intent) => {
        intents.push(intent);
      }}
      state={state}
    />,
  );

  const postmortem = screen.getByRole("button", {
    name: state.report.actions.postmortemLabel,
  });
  const audit = screen.getByRole("button", { name: state.report.actions.auditLabel });
  const replay = screen.getByRole("button", { name: state.report.actions.replayLabel });

  expect(postmortem.getAttribute("type")).toBe("button");
  expect(audit.getAttribute("type")).toBe("button");
  expect(replay.getAttribute("type")).toBe("button");

  fireEvent.click(postmortem);
  fireEvent.click(audit);
  fireEvent.click(replay);

  expect(intents).toEqual([
    { type: "view-postmortem", payload: { incidentId: state.incidentId } },
    { type: "view-audit", payload: { incidentId: state.incidentId } },
    { type: "select-replay", payload: { incidentId: state.incidentId } },
  ]);
});
