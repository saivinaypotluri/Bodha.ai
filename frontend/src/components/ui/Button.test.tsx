import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Button } from "./Button";

describe("Button", () => {
  it("renders children", () => {
    render(<Button>Hi</Button>);
    expect(screen.getByRole("button", { name: "Hi" })).toBeInTheDocument();
  });
});
