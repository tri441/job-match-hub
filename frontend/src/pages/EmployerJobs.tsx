import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";
import { BackButton, toast } from "../ui";

type Job = { id?: number; title: string; company: string; location: string; salary_million_vnd: number; min_years: number; skills: string[]; description: string; deadline?: string | null; contact_email?: string | null; contact_phone?: string; status?: string; hidden?: boolean; indexed?: boolean };
const BLANK: Job = { title: "", company: "", location: "", salary_million_vnd: 0, min_years: 0, skills: [], description: "" };

export default function EmployerJobs() {
  const { t } = useTranslation();
  const go = useNavigate();
  const [data, setData] = useState<{ verified: boolean; jobs: Job[] }>();
  const [editing, setEditing] = useState<Job>();
  const [error, setError] = useState("");
  const fail = useCallback((e: Error) => (e.message === "not_logged_in" ? go("/login") : setError(e.message)), [go]);
  const load = useCallback(() => api("/employer/jobs").then(setData).catch(fail), [fail]);
  useEffect(() => { load(); }, [load]);
  const indexing = data?.jobs.some((j) => !j.indexed);
  useEffect(() => {
    if (!indexing) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [indexing, load]);

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    const body = { ...f, deadline: f.deadline || null, contact_email: f.contact_email || null, salary_million_vnd: Number(f.salary_million_vnd), min_years: Number(f.min_years), skills: f.skills.split("\n").map((s) => s.trim()).filter(Boolean) };
    api(editing!.id ? `/employer/jobs/${editing!.id}` : "/employer/jobs", body, editing!.id ? "PUT" : "POST")
      .then(() => { setEditing(undefined); toast("jobPosted"); return load(); }).catch((e: Error) => { toast(e.message); fail(e); });
  }

  const input = (name: "title" | "company" | "location", label: string, required = true) =>
    <label>{t(label)}<input name={name} required={required} maxLength={name === "location" ? 100 : 150} defaultValue={editing![name]} /></label>;
  const number = (name: "salary_million_vnd" | "min_years", label: string, max: number) =>
    <label>{t(label)}<input name={name} type="number" required min={0} max={max} defaultValue={editing![name]} /></label>;

  return (
    <main className="wide">
      <BackButton to="/" />
      <h1>{t("myJobs")}</h1>
      {data && !data.verified && <p className="draft">{t("unverified")}</p>}
      {error && <p className="error" role="alert">{t(error)}</p>}
      {editing ? (
        <form key={editing.id ?? "new"} onSubmit={submit}>
          {input("title", "jobTitle")}{input("company", "company")}{input("location", "jobLocation", false)}
          {number("salary_million_vnd", "jobSalary", 10000)}{number("min_years", "jobYears", 60)}
          <label>{t("jobSkills")}<textarea name="skills" rows={5} required defaultValue={editing.skills.join("\n")} /></label>
          <label>{t("description")}<textarea name="description" rows={7} required maxLength={5000} defaultValue={editing.description} /></label>
          <label>{t("deadline")}<input name="deadline" type="date" defaultValue={editing.deadline ?? ""} /></label>
          <label>{t("contactEmail")}<input name="contact_email" type="email" defaultValue={editing.contact_email ?? ""} /></label>
          <label>{t("contactPhone")}<input name="contact_phone" maxLength={20} defaultValue={editing.contact_phone ?? ""} /></label>
          <p className="muted">{t("contactHint")}</p>
          <button>{t("submitJob")}</button>
          <button type="button" className="ghost" onClick={() => setEditing(undefined)}>{t("cancel")}</button>
        </form>
      ) : (
        <>
          <button onClick={() => setEditing(BLANK)}>{t("postJob")}</button>
          {data?.jobs.length === 0 && <p>{t("empty")}</p>}
          {data?.jobs.map((j) => (
            <article key={j.id}>
              <div>
                <h2>{j.title}</h2>
                <p className="muted">{j.company} · {t(j.status === "open" ? "statusOpen" : "statusClosed")}{j.hidden && ` · ${t("report_hidden")}`}{!j.indexed && ` · ${t("indexing")}`}</p>
                {data.verified && j.status === "open" && !j.hidden && <p><Link to={`/employer/jobs/${j.id}/candidates`}>{t("suggested")}</Link></p>}
                <button onClick={() => setEditing(j)}>{t("editJob")}</button>{" "}
                <button onClick={() => api(`/employer/jobs/${j.id}/status`, { status: j.status === "open" ? "closed" : "open" }, "PUT").then(load).then(() => toast("done")).catch((e: Error) => { toast(e.message); fail(e); })}>
                  {t(j.status === "open" ? "closeJob" : "reopenJob")}
                </button>
              </div>
            </article>
          ))}
        </>
      )}
    </main>
  );
}
