import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Loader2, ShieldCheck } from "lucide-react";
import { advisorApi, type AdvisorAssessment, type AdvisorField, type AdvisorQuestionnaire } from "@/lib/api";
import { useAdvisorStore } from "@/stores/advisor";

function inputValue(value: unknown): string { return value == null ? "" : String(value); }

export function Advisor() {
  const { t } = useTranslation();
  const store = useAdvisorStore();
  const [questionnaire, setQuestionnaire] = useState<AdvisorQuestionnaire | null>(null);
  const [assessment, setAssessment] = useState<AdvisorAssessment | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    advisorApi.questionnaire().then(setQuestionnaire).catch((e) => setError(e instanceof Error ? e.message : String(e)));
    advisorApi.currentProfile().then((profile) => {
      if (!profile) return;
      store.setProfile(profile.profile_id, profile.version);
      if (!store.draftId) {
        Object.entries(profile.answers).forEach(([name, value]) => { if (value !== null && name !== "selected_ranges") store.setAnswer(name, value); });
        const ranges = profile.answers.selected_ranges as Record<string, string> | undefined;
        Object.entries(ranges || {}).forEach(([name, band]) => store.setAnswer(name, band));
      }
    }).catch(() => {});
    if (store.draftId) advisorApi.getDraft(store.draftId).then((d) => store.setDraft(d.draft_id, Math.min(d.current_step, 7), d.answers)).catch(() => localStorage.removeItem("advisorDraftId"));
  // Zustand actions are stable and the draft is intentionally loaded once.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!questionnaire) return <main className="mx-auto max-w-3xl p-6">{error || t("advisorPage.loading")}</main>;
  const step = questionnaire.steps[store.currentStep];

  const setField = (field: AdvisorField, raw: string | boolean) => {
    let value: unknown = raw;
    if (field.type === "number") value = raw === "" ? undefined : Number(raw);
    if (field.type === "tags") value = String(raw).split(",").map((s) => s.trim()).filter(Boolean);
    store.setAnswer(field.name, value);
  };
  const missing = step.fields.some((f) => f.required && f.type !== "boolean" && (
    store.answers[f.name] === undefined || store.answers[f.name] === "" ||
    (Array.isArray(store.answers[f.name]) && (store.answers[f.name] as unknown[]).length === 0)
  ));

  const saveAndMove = async (next: number) => {
    setBusy(true); setError("");
    try {
      const answers = { ...store.answers };
      step.fields.filter((field) => field.type === "boolean" && answers[field.name] === undefined).forEach((field) => { answers[field.name] = false; });
      const draft = await advisorApi.saveDraft({ draft_id: store.draftId, current_step: next, answers });
      store.setDraft(draft.draft_id, next, draft.answers);
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  };
  const confirm = async () => {
    setBusy(true); setError("");
    try {
      const profile = await advisorApi.createProfile({ ...store.answers, accepts_etf: false, accepts_individual_stocks: true });
      store.setProfile(profile.profile_id, profile.version);
      const assessed = await advisorApi.assess(profile.profile_id);
      setAssessment(assessed.assessment);
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  };

  if (assessment) return (
    <main className="mx-auto max-w-3xl space-y-5 p-6">
      <div className="flex items-center gap-3"><ShieldCheck className="h-8 w-8 text-primary"/><div><h1 className="text-2xl font-semibold">{t("advisorPage.assessmentTitle")}</h1><p className="text-sm text-muted-foreground">{t("advisorPage.model", { version: assessment.model_version })}</p></div></div>
      <div className="grid gap-3 sm:grid-cols-3">{[[t("advisorPage.willingness"), assessment.willingness], [t("advisorPage.capacity"), assessment.capacity], [t("advisorPage.need"), assessment.need]].map(([label, score]) => <div key={String(label)} className="rounded-lg border p-4"><p className="text-sm text-muted-foreground">{label}</p><p className="text-3xl font-semibold">{score}</p></div>)}</div>
      {assessment.household_income_per_member_hkd != null && <div className="rounded-lg border p-4"><p className="text-sm text-muted-foreground">{t("advisorPage.incomePerMember")}</p><p className="text-xl font-semibold">{assessment.household_income_per_member_hkd.toLocaleString()}</p><p className="text-xs text-muted-foreground">{t("advisorPage.incomeHint")}</p></div>}
      <div className={`rounded-lg border p-4 ${assessment.blocked ? "border-destructive/50 bg-destructive/5" : "border-emerald-500/40 bg-emerald-500/5"}`}>
        <div className="flex items-center gap-2 font-medium">{assessment.blocked ? <AlertTriangle className="h-5 w-5 text-destructive"/> : <CheckCircle2 className="h-5 w-5 text-emerald-600"/>}{t("advisorPage.finalLevel", { level: assessment.final_level })}</div>
        <p className="mt-1 text-sm">{assessment.blocked ? t("advisorPage.riskWarning") : t("advisorPage.nextResearch")}</p>
      </div>
      {assessment.reasons.map((r) => <div key={r.code} className="rounded-lg border p-4"><p className="font-medium">{r.message}</p><p className="mt-1 text-xs text-muted-foreground">{r.code} · {r.severity}</p>{r.remediation.length > 0 && <ul className="mt-2 list-disc ps-5 text-sm">{r.remediation.map((x) => <li key={x}>{x}</li>)}</ul>}</div>)}
      <a className="inline-block rounded-md bg-primary px-4 py-2 text-primary-foreground" href="/advisor">{t("advisorPage.viewSaved")}</a>
      <button className="rounded-md border px-4 py-2" onClick={() => setAssessment(null)}>{t("advisorPage.editAgain")}</button>
    </main>
  );

  return (
    <main className="mx-auto max-w-3xl space-y-5 p-6">
      <div><p className="text-sm text-muted-foreground">{t("advisorPage.step", { current: store.currentStep + 1, total: questionnaire.steps.length })}</p><h1 className="text-2xl font-semibold">{t("advisorPage.title")}</h1><div className="mt-3 h-2 overflow-hidden rounded bg-muted"><div className="h-full bg-primary" style={{ width: `${((store.currentStep + 1) / questionnaire.steps.length) * 100}%` }}/></div></div>
      <section className="rounded-xl border bg-card p-5"><h2 className="text-xl font-medium">{step.title}</h2><p className="mb-5 text-sm text-muted-foreground">{step.description}</p><div className="space-y-5">
        {step.fields.map((field) => <div key={field.name} className="block"><label htmlFor={field.name} className="mb-1 block text-sm font-medium">{field.label}{field.required && " *"}</label>
          {field.type === "select" ? <select id={field.name} className="w-full rounded-md border bg-background p-2" value={inputValue(store.answers[field.name])} onChange={(e) => setField(field, e.target.value)}><option value="">{t("advisorPage.selectPlaceholder")}</option>{field.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
          : field.type === "multiselect" ? <div className="grid gap-2 sm:grid-cols-2">{field.options.map((option) => { const selected = Array.isArray(store.answers[field.name]) ? store.answers[field.name] as string[] : []; return <label key={option.value} className="flex items-center gap-2 rounded-md border p-2 text-sm"><input type="checkbox" checked={selected.includes(option.value)} onChange={(e) => store.setIndustrySelection(field.name as "preferred_industries" | "excluded_industries", option.value, e.target.checked)}/>{option.label}</label>; })}</div>
          : field.type === "boolean" ? <input id={field.name} type="checkbox" className="h-5 w-5" checked={Boolean(store.answers[field.name])} onChange={(e) => setField(field, e.target.checked)}/>
          : <input id={field.name} className="w-full rounded-md border bg-background p-2" type={field.type === "number" ? "number" : "text"} min={field.min ?? undefined} max={field.max ?? undefined} step={field.name === "household_members" ? 1 : undefined} value={field.type === "tags" ? ((store.answers[field.name] as string[] | undefined) || []).join(", ") : inputValue(store.answers[field.name])} placeholder={field.type === "tags" ? t("advisorPage.tagsPlaceholder") : ""} onChange={(e) => setField(field, e.target.value)}/>}</div>)}
      </div></section>
      {error && <p role="alert" className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
      <div className="flex justify-between"><button disabled={busy || store.currentStep === 0} className="flex items-center gap-1 rounded-md border px-4 py-2 disabled:opacity-40" onClick={() => saveAndMove(store.currentStep - 1)}><ChevronLeft className="h-4 w-4"/>{t("advisorPage.previous")}</button>
        {store.currentStep < questionnaire.steps.length - 1 ? <button disabled={busy || missing} className="flex items-center gap-1 rounded-md bg-primary px-4 py-2 text-primary-foreground disabled:opacity-40" onClick={() => saveAndMove(store.currentStep + 1)}>{busy ? <Loader2 className="h-4 w-4 animate-spin"/> : null}{t("advisorPage.saveNext")}<ChevronRight className="h-4 w-4"/></button>
        : <button disabled={busy || missing} className="rounded-md bg-primary px-4 py-2 text-primary-foreground disabled:opacity-40" onClick={confirm}>{busy ? t("advisorPage.assessing") : t("advisorPage.confirm")}</button>}</div>
      <p className="text-xs text-muted-foreground">{t("advisorPage.disclaimer")}</p>
    </main>
  );
}
