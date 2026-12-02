import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SantaWalker } from "./SantaWalker";

describe("SantaWalker", () => {
  it("is decorative only: hidden from assistive technology", () => {
    render(<SantaWalker />);
    const santa = screen.getByTestId("santa-walker");
    expect(santa).toHaveAttribute("aria-hidden", "true");
    expect(santa.querySelector("svg")).toHaveAttribute("focusable", "false");
  });

  it("defaults to a small Santa crossing in 15 seconds", () => {
    render(<SantaWalker />);
    const style = screen.getByTestId("santa-walker").style;
    expect(style.getPropertyValue("--santa-size")).toBe("28px");
    expect(style.getPropertyValue("--santa-duration")).toBe("15s");
    expect(style.getPropertyValue("--santa-bottom")).toBe("6px");
  });

  it("accepts size, duration and bottom offset", () => {
    render(<SantaWalker size={25} duration={20} bottom={10} />);
    const style = screen.getByTestId("santa-walker").style;
    expect(style.getPropertyValue("--santa-size")).toBe("25px");
    expect(style.getPropertyValue("--santa-duration")).toBe("20s");
    expect(style.getPropertyValue("--santa-bottom")).toBe("10px");
  });
});
