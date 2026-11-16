import { create } from "zustand";

interface AdvisorState {
  draftId: string | null;
  currentStep: number;
  answers: Record<string, unknown>;
  profileId: string | null;
  profileVersion: number | null;
  setDraft: (draftId: string, step: number, answers: Record<string, unknown>) => void;
  setAnswer: (name: string, value: unknown) => void;
  setStep: (step: number) => void;
  setProfile: (id: string, version: number) => void;
  reset: () => void;
}

export const useAdvisorStore = create<AdvisorState>((set) => ({
  draftId: localStorage.getItem("advisorDraftId"), currentStep: 0, answers: {},
  profileId: null, profileVersion: null,
  setDraft: (draftId, currentStep, answers) => { localStorage.setItem("advisorDraftId", draftId); set({ draftId, currentStep, answers }); },
  setAnswer: (name, value) => set((state) => ({ answers: { ...state.answers, [name]: value } })),
  setStep: (currentStep) => set({ currentStep }),
  setProfile: (profileId, profileVersion) => set({ profileId, profileVersion }),
  reset: () => { localStorage.removeItem("advisorDraftId"); set({ draftId: null, currentStep: 0, answers: {}, profileId: null, profileVersion: null }); },
}));
