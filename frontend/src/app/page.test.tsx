import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S06 incident-report console", () => {
  render(<Home />);

  expect(
    screen.getByRole("heading", {
      name: "orders OOMKilled after cache warm-up bump, reverted by voice-approved fix",
    }),
  ).toBeTruthy();
  expect(screen.getByText("RESOLVED · VERIFIED HEALTHY")).toBeTruthy();
  expect(screen.getByText("Resolved · 46 s")).toBeTruthy();
  expect(
    screen.getByRole("heading", {
      name: "Timeline · facts from runs/audit.jsonl only",
    }),
  ).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Root cause & fix" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "▶ Replay incident" })).toBeTruthy();
});
