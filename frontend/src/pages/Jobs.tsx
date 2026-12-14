import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";

type Part = { key: string; status: string; points: number; max: number };
type Score = { total: number; parts: Part[]; matched: string[]; missing: string[] };
type Job = { id: number; title: string; company: string; location: string; salary: number; min_years: number; skills: string[]; description: string; saved: boolean; closed: boolean; score: Score | null };
type Data = { has_profile: boolean; pending: boolean; jobs: Job[] };

function useJobs(path: string) {
  const go = useNavigate();
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const fail = useCallback((e: Error) => (e.message === "not_logged_in" ? go("/login") : setError(e.message)), [go]);
  const load = useCallback(() => api(path).then(setData).catch(fail), [path, fail]);
  useEffect(() => { load(); }, [load]);
  const pending = data?.pending;
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => api(`${path}?record=false`).then(setData).catch(fail), 3000);
    return () => clearInterval(timer);
  }, [pending, path, fail]);
  // Update in place so that saving does not record another job view.
  const toggle = (job: Job) => api(`/jobs/${job.id}/save`, undefined, job.saved ? "DELETE" : "PUT")
    .then(() => setData((d) => d && { ...d, jobs: d.jobs.map((j) => (j.id === job.id ? { ...j, saved: !j.saved } : j)) })).catch(fail);
  const addSkill = (jobId: number, skill: string) => {
    setError("");
    return api(`/jobs/${jobId}/skills`, { skill }).then(() => api(`${path}?record=false`)).then(setData).catch(fail);
  };
  return { data, error, toggle, addSkill };
}

function Ring({ value }: { value: number }) {
  return (
    <svg className="ring" viewBox="0 0 40 40" role="img" aria-label={`${value}%`}>
      <circle cx="20" cy="20" r="17" />
      <circle className="arc" cx="20" cy="20" r="17" pathLength="100" strokeDasharray="100" strokeDashoffset={100 - value} transform="rotate(-90 20 20)" />
      <text x="20" y="24">{value}%</text>
    </svg>
  );
}

function ReportForm({ jobId }: { jobId: number }) {
  const { t } = useTranslation();
  const [message, setMessage] = useState("");
  return (
    <details>
      <summary>{t("reportJob")}</summary>
      <form onSubmit={(e) => {
        e.preventDefault();
        api(`/jobs/${jobId}/report`, Object.fromEntries(new FormData(e.currentTarget))).then(() => setMessage("reported")).catch((err: Error) => setMessage(err.message));
      }}>
        <label>{t("reason")}<select name="reason">{["fraud", "misleading", "discrimination", "inappropriate", "other"].map((r) => <option key={r} value={r}>{t(`reason_${r}`)}</option>)}</select></label>
        <label>{t("reportDetail")}<textarea name="detail" rows={3} maxLength={1000} /></label>
        <button>{t("sendReport")}</button>
      </form>
      {message && <p role="status">{t(message)}</p>}
    </details>
  );
}

function Card({ job, toggle, full }: { job: Job; toggle: (j: Job) => void; full?: boolean }) {
  const { t } = useTranslation();
  return (
    <article>
      {job.score && <Ring value={job.score.total} />}
      <div>
        {full ? <h1>{job.title}</h1> : <h2><Link to={`/jobs/${job.id}`}>{job.title}</Link></h2>}
        <p className="muted">{job.closed && <strong>{t("statusClosed")} · </strong>}{job.company} · {job.location} · {job.salary ? `${job.salary} ${t("million")}` : t("negotiable")}</p>
        <button onClick={() => toggle(job)} aria-pressed={job.saved}>{t(job.saved ? "unsaveJob" : "saveJob")}</button>
        {job.saved && !full && <> <Link to={`/jobs/${job.id}#similar`}>{t("viewSimilar")}</Link></>}
      </div>
    </article>
  );
}

