import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";
import { BackButton, Bar, toast } from "../ui";
import { CATEGORIES } from "../categories";
import Pagination from "../components/Pagination";
import LocationIllustration from "../components/LocationIllustration";
import ScoreBreakdown, { Explanation } from "../components/ScoreBreakdown";

type RelatedSkill = { skill: string; group: string; for_missing: string[] };
type RelatedSkills = { already_have: RelatedSkill[]; learn_next: RelatedSkill[] };
type JobExplanation = Explanation & { related_skills?: RelatedSkills };
type Part = { key: string; status: string; points: number; max: number };
type Score = { total: number; parts: Part[]; matched: string[]; missing: string[] };
type Job = { id: number; title: string; company: string; location: string; salary: number; min_years: number; skills: string[]; description: string; deadline: string | null; saved: boolean; closed: boolean; score: Score | null; explanation?: JobExplanation; contact_email?: string | null; contact_phone?: string };
type Facets = { cities: string[]; skills: string[] };
type Data = { role: string | null; has_profile: boolean; pending: boolean; total?: number; limit?: number; offset?: number; facets?: Facets; jobs: Job[] };
type SkillAddResult = { skill: string; added: boolean; base_total: number; new_total: number; delta: number; pending: boolean; cosine_held_constant: boolean };

function useJobs(path: string) {
  const go = useNavigate();
  const here = useLocation();
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const [skillNotice, setSkillNotice] = useState<SkillAddResult | null>(null);
  const fail = useCallback((e: Error) => { setError(e.message); }, []);
  useEffect(() => {
    let cancelled = false;
    setError("");
    api(path).then((d) => { if (!cancelled) setData(d); }).catch((e) => { if (!cancelled) fail(e); });
    return () => { cancelled = true; };
  }, [path, fail]);
  const pending = data?.pending;
  useEffect(() => {
    if (!pending) return;
    const sep = path.includes("?") ? "&" : "?";
    const timer = setInterval(() => api(`${path}${sep}record=false`).then(setData).catch(fail), 3000);
    return () => clearInterval(timer);
  }, [pending, path, fail]);
  const login = () => go(`/login?next=${encodeURIComponent(here.pathname + here.search)}`);
  const toggle = (job: Job) => {
    if (!data?.role) return login();
    api(`/jobs/${job.id}/save`, undefined, job.saved ? "DELETE" : "PUT").then(() => {
      setData((d) => d && { ...d, jobs: d.jobs.map((j) => (j.id === job.id ? { ...j, saved: !j.saved } : j)) });
      window.dispatchEvent(new Event("saved-jobs-changed"));
      toast(job.saved ? "jobUnsaved" : "jobSaved");
    }).catch((e: Error) => toast(e.message));
  };
  const addSkill = (jobId: number, skill: string) => api(`/jobs/${jobId}/skills`, { skill })
    .then((res: SkillAddResult) => {
      setSkillNotice(res);
      toast(res.added ? "skillAdded" : "skillAlreadyHaveToast");
      return api(`${path}${path.includes("?") ? "&" : "?"}record=false`);
    })
    .then((d) => setData(d))
    .catch((e: Error) => toast(e.message));
  return { data, error, skillNotice, toggle, addSkill, login };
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

function Heart({ job, toggle }: { job: Job; toggle: (j: Job) => void }) {
  const { t } = useTranslation();
  const label = t(job.saved ? "unsaveJob" : "saveJob");
  return (
    <button type="button" className="heart" aria-pressed={job.saved} aria-label={label} title={label} onClick={() => toggle(job)}>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7.5-4.600-7.500-10A4.200 4.200 0 0 1 12 7.500 4.200 4.200 0 0 1 19.500 10c0 5.400-7.500 10-7.500 10Z" /></svg>
    </button>
  );
}

function Meta({ job }: { job: Job }) {
  const { t, i18n } = useTranslation();
  return (
    <>
      <p className="muted">{job.company} <span className="verified">✓ {t("isVerified")}</span></p>
      <ul className="meta">
        <li className="pay">{job.salary ? `${job.salary} ${t("million")}` : t("negotiable")}</li>
        <li>{job.location || t("anywhere")}</li>
        <li>{t("deadline")}: {job.deadline ? new Date(job.deadline).toLocaleDateString(i18n.language) : t("noDeadline")}</li>
        {job.closed && <li><strong>{t("statusClosed")}</strong></li>}
      </ul>
    </>
  );
}

const fold = (s: string) => s.toLowerCase().replace(/^(tp\.?|thành phố)\s*/, "").replace(/^(hcm|tphcm|sài gòn)$/, "hồ chí minh");

export function JobList() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const get = (k: string) => params.get(k) ?? "";
  const qParam = get("q").trim();
  const catParam = get("cat");
  const cityParam = get("city");
  const skillParam = get("skill");
  const expParam = get("exp");
  const payParam = get("pay");
  const viewParam = get("view");
  const pageSize = catParam ? 10 : 8;
  const requestedPage = Math.max(1, Number.parseInt(get("page"), 10) || 1);

  const query = new URLSearchParams();
  if (qParam) query.set("q", qParam);
  if (catParam) query.set("cat", catParam);
  if (cityParam) query.set("city", cityParam);
  if (skillParam) query.set("skill", skillParam);
  if (expParam) query.set("exp", expParam);
  if (payParam) query.set("pay", payParam);
  query.set("view", viewParam || "auto");
  query.set("limit", String(pageSize));
  query.set("offset", String((requestedPage - 1) * pageSize));
  const apiPath = `/jobs?${query.toString()}`;

  const { data, error, toggle } = useJobs(apiPath);
  const [filters, setFilters] = useState(true);
  const set = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    if (!("page" in changes)) next.delete("page");
    Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    setParams(next, { replace: true });
  };
  const [text, setText] = useState(get("q"));
  useEffect(() => setText(params.get("q") ?? ""), [params]);

  useEffect(() => {
    if (!data || data.total === undefined) return;
    const maxPage = Math.max(1, Math.ceil(data.total / pageSize));
    if (data.offset === (requestedPage - 1) * pageSize && requestedPage > maxPage) {
      const next = new URLSearchParams(params);
      next.set("page", String(maxPage));
      setParams(next, { replace: true });
    }
  }, [data, pageSize, requestedPage, params, setParams]);

  const jobs = data?.jobs ?? [];
  const candidate = data?.role === "candidate";
  const view = viewParam || (data?.has_profile ? "recommended" : "all");
  const total = data?.total ?? jobs.length;
  const cities = data?.facets?.cities ?? [];
  const skills = data?.facets?.skills ?? [];
  const category = CATEGORIES.find((c) => c.id === catParam);
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const page = Math.max(1, Math.min(totalPages, requestedPage));

  function nearMe() {
    const choose = () => { toast("chooseCity"); document.getElementById("city")?.focus(); };
    if (!candidate) return choose();
    api("/profile").then((p) => {
      const match = cities.find((c) => fold(c) === fold(p.profile?.location ?? ""));
      if (match) set({ city: match }); else choose();
    }).catch(choose);
  }

  const select = (key: string, all: string, options: [string, string][]) => (
    <select id={key} aria-label={all} value={get(key)} onChange={(e) => set({ [key]: e.target.value })}>
      <option value="">{all}</option>
      {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
  );

  return (
    <main className="portal">
      <div className="banner">
        <h1>{t("jobsFor", { what: get("q") || (category ? t(category.id) : "") })} ({total})</h1>
        <form className="search" role="search" onSubmit={(e) => { e.preventDefault(); set({ q: text.trim() }); }}>
          <span className="keyword">
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder={t("keyword")} aria-label={t("keyword")} />
            {text && <button type="button" className="clear" aria-label={t("clear")} onClick={() => { setText(""); set({ q: "" }); }}>✕</button>}
          </span>
          {select("cat", t("allCategories"), CATEGORIES.map((c) => [c.id, t(c.id)]))}
          {select("city", t("allCities"), cities.map((c) => [c, c]))}
          <button type="button" className="ghost" onClick={nearMe}>{t("nearMe")}</button>
          <button className="gold">{t("search")}</button>
          <button type="button" className="ghost" aria-expanded={filters} onClick={() => setFilters(!filters)}>{t("filters")}</button>
        </form>
        {filters && <div className="chips">
          {select("exp", t("allExperience"), [["0", t("expNone")], ["2", t("expJunior")], ["3", t("expSenior")]])}
          {select("pay", t("allPay"), [["low", t("payLow")], ["mid", t("payMid")], ["high", t("payHigh")]])}
          {select("skill", t("skillsPart"), skills.map((s) => [s, s]))}
          <button type="button" className="clear-all" onClick={() => setParams(view === "saved" ? { view } : {}, { replace: true })}>{t("clearFilters")}</button>
        </div>}
      </div>

      {candidate && <nav>{[["recommended", "recommended"], ["all", "all"], ["saved", "savedJobs"]].map(([id, label]) =>
        <button key={id} type="button" className="tab" aria-pressed={view === id} onClick={() => set({ view: id })}>{t(label)}</button>)}</nav>}
      {candidate && !data.has_profile && <p className="draft">{t("noProfile")} <Link to="/profile">{t("createNow")}</Link></p>}
      {data?.pending && <p className="draft">{t("analysing")}</p>}
      {error && <p className="error" role="alert">{t(error)}</p>}
      {data && total === 0 && <p>{t("noResults")}</p>}
      {cityParam && <LocationIllustration key={cityParam} city={cityParam} />}
      <div className="paginated-jobs" key={params.toString()}>
      {jobs.map((job, index) => (
        <article key={job.id} style={{ animationDelay: `${index * 35}ms` }}>
          {job.score && <Ring value={job.score.total} />}
          <div>
            <h2><Link to={`/jobs/${job.id}`}>{job.title}</Link></h2>
            <Meta job={job} />
            <p className="tags">{job.skills.map((s) => <Link key={s} to={`/jobs?q=${encodeURIComponent(s)}&view=all`}>{s}</Link>)}</p>
          </div>
          {(candidate || !data?.role) && <Heart job={job} toggle={toggle} />}
        </article>
      ))}
      </div>
      <Pagination page={page} pages={totalPages} onChange={(number) => set({ page: String(number) })} />
    </main>
  );
}

