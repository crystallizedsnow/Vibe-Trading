import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Advisor } from "../Advisor";
import { useAdvisorStore } from "@/stores/advisor";

const { saveDraft } = vi.hoisted(() => ({ saveDraft: vi.fn() }));
vi.mock("@/lib/api", () => ({ advisorApi: {
  questionnaire: vi.fn().mockResolvedValue({ schema_version: "v1", steps: [
    { id: "one", title: "基本情况", description: "说明", fields: [{ name: "age_band", type: "select", label: "年龄范围", required: true, options: [{ value: "30-44", label: "30-44" }] }] },
    { id: "two", title: "收入", description: "说明", fields: [{ name: "annual_income_usd", type: "number", label: "年收入（美元）", required: true, options: [] }] },
  ] }),
  getDraft: vi.fn(), saveDraft,
  currentProfile: vi.fn().mockResolvedValue(null),
  createProfile: vi.fn(), assess: vi.fn(),
}}));

describe("Advisor profile wizard", () => {
  beforeEach(() => {
    localStorage.clear(); saveDraft.mockReset();
    useAdvisorStore.getState().reset();
    saveDraft.mockResolvedValue({ draft_id: "d1", current_step: 1, answers: { age_band: "30-44" } });
  });

  it("loads schema, validates the step, and autosaves before advancing", async () => {
    const user = userEvent.setup(); render(<Advisor />);
    expect(await screen.findByText("基本情况")).toBeInTheDocument();
    const next = screen.getByRole("button", { name: /保存并继续/ });
    expect(next).toBeDisabled();
    await user.selectOptions(screen.getByLabelText(/年龄范围/), "30-44");
    await user.click(next);
    await waitFor(() => expect(saveDraft).toHaveBeenCalledWith(expect.objectContaining({ current_step: 1, answers: { age_band: "30-44" } })));
    expect(await screen.findByText("收入")).toBeInTheDocument();
  });

  it("moves an industry between preferred and excluded selections", () => {
    const store = useAdvisorStore.getState();
    store.setIndustrySelection("excluded_industries", "technology", true);
    store.setIndustrySelection("preferred_industries", "technology", true);
    expect(useAdvisorStore.getState().answers.preferred_industries).toEqual(["technology"]);
    expect(useAdvisorStore.getState().answers.excluded_industries).toEqual([]);
  });
});
