import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { advisorApi, type AdvisorProfile as Profile, type AdvisorQuestionnaire } from "@/lib/api";

function displayValue(value: unknown, options: Array<{ value: string; label: string }>, t: (key: any) => string): string {
  if (typeof value === "boolean") return value ? t("advisorPage.yes") : t("advisorPage.no");
  if (Array.isArray(value)) return value.map((item) => options.find((option) => option.value === item)?.label ?? String(item)).join(t("advisorPage.listSeparator")) || t("advisorPage.notFilled");
  if (value == null || value === "") return t("advisorPage.notFilled");
  return options.find((option) => option.value === value)?.label ?? String(value);
}

export function AdvisorProfile() {
  const { t } = useTranslation();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [questionnaire, setQuestionnaire] = useState<AdvisorQuestionnaire | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([advisorApi.currentProfile(), advisorApi.questionnaire()])
      .then(([current, form]) => { setProfile(current); setQuestionnaire(form); })
      .catch((cause) => setError(cause instanceof Error ? cause.message : String(cause)))
      .finally(() => setLoading(false));
  }, []);

  return <main className="mx-auto max-w-3xl space-y-5 p-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-semibold">{t("advisorPage.title")}</h1>
      <Link className="rounded-md bg-primary px-4 py-2 text-primary-foreground" to="/advisor/edit">
        {profile ? t("advisorPage.editProfile") : t("advisorPage.fillProfile")}
      </Link>
    </div>
    {loading && <p>{t("advisorPage.loadingProfile")}</p>}
    {error && <p role="alert" className="text-destructive">{error}</p>}
    {!loading && !error && !profile && <p>{t("advisorPage.emptyProfile")}</p>}
    {profile && questionnaire && <>
      <p className="text-sm text-muted-foreground">{t("advisorPage.profileVersion", { version: profile.version })}</p>
      {profile.assessment && <section className="rounded-xl border p-5">
        <h2 className="mb-3 text-lg font-medium">{t("advisorPage.riskAssessment")}</h2>
        <p>{t("advisorPage.finalLevel", { level: profile.assessment.final_level })}</p>
        <p>{t("advisorPage.riskScores", { willingness: profile.assessment.willingness, capacity: profile.assessment.capacity, need: profile.assessment.need })}</p>
        {profile.assessment.reasons.length > 0 && <ul className="mt-3 list-disc ps-5">
          {profile.assessment.reasons.map((reason) => <li key={reason.code}>{reason.message}</li>)}
        </ul>}
      </section>}
      {questionnaire.steps.map((step) => <section key={step.id} className="rounded-xl border p-5">
        <h2 className="mb-3 text-lg font-medium">{step.title}</h2>
        <dl className="grid gap-3 sm:grid-cols-2">{step.fields.map((field) => {
          const ranges = profile.answers.selected_ranges as Record<string, string> | undefined;
          const value = ranges?.[field.name] ?? profile.answers[field.name];
          return <div key={field.name}><dt className="text-sm text-muted-foreground">{field.label}</dt>
            <dd className="mt-1 break-words">{displayValue(value, field.options, t)}</dd></div>;
        })}</dl>
      </section>)}
      {!profile.assessment && <p className="text-sm text-amber-700">{t("advisorPage.incompleteAssessment")}</p>}
    </>}
  </main>;
}