type SimilarJob = {
  id: number;
  title: string;
  company: string;
  cosine: number | null;
  shared_skills?: string[];
  skill_overlap?: number;
  same_location?: boolean;
  same_company?: boolean;
  mode?: "embedding" | "skill_overlap";
  reasons?: string[];
};
type Similar = { pending: boolean; mode?: "embedding" | "skill_overlap"; jobs: SimilarJob[] };

function SimilarJobs({ jobId }: { jobId: string }) {
  const { t } = useTranslation();
  const [data, setData] = useState<Similar>();
  useEffect(() => { api(`/jobs/${jobId}/similar`).then(setData).catch(() => setData(undefined)); }, [jobId]);
  if (!data) return null;
  return (
    <section id="similar">
      <h2>{t("similarJobs")}</h2>
      {data.pending && <p className="draft">{t(data.jobs.length ? "similarPendingFallback" : "similarPending")}</p>}
      <ul>
        {data.jobs.map((j) => {
          const bits: string[] = [];
          if (j.mode === "embedding" && j.cosine !== null) {
            bits.push(t("similarReasonEmbedding", { cosine: j.cosine.toFixed(2) }));
          } else if (j.skill_overlap !== undefined) {
            bits.push(t("similarReasonOverlap", { pct: Math.round(j.skill_overlap * 100) }));
          }
          if (j.shared_skills && j.shared_skills.length > 0) {
            bits.push(t("similarSharedSkills", { skills: j.shared_skills.join(", ") }));
          }
          if (j.same_location) bits.push(t("similarSameLocation"));
          if (j.same_company) bits.push(t("similarSameCompany"));
          return (
            <li key={j.id}>
              <Link to={`/jobs/${j.id}`}>{j.title}</Link> <span className="muted">({j.company})</span>
              {bits.length > 0 && <div className="muted" style={{ fontSize: "0.9em" }}>{bits.join(" · ")}</div>}
            </li>
          );
        })}
      </ul>
    </section>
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

// The key gives each posting fresh state when moving between similar jobs.
export function JobDetail() {
  const { id } = useParams();
  return <Detail key={id} id={id!} />;
}

function Detail({ id }: { id: string }) {
  const { t } = useTranslation();
  const { data, error, skillNotice, toggle, addSkill, login } = useJobs(`/jobs/${id}`);
  const contact = useRef<HTMLDialogElement>(null);
  const job = data?.jobs[0];
  const role = data?.role;
  const candidate = role === "candidate";
  const keywords = job ? [...new Set([job.title.replace(/\s*\(.*\)|^(Lập trình viên|Kỹ sư|Chuyên viên|Nhân viên)\s+/g, ""), job.skills.slice(0, 2).join(" "), ...job.skills])] : [];
  const whatIfBySkill = new Map((job?.explanation?.what_if ?? []).map((item) => [item.skill, item]));
  const related = job?.explanation?.related_skills;
  const hasRelated = Boolean(related && (related.already_have.length > 0 || related.learn_next.length > 0));
  return (
    <main className="wide detail">
      <BackButton to="/jobs" />
      {error && <p className="error" role="alert">{t(error)}</p>}
      {job && <div className="split-grid">
        <aside>
          {job.score && <Ring value={job.score.total} />}
          <h1>{job.title}</h1>
          <Meta job={job} />
          {(candidate || !role) && <p className="actions">
            {!job.closed && <button type="button" className="gold" onClick={() => (candidate ? contact.current?.showModal() : login())}>{t("applyNow")}</button>}
            <Heart job={job} toggle={toggle} />
          </p>}
          <div className="contact">
            <h2>{t("contact")}</h2>
            {candidate ? <p>{job.contact_email || "—"}<br />{job.contact_phone || "—"}</p>
              : !role ? <><p className="locked" aria-hidden="true">••••••@••••••<br />•••• ••• •••</p><button type="button" className="ghost" onClick={login}>{t("loginToSee")}</button></>
              : <p className="muted">{t("contactCandidates")}</p>}
          </div>
          <dialog ref={contact} aria-label={t("applyNow")}>
            <h2>{t("applyDirect")}</h2>
            <p className="muted">{t("applyNote")}</p>
            <p>{job.contact_email || job.contact_phone ? <>{job.contact_email}<br />{job.contact_phone}</> : t("noContact")}</p>
            <form method="dialog"><button className="ghost">{t("close")}</button></form>
          </dialog>
        </aside>
        <div className="stagger">
          <p className="description">{job.description}</p>
          <p>{t("minYears")}: {job.min_years}</p>
          <p className="tags">{job.skills.map((s) => <span key={s}>{s}</span>)}</p>
          {job.score && <section>
            <h2>{t("why")}</h2>
            {data.pending && <p className="draft">{t("analysing")}</p>}
            {job.explanation ? (
              <ScoreBreakdown explanation={job.explanation} totalSkills={job.skills.length} />
            ) : (
              job.score.parts.map((p) => (
                <div key={p.key}>
                  <Bar label={t(`${p.key}Part`)} points={p.points} max={p.max} />
                  {p.status !== "ok" && <p className="muted">{t(p.status === "pending" ? "analysing" : p.status)}</p>}
                  {p.key === "skills" && <p>{t("matched")} ({job.score!.matched.length}/{job.skills.length}): {job.score!.matched.join(", ") || "—"}<br />{t("missing")}: {job.score!.missing.join(", ") || "—"}</p>}
                </div>
              ))
            )}
          </section>}
          {candidate && <section>
            <h2>{t("skillGap")}</h2>
            {skillNotice && (
              <p className="draft" role="status">
                {skillNotice.added
                  ? t("skillAddedGain", {
                      skill: skillNotice.skill,
                      delta: skillNotice.delta,
                      base: skillNotice.base_total,
                      next: skillNotice.new_total,
                    })
                  : t("skillAlreadyHave", { skill: skillNotice.skill })}
                {skillNotice.added && skillNotice.pending && ` ${t("skillGainPendingNote")}`}
              </p>
            )}
            {!job.score ? <p>{t("gapNoProfile")} <Link to="/profile">{t("profile")}</Link></p>
              : job.score.missing.length === 0 ? <p>{t("noGap")}</p> : <>
                <p className="muted">{t("gapHint")}</p>
                <ul className="gap">{job.score.missing.map((skill) => {
                  const wi = whatIfBySkill.get(skill);
                  return (
                    <li key={skill}>
                      <strong>{skill}</strong>{" "}
                      {wi && <span className="muted">({t("whatIfBadge", { delta: wi.delta })})</span>}{" "}
                      <button type="button" onClick={() => addSkill(job.id, skill)}>{t("haveSkill")}</button>
                    </li>
                  );
                })}</ul>
              </>}
            {hasRelated && related && (
              <div style={{ marginTop: 12 }}>
                <h3>{t("relatedSkillsTitle")}</h3>
                <p className="muted">{t("relatedSkillsAdvisoryNote")}</p>
                {related.already_have.length > 0 && (
                  <p>
                    <strong>{t("relatedAlreadyHave")}:</strong>{" "}
                    {related.already_have.map((item) => (
                      <span key={item.skill} className="muted" style={{ marginRight: 8 }}>
                        {item.skill} ({t(`skillGroup_${item.group}`)} → {item.for_missing.join(", ")})
                      </span>
                    ))}
                  </p>
                )}
                {related.learn_next.length > 0 && (
                  <p>
                    <strong>{t("relatedLearnNext")}:</strong>{" "}
                    {related.learn_next.map((item) => (
                      <span key={item.skill} className="muted" style={{ marginRight: 8 }}>
                        {item.skill} ({t(`skillGroup_${item.group}`)} → {item.for_missing.join(", ")})
                      </span>
                    ))}
                  </p>
                )}
              </div>
            )}
          </section>}
          {candidate && <SimilarJobs jobId={id} />}
          <section>
            <h2>{t("relatedKeywords")}</h2>
            <p className="tags">{keywords.map((k) => <Link key={k} to={`/jobs?q=${encodeURIComponent(k)}&view=all`}>{k}</Link>)}</p>
          </section>
          {candidate && <ReportForm jobId={job.id} />}
        </div>
      </div>}
    </main>
  );
}
