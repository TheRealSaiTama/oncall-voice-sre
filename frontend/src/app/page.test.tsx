import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S01 standby mission-control content", () => {
  render(<Home />);

  expect(
    screen.getByRole("navigation", { name: "Primary navigation" }),
  ).toBeTruthy();
  expect(screen.getByRole("link", { name: "Console" })).toHaveProperty(
    "ariaCurrent",
    "page",
  );
  expect(
    screen.getByRole("region", { name: "Shop · live service map" }),
  ).toBeTruthy();
  expect(screen.getAllByText("Healthy")).toHaveLength(3);
  expect(screen.getAllByRole("button", { name: "▶ Replay" })).toHaveLength(6);
  expect(screen.getByRole("complementary", { name: "System readiness" })).toBeTruthy();
  expect(screen.getByRole("complementary", { name: "Chaos lab" })).toBeTruthy();
  expect(
    screen.getByText(/6 of 6 healed and verified/i),
  ).toBeTruthy();
});

test("exposes named, keyboard-focusable S01 actions", () => {
  render(<Home />);

  const controls = [
    screen.getByRole("button", { name: "↺ Reset shop" }),
    ...screen.getAllByRole("button", { name: "⚡ Inject" }),
    ...screen.getAllByRole("button", { name: "Details" }),
    ...screen.getAllByRole("button", { name: "▶ Replay" }),
    screen.getByRole("button", { name: "◉ Start a test call now" }),
  ];

  expect(controls).toHaveLength(20);

  for (const control of controls) {
    control.focus();
    expect(document.activeElement).toBe(control);
  }
});
