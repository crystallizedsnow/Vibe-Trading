import { create } from "zustand";

interface AdvisorState {
  draftId: string | null;
  currentStep: number;
  answers: Record<string, unknown>;
  profileId: string | null;
  profileVersion: number | null;
  setDraft: (draftId: string, step: number, answers: Record<string, unknown>) => void;
  setAnswer: (name: string, value: unknown) => void;
  setIndustrySelection: (name: "preferred_industries" | "excluded_industries", value: string, checked: boolean) => void;
  setStep: (step: number) => void;
  setProfile: (id: string, version: number) => void;
  reset: () => void;
}

export const useAdvisorStore = create<AdvisorState>((set) => ({
  draftId: localStorage.getItem("advisorDraftId"), currentStep: 0, answers: {},
  profileId: null, profileVersion: null,
  setDraft: (draftId, currentStep, answers) => { localStorage.setItem("advisorDraftId", draftId); set({ draftId, currentStep, answers }); },
  setAnswer: (name, value) => set((state) => ({ answers: { ...state.answers, [name]: value } })),
  setIndustrySelection: (name, value, checked) => set((state) => {
    const opposite = name === "preferred_industries" ? "excluded_industries" : "preferred_industries";
    const selected = Array.isArray(state.answers[name]) ? state.answers[name] as string[] : [];
    const other = Array.isArray(state.answers[opposite]) ? state.answers[opposite] as string[] : [];
    return { answers: { ...state.answers,
      [name]: checked ? [...new Set([...selected, value])] : selected.filter((item) => item !== value),
      [opposite]: checked ? other.filter((item) => item !== value) : other,
    } };
  }),
  setStep: (currentStep) => set({ currentStep }),
  setProfile: (profileId, profileVersion) => set({ profileId, profileVersion }),
  reset: () => { localStorage.removeItem("advisorDraftId"); set({ draftId: null, currentStep: 0, answers: {}, profileId: null, profileVersion: null }); },
}));
