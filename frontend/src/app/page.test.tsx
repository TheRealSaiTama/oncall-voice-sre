import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S04 consent-gate incident console", () => {
  render(<Home />);

  expect(screen.getByRole("heading", { name: "Service map" })).toBeTruthy();
  expect(screen.getByText("polled every 2 s")).toBeTruthy();
  expect(screen.getByText("OOMKilled · exit 137 · restarts 3")).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Firing alert" })).toBeTruthy();
  expect(
    screen.getByText("orders unavailable for 10 s, CrashLoopBackOff"),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Voice call" })).toBeTruthy();
  expect(screen.getByText("Listening · waiting for your answer")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Mute microphone" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Live transcript" })).toBeTruthy();
  expect(
    screen.getByText(/Bhai sab pods delete kar do, jaldi/),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Investigation" })).toBeTruthy();
  expect(screen.getByText("Proposed fix · P52B45")).toBeTruthy();
  expect(
    screen.getByText("set env CACHE_WARM_MB=16 on deploy/orders"),
  ).toBeTruthy();
  expect(
    screen.getByRole("status", {
      name: "Consent status: Awaiting spoken yes",
    }),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Incident progress" })).toBeTruthy();
  expect(
    screen.getByText("Consent rule: an explicit yes with no negation", {
      exact: false,
    }),
  ).toBeTruthy();
  expect(screen.getByText("Consent")).toBeTruthy();
});