export function JobList() {
  const { t } = useTranslation();
  const tab = useLocation().hash.slice(1) || "recommended";
  const { data, error, toggle } = useJobs("/jobs");
  if (!data) return <main className="wide">{error && <p role="alert">{t(error)}</p>}</main>;
  const open = data.jobs.filter((j) => !j.closed);
  const ranked = [...open].sort((a, b) => (b.score?.total ?? 0) - (a.score?.total ?? 0));
  const shown = tab === "saved" ? data.jobs.filter((j) => j.saved) : tab === "all" ? open : ranked.slice(0, 10);
  return (
    <main className="wide">
      <nav>{[["recommended", "recommended"], ["all", "all"], ["saved", "savedJobs"]].map(([id, label]) =>
        <Link key={id} to={`#${id}`} aria-current={tab === id ? "page" : undefined}>{t(label)}</Link>)}</nav>
      {!data.has_profile && <p className="draft">{t("noProfile")} <Link to="/profile">{t("profile")}</Link></p>}
      {data.pending && <p className="draft">{t("analysing")}</p>}
      {error && <p className="error" role="alert">{t(error)}</p>}
      {shown.length === 0 && <p>{t("empty")}</p>}
      {shown.map((j) => <Card key={j.id} job={j} toggle={toggle} />)}
    </main>
  );
}

type Similar = { pending: boolean; jobs: { id: number; title: string; company: string; location: string; salary: number }[] };

function SimilarJobs({ jobId }: { jobId: string }) {
  const { t } = useTranslation();
  const { hash } = useLocation();
  const [data, setData] = useState<Similar>();
  const [error, setError] = useState("");
  useEffect(() => { api(`/jobs/${jobId}/similar`).then(setData).catch((e: Error) => setError(e.message)); }, [jobId]);
  useEffect(() => { if (data && hash === "#similar") document.getElementById("similar")?.scrollIntoView(); }, [data, hash]);
  return (
    <section id="similar">
      <h2>{t("similarJobs")}</h2>
      {error && <p className="error" role="alert">{t(error)}</p>}
      {data?.pending && <p className="draft">{t("similarPending")}</p>}
      {data && !data.pending && data.jobs.length === 0 && <p>{t("empty")}</p>}
      <ul>{data?.jobs.map((j) => (
        <li key={j.id}><Link to={`/jobs/${j.id}`}>{j.title}</Link>
          <span className="muted"> · {j.company} · {j.location} · {j.salary ? `${j.salary} ${t("million")}` : t("negotiable")}</span></li>
      ))}</ul>
    </section>
  );
}

// The key gives each posting fresh state when moving between similar jobs.
export function JobDetail() {
  const { id } = useParams();
  return <Detail key={id} id={id!} />;
}

function Detail({ id }: { id: string }) {
  const { t } = useTranslation();
  const { hash } = useLocation();
  useEffect(() => { if (!hash) window.scrollTo(0, 0); }, [hash]);
  const { data, error, toggle, addSkill } = useJobs(`/jobs/${id}`);
  const job = data?.jobs[0];
  return (
    <main className="wide">
      <Link to="/jobs">← {t("recommended")}</Link>
      {error && <p className="error" role="alert">{t(error)}</p>}
      {job && <>
        <Card job={job} toggle={toggle} full />
        <p>{job.description}</p>
        <p>{t("minYears")}: {job.min_years}</p>
        {job.score && <section>
          <h2>{t("why")}</h2>
          {data.pending && <p className="draft">{t("analysing")}</p>}
          {job.score.parts.map((p) => (
            <div key={p.key}>
              <label>{t(`${p.key}Part`)}: {p.points}/{p.max}<meter min={0} max={p.max || 1} value={p.points} /></label>
              {p.status !== "ok" && <p className="muted">{t(p.status === "pending" ? "analysing" : p.status)}</p>}
              {p.key === "skills" && <p>
                {t("matched")} ({job.score!.matched.length}/{job.skills.length}): {job.score!.matched.join(", ") || "—"}<br />
                {t("missing")}: {job.score!.missing.join(", ") || "—"}
              </p>}
            </div>
          ))}
        </section>}
        <section>
          <h2>{t("skillGap")}</h2>
          {!job.score ? <p>{t("gapNoProfile")} <Link to="/profile">{t("profile")}</Link></p>
            : job.score.missing.length === 0 ? <p>{t("noGap")}</p> : <>
              <p className="muted">{t("gapHint")}</p>
              <ul className="gap">{job.score.missing.map((skill) => (
                <li key={skill}><strong>{skill}</strong> <button onClick={() => addSkill(job.id, skill)}>{t("haveSkill")}</button></li>
              ))}</ul>
            </>}
        </section>
        <SimilarJobs jobId={id} />
        <ReportForm jobId={job.id} />
      </>}
    </main>
  );
}
