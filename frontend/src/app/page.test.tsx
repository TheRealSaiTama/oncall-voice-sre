import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S02 incoming-call overlay and alert details", () => {
  render(<Home />);

  expect(
    screen.getByRole("alertdialog", { name: "OnCall SRE is calling…" }),
  ).toBeTruthy();
  expect(screen.getByText("P1 · INCOMING CALL · 20:22:31")).toBeTruthy();
  expect(screen.getByText("orders")).toBeTruthy();
  expect(screen.getByText(/unavailable for 10 s · CrashLoopBackOff/)).toBeTruthy();
  expect(screen.getByText("1/2 pods ready")).toBeTruthy();
  expect(screen.getByText("restarts 1")).toBeTruthy();
  expect(
    screen.getByText("last change: “perf: warm cache 256 MiB for sale”"),
  ).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "Accept" }).getAttribute("href"),
  ).toBe("/client");
  expect(
    screen.getByText(/Accept opens the existing voice client in this tab/),
  ).toBeTruthy();
  expect(
    screen.getByText(/Decline keeps the alert open; the agent will not act without you/),
  ).toBeTruthy();
});
