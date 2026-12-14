import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";

type Candidate = { rank: number; total: number; parts: { key: string; status: string; points: number; max: number }[]; matched: string[]; missing: string[]; other: string[] };
type Data = { title: string; pending: boolean; candidates: Candidate[] };

export default function Candidates() {
  const { t } = useTranslation();
  const go = useNavigate();
  const { id } = useParams();
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const load = useCallback(() => api(`/employer/jobs/${id}/candidates`).then(setData)
    .catch((e: Error) => (e.message === "not_logged_in" ? go("/login") : (setData(undefined), setError(e.message)))), [id, go]);
  useEffect(() => { load(); }, [load]);
  const pending = data?.pending;
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [pending, load]);

  return (
    <main className="wide">
      <Link to="/employer">← {t("myJobs")}</Link>
      <h1>{t("suggested")}{data && `: ${data.title}`}</h1>
      <p className="muted">{t("anonymousNote")}</p>
      {error && <p className="error" role="alert">{t(error)}</p>}
      {data?.pending && <p className="draft">{t("candidatePending")}</p>}
      {data?.candidates.length === 0 && <p>{t("noCandidates")}</p>}
      {data?.candidates.map((c) => (
        <article key={c.rank}><div>
          <h2>{t("candidateNo", { n: c.rank })} · {c.total}/100</h2>
          {c.parts.map((p) => (
            <div key={p.key}>
              <label>{t(`${p.key}Part`)}: {p.points}/{p.max}<meter min={0} max={p.max || 1} value={p.points} /></label>
              {p.status !== "ok" && <p className="muted">{t(`emp_${p.status}`)}</p>}
            </div>
          ))}
          <p>{t("matched")}: {c.matched.join(", ")}<br />{t("missing")}: {c.missing.join(", ") || "—"}<br />{t("otherSkills")}: {c.other.join(", ") || "—"}</p>
        </div></article>
      ))}
    </main>
  );
}
