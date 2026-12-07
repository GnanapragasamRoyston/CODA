import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Home from "@/app/page";

describe("page d'accueil", () => {
  it("présente CODA et son but", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { level: 1, name: "CODA" })).toBeInTheDocument();
    expect(screen.getByText(/langue des signes française/i)).toBeInTheDocument();
  });

  it("cite et remercie Laura Jauvert (licence CC BY de ses vidéos)", () => {
    render(<Home />);
    expect(screen.getByText(/merci à laura jauvert/i)).toBeInTheDocument();
  });

  it("annonce honnêtement que c'est un prototype en construction", () => {
    render(<Home />);
    expect(screen.getByText(/prototype en construction/i)).toBeInTheDocument();
  });
});
