import { act, fireEvent, render, screen } from "@testing-library/react";

import { LoadingIndicator } from "./LoadingIndicator";
import { PROGRESS_STATES } from "./Progress";

describe("LoadingIndicator help messages", () => {
  beforeEach(() => {
    jest.useFakeTimers();
    jest.spyOn(Math, "random").mockReturnValue(0.99);
  });

  afterEach(() => {
    jest.restoreAllMocks();
    jest.useRealTimers();
  });

  function nextMessage() {
    act(() => {
      jest.advanceTimersByTime(6000);
    });
  }

  it("keeps the message while the pointer is over it", () => {
    render(<LoadingIndicator progressState={PROGRESS_STATES.BUILDING} />);
    const link = screen.getByRole("link");
    const message = link.closest("p");

    fireEvent.mouseOver(message);
    nextMessage();
    expect(link).toBeInTheDocument();

    fireEvent.mouseOut(message, { relatedTarget: document.body });
    nextMessage();
    expect(link).not.toBeInTheDocument();
  });

  it("keeps the focused link after the pointer leaves", () => {
    const { rerender } = render(
      <LoadingIndicator progressState={PROGRESS_STATES.BUILDING} />,
    );
    const link = screen.getByRole("link");
    const message = link.closest("p");

    fireEvent.mouseOver(message);
    link.focus();
    rerender(<LoadingIndicator progressState={PROGRESS_STATES.PUSHING} />);
    fireEvent.mouseOut(message, { relatedTarget: document.body });
    nextMessage();
    expect(link).toHaveFocus();

    link.blur();
    nextMessage();
    expect(link).not.toBeInTheDocument();
  });
});
