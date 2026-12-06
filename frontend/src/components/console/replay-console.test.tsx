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

test("keeps recorded-run selection and playback controls in local read-only presentation state", () => {
  renderConsole();

  const progress = screen.getByRole("progressbar", {
    name: "REPLAY 00:00:13 / 00:00:35 replay progress",
  });
  expect(progress.getAttribute("aria-valuenow")).toBe("38");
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

test("keeps replay controls isolated from live incidents, patches, and backend services", () => {
  const intents: ReplayConsoleIntent[] = [];
  const fetchSpy = vi.fn();
  vi.stubGlobal("fetch", fetchSpy);
  renderConsole((intent) => {
    intents.push(intent);
  });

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
