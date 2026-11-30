import { useEffect, useState } from "react";
import { Link } from "react-router";
import { advisorApi, type AdvisorProfile as Profile, type AdvisorQuestionnaire } from "@/lib/api";

function displayValue(value: unknown, options: Array<{ value: string; label: string }>): string {
  if (typeof value === "boolean") return value ? "是" : "否";
  if (Array.isArray(value)) return value.map((item) => options.find((option) => option.value === item)?.label ?? String(item)).join("、") || "未填写";
  if (value == null || value === "") return "未填写";
  return options.find((option) => option.value === value)?.label ?? String(value);
}

export function AdvisorProfile() {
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
      <h1 className="text-2xl font-semibold">港股投资画像</h1>
      <Link className="rounded-md bg-primary px-4 py-2 text-primary-foreground" to="/advisor/edit">
        {profile ? "修改画像" : "填写画像"}
      </Link>
    </div>
    {loading && <p>正在加载画像…</p>}
    {error && <p role="alert" className="text-destructive">{error}</p>}
    {!loading && !error && !profile && <p>尚未填写画像。填写并完成风险评估后，可在这里查看。</p>}
    {profile && questionnaire && <>
      <p className="text-sm text-muted-foreground">画像版本 v{profile.version}</p>
      {profile.assessment && <section className="rounded-xl border p-5">
        <h2 className="mb-3 text-lg font-medium">风险评估</h2>
        <p>风险等级：{profile.assessment.final_level}</p>
        <p>风险意愿：{profile.assessment.willingness} · 风险能力：{profile.assessment.capacity} · 风险需求：{profile.assessment.need}</p>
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
            <dd className="mt-1 break-words">{displayValue(value, field.options)}</dd></div>;
        })}</dl>
      </section>)}
      {!profile.assessment && <p className="text-sm text-amber-700">画像尚未完成风险评估，请点击“修改画像”完成。</p>}
    </>}
  </main>;
}
