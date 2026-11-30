import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdvisorProfile } from "../AdvisorProfile";

const { currentProfile } = vi.hoisted(() => ({ currentProfile: vi.fn() }));
vi.mock("@/lib/api", () => ({ advisorApi: {
  currentProfile,
  questionnaire: vi.fn().mockResolvedValue({ steps: [
    { id: "amount", title: "投资金额", fields: [
      { name: "investable_amount_hkd", label: "可投资金额（港币）", options: [] },
    ] },
  ] }),
} }));

describe("Advisor profile view", () => {
  beforeEach(() => currentProfile.mockReset());

  it("links an empty profile to the separate questionnaire", async () => {
    currentProfile.mockResolvedValue(null);
    render(<MemoryRouter><AdvisorProfile /></MemoryRouter>);
    expect(await screen.findByText(/尚未填写画像/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "填写画像" })).toHaveAttribute("href", "/advisor/edit");
  });

  it("shows saved values without opening the questionnaire", async () => {
    currentProfile.mockResolvedValue({ version: 2, answers: { investable_amount_hkd: 10000 }, assessment: null });
    render(<MemoryRouter><AdvisorProfile /></MemoryRouter>);
    expect(await screen.findByText("10000")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "修改画像" })).toHaveAttribute("href", "/advisor/edit");
  });
});
