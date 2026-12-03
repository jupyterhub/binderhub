import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { App } from "./App";
import { memoryLocation } from "wouter/memory-location";

test("render Homepage", () => {
  render(<App />);
  expect(
    screen.queryByText(
      /Turn a Git repo into a collection of interactive notebooks/,
    ),
  ).toBeInTheDocument();
});

test("uses the configured badge base URL for sharing", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.type(
    screen.getByRole("textbox", { name: "Enter repository URL" }),
    "teaching/notes",
  );

  const shareUrl = "https://public.example/binder/v2/gh/teaching/notes/HEAD";
  expect(screen.getByTestId("launch-url")).toHaveTextContent(shareUrl);
  await user.click(
    screen.getByText("show", { selector: '[aria-controls="badge-container"]' }),
  );
  expect(
    screen.getByText(
      `[![Binder](https://public.example/binder/badge_logo.svg)](${shareUrl})`,
    ),
  ).toBeVisible();
});

test("render About page", () => {
  const { hook } = memoryLocation({ path: "/about" });
  render(<App routerHook={hook} />);
  expect(screen.queryByText(/This is the about message/)).toBeInTheDocument();
  expect(screen.queryByText(/v123.456/)).toBeInTheDocument();
});

test("render Not Found page", () => {
  const { hook } = memoryLocation({ path: "/not-found" });
  render(<App routerHook={hook} />);
  expect(screen.queryByText(/Not Found/)).toBeInTheDocument();
});

test("renders loading page", () => {
  const { hook } = memoryLocation({ path: "/v2/gh/user/repo/main" });
  render(<App routerHook={hook} />);
  expect(screen.queryByText(/Launching your Binder/)).toBeInTheDocument();
});

test("renders loading page with trailing slash", () => {
  const { hook } = memoryLocation({ path: "/v2/gh/user/repo/main/" });
  render(<App routerHook={hook} />);
  expect(screen.queryByText(/Launching your Binder/)).toBeInTheDocument();
});

test("renders error for misconfigured repo", () => {
  const { hook } = memoryLocation({ path: "/v2/gh/userrep/main/" });
  render(<App routerHook={hook} />);
  expect(screen.queryByText(/Not Found/)).toBeInTheDocument();
});

test("renders loading page with trailing slash", () => {
  const { hook } = memoryLocation({
    path: "/v2/zenodo/10.5281/zenodo.3242074/",
  });
  render(<App routerHook={hook} />);
  expect(screen.queryByText(/Launching your Binder/)).toBeInTheDocument();
});
