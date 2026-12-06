import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import type { ReplayConsoleIntent } from "@/lib/presentation/console-state";
import { s08LocalPresentationProvider } from "@/lib/presentation/s08-local-provider";

import { ReplayConsole } from "./replay-console";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const state = s08LocalPresentationProvider.getState();

function renderConsole(onIntent?: (intent: ReplayConsoleIntent) => void) {
  return render(<ReplayConsole onIntent={onIntent} state={state} />);
}

test("matches the approved S08 replay hierarchy, recorded runs, preview, and workflow", () => {
  const { container } = renderConsole();

  expect(state.activeView).toBe("replay");
  expect(state.workflowStage).toBe("replay");
  expect(screen.getByRole("link", { name: "Replays" }).getAttribute("aria-current")).toBe("page");
  expect(screen.getByRole("heading", { name: "Recorded runs" })).toBeTruthy();
  expect(container.querySelectorAll(".recorded-run")).toHaveLength(8);
  expect(container.querySelectorAll(".recorded-run--selected")).toHaveLength(1);
  expect(screen.getByText(/Built from/)).toBeTruthy();
  expect(screen.getByText("runs/audit.jsonl")).toBeTruthy();
  expect(screen.getByText("runs/call-*.jsonl")).toBeTruthy();
  expect(screen.getByText("Nothing here is generated.")).toBeTruthy();

  expect(screen.getByText("REPLAY · not live")).toBeTruthy();
  expect(
    screen.getByRole("heading", { name: "oomkilled · 5 Dec 2026 20:22:20" }),
  ).toBeTruthy();
  expect(
    screen.getByText(
      "Plays the recorded events through the same console screens (S03 to S06). Every screen shows the purple REPLAY badge.",
    ),
  ).toBeTruthy();
  expect(
    screen.getByRole("progressbar", {
      name: "REPLAY 00:00:13 / 00:00:35 replay progress",
    }).getAttribute("aria-valuenow"),
  ).toBe("38");
  expect(
    Array.from(container.querySelectorAll(".replay-timeline__marker span"), (marker) => marker.textContent),
  ).toEqual(["inject", "alert", "proposed + approved", "apply", "verify ✓"]);

  expect(screen.getByRole("heading", { name: "Console preview at playhead" })).toBeTruthy();
  expect(container.querySelectorAll(".replay-preview-service")).toHaveLength(3);
  expect(screen.getByRole("heading", { name: "Audit events at 20:22:33.4" })).toBeTruthy();
  expect(screen.getByText("set env CACHE_WARM_MB=16 on deploy/orders")).toBeTruthy();
  expect(screen.getByText("“haan apply kar do” → yes")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Incident progress at playhead" })).toBeTruthy();
  expect(
    Array.from(container.querySelectorAll(".replay-workflow-step"), (step) => step.textContent),
  ).toEqual(["✓Alert", "✓Call", "✓Investigate", "✓Propose", "✓Consent", "6Apply", "7Verify"]);
});

test("keeps recorded-run selection and playback controls in local read-only presentation state", () => {
  renderConsole();

  const progress = screen.getByRole("progressbar", {
    name: "REPLAY 00:00:13 / 00:00:35 replay progress",
  });
  expect(screen.getByRole("button", { name: "Set replay speed to 1×" }).getAttribute("aria-pressed")).toBe("true");

  fireEvent.click(screen.getByRole("button", { name: "Set replay speed to 2×" }));
  expect(screen.getByRole("button", { name: "Set replay speed to 2×" }).getAttribute("aria-pressed")).toBe("true");

  fireEvent.click(screen.getByRole("button", { name: "Pause replay" }));
  expect(screen.getByRole("button", { name: "Play replay" })).toBeTruthy();
  expect(screen.getByRole("status", { name: "Replay presentation state" }).textContent).toContain("2× · paused");

  fireEvent.click(screen.getByRole("button", { name: "Next replay event" }));
  expect(progress.getAttribute("aria-valuenow")).toBe("40");
  fireEvent.click(screen.getByRole("button", { name: "Previous replay event" }));
  expect(progress.getAttribute("aria-valuenow")).toBe("37.5");

  fireEvent.click(screen.getByRole("button", { name: state.replay.jumpLabel }));
  expect(progress.getAttribute("aria-valuenow")).toBe("98");

  const run = screen.getByRole("button", {
    name: "Select recorded run bad_probe, 5 Dec · smoke",
  });
  fireEvent.click(run);
  expect(run.getAttribute("aria-current")).toBe("true");
  expect(progress.getAttribute("aria-valuenow")).toBe("38");
  expect(screen.getByRole("button", { name: "Pause replay" })).toBeTruthy();
});

test("exposes named replay controls and navigation to keyboard users", () => {
  renderConsole();

  expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeTruthy();
  expect(screen.getByLabelText("Read-only replay transport controls")).toBeTruthy();

  const controls = [
    screen.getByRole("link", { name: "Replays" }),
    screen.getByRole("button", { name: "Select recorded run oomkilled, 5 Dec · 20:22" }),
    screen.getByRole("button", { name: "Set replay speed to 1×" }),
    screen.getByRole("button", { name: state.replay.jumpLabel }),
    screen.getByRole("button", { name: "Previous replay event" }),
    screen.getByRole("button", { name: "Pause replay" }),
    screen.getByRole("button", { name: "Next replay event" }),
    screen.getByRole("button", { name: state.replay.preview.fullScreenLabel }),
  ];

  for (const control of controls) {
    expect(control.getAttribute("tabindex")).toBeNull();
    control.focus();
    expect(document.activeElement).toBe(control);
  }

  expect(screen.getByRole("button", { name: "Set replay speed to 1×" }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByRole("button", { name: "Pause replay" })).toBeTruthy();
});

test("emits typed replay-only intents for local control changes", () => {
  const intents: ReplayConsoleIntent[] = [];
  renderConsole((intent) => {
    intents.push(intent);
  });

  fireEvent.click(screen.getByRole("button", { name: "Set replay speed to 0.5×" }));
  fireEvent.click(screen.getByRole("button", { name: "Pause replay" }));
  fireEvent.click(screen.getByRole("button", { name: "Play replay" }));
  fireEvent.click(screen.getByRole("button", { name: "Next replay event" }));
  fireEvent.click(screen.getByRole("button", { name: "Previous replay event" }));
  fireEvent.click(screen.getByRole("button", { name: state.replay.jumpLabel }));
  fireEvent.click(screen.getByRole("button", {
    name: "Select recorded run crashloop_config, 5 Dec · smoke",
  }));

  expect(intents).toEqual([
    {
      type: "set-replay-speed",
      payload: { replayId: "oomkilled-2026-12-05-2022", speed: 0.5 },
    },
    {
      type: "pause-replay",
      payload: { replayId: "oomkilled-2026-12-05-2022" },
    },
    {
      type: "play-replay",
      payload: { replayId: "oomkilled-2026-12-05-2022", speed: 0.5 },
    },
    {
      type: "seek-replay",
      payload: {
        replayId: "oomkilled-2026-12-05-2022",
        destination: "next-event",
        positionPercent: 40,
      },
    },
    {
      type: "seek-replay",
      payload: {
        replayId: "oomkilled-2026-12-05-2022",
        destination: "previous-event",
        positionPercent: 37.5,
      },
    },
    {
      type: "seek-replay",
      payload: {
        replayId: "oomkilled-2026-12-05-2022",
        destination: "verify",
        positionPercent: 98,
      },
    },
    {
      type: "select-replay",
      payload: { replayId: "crashloop-config-smoke" },
    },
  ]);
});

test("keeps replay controls read-only without backend calls, patch application, or live-incident mutation", () => {
  const intents: ReplayConsoleIntent[] = [];
  const fetchSpy = vi.fn();
  vi.stubGlobal("fetch", fetchSpy);
  renderConsole((intent) => {
    intents.push(intent);
  });

  expect(screen.getByText(state.replay.readOnlyNotice)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /apply patch|apply fix|approve|mutate incident/i })).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "Set replay speed to 2×" }));
  fireEvent.click(screen.getByRole("button", { name: "Pause replay" }));
  fireEvent.click(screen.getByRole("button", { name: "Next replay event" }));
  fireEvent.click(screen.getByRole("button", { name: state.replay.jumpLabel }));
  fireEvent.click(screen.getByRole("button", {
    name: "Select recorded run policy suite, 5 Dec · 20:21",
  }));
  fireEvent.click(screen.getByRole("button", { name: state.replay.preview.fullScreenLabel }));

  expect(fetchSpy).not.toHaveBeenCalled();
  expect(intents.map((intent) => intent.type)).toEqual([
    "set-replay-speed",
    "pause-replay",
    "seek-replay",
    "seek-replay",
    "select-replay",
  ]);
  expect(intents.every((intent) => !("incidentId" in intent.payload))).toBe(true);
  expect(intents.every((intent) => !("patch" in intent.payload))).toBe(true);
  expect(intents.every((intent) => !("patchHash" in intent.payload))).toBe(true);
});
