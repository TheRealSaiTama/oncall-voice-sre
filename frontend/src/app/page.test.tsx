import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S03 investigating incident console", () => {
  render(<Home />);

  expect(screen.getByRole("heading", { name: "Service map" })).toBeTruthy();
  expect(screen.getByText("polled every 2 s")).toBeTruthy();
  expect(screen.getByText("orders-…-p7h49 CrashLoopBackOff · restarts 1")).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Firing alert" })).toBeTruthy();
  expect(
    screen.getByText("orders unavailable for 10 s, CrashLoopBackOff"),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Voice call" })).toBeTruthy();
  expect(screen.getByText("Thinking · running a tool")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Mute microphone" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Live transcript" })).toBeTruthy();
  expect(
    screen.getByText(/Namaste Neeraj. orders service down hai/),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Investigation" })).toBeTruthy();
  expect(screen.getByText("① Evidence collected")).toBeTruthy();
  expect(screen.getByText("② Failure type · SIE GLiClass")).toBeTruthy();
  expect(screen.getByText("⑥ Proposed fix")).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Incident progress" })).toBeTruthy();
  expect(screen.getByText("Writes are locked until you say yes", { exact: false })).toBeTruthy();
  expect(screen.getByText("Investigate")).toBeTruthy();
});
