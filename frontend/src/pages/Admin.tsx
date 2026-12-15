import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";
import { BackButton, toast } from "../ui";

type Account = { id: number; email: string; role: string; locked: boolean; employer_verified: boolean; has_profile: boolean };
type Report = { id: number; title: string; company: string; description: string; hidden: boolean; reason: string; detail: string; status: string };
type Feedbacks = { average: number | null; count: number; items: { id: number; role: string; rating: number; topic: string; comment: string; created_at: string }[] };
type Config = { weights: Record<string, number>; semantic_calibration: number[] };

export default function Admin() {
  const { t, i18n } = useTranslation();
  const go = useNavigate();
  const tab = useLocation().hash.slice(1) || "users";
  const [loaded, setLoaded] = useState<{ tab: string; data: unknown }>();
  const [error, setError] = useState("");
  const fail = useCallback((e: Error) => (e.message === "not_logged_in" ? go("/login") : setError(e.message)), [go]);
  const load = useCallback(() => api(`/admin/${tab}`).then((data) => setLoaded({ tab, data })).catch(fail), [tab, fail]);
  useEffect(() => { setError(""); load(); }, [load]);
  const run = (path: string, body?: object, method = "PUT") => { setError(""); api(path, body, method).then(load).then(() => toast("done")).catch((e: Error) => { toast(e.message); fail(e); }); };
  const data = loaded?.tab === tab ? loaded.data : undefined;

  return (
    <main className="wide">
      <BackButton to="/" />
      <h1>{t("adminPanel")}</h1>
      <nav>{["users", "reports", "feedback", "config"].map((id) => <Link key={id} to={`#${id}`} aria-current={tab === id ? "page" : undefined}>{t(`tab_${id}`)}</Link>)}</nav>
      {error && <p className="error" role="alert">{t(error)}</p>}
      {data && tab === "users" ? (data as Account[]).map((u) => (
        <article key={u.id}><div>
          <strong>{u.email}</strong>
          <p className="muted">{t(u.role)}{u.locked && ` · ${t("isLocked")}`}{u.role === "employer" && ` · ${t(u.employer_verified ? "isVerified" : "notVerified")}`}</p>
          {u.role !== "admin" && <button onClick={() => run(`/admin/users/${u.id}/lock`, { locked: !u.locked })}>{t(u.locked ? "unlock" : "lock")}</button>}{" "}
          {u.role === "employer" && <>
            <button onClick={() => run(`/admin/users/${u.id}/verify`, { verified: !u.employer_verified })}>{t(u.employer_verified ? "unverify" : "verifyEmployer")}</button>{" "}
            <button onClick={() => { const typed = window.prompt(t("typeEmail", { email: u.email })); if (typed) run(`/admin/users/${u.id}/delete`, { confirm_email: typed }, "POST"); }}>{t("deleteAccount")}</button>
          </>}
          {u.role === "candidate" && u.has_profile && <button onClick={() => window.confirm(t("confirmRemove")) && run(`/admin/users/${u.id}/profile`, undefined, "DELETE")}>{t("remove")}</button>}
        </div></article>
      )) : null}
      {data && tab === "reports" ? (data as Report[]).length === 0 ? <p>{t("noReports")}</p> : (data as Report[]).map((r) => (
        <article key={r.id}><div>
          <h2>{r.title} · {r.company}</h2>
          <p><strong>{t(`reason_${r.reason}`)}</strong> · {t(`report_${r.status}`)}<br />{r.detail}</p>
          <details><summary>{t("description")}</summary>{r.description}</details>
          {r.status === "open" && <button onClick={() => run(`/admin/reports/${r.id}`, { action: "dismiss" })}>{t("dismiss")}</button>}{" "}
          <button onClick={() => run(`/admin/reports/${r.id}`, { action: r.hidden ? "restore" : "hide" })}>{t(r.hidden ? "restore" : "hide")}</button>
        </div></article>
      )) : null}
      {data && tab === "feedback" ? <section>
        <p><strong>{t("average")}: {(data as Feedbacks).average ?? "—"} / 5</strong> ({(data as Feedbacks).count})</p>
        {(data as Feedbacks).items.map((i) => (
          <article key={i.id}><div>
            <strong>{i.rating} ★ · {t(`topic_${i.topic}`)}</strong>
            <p className="muted">{t(i.role)} · {new Date(i.created_at).toLocaleDateString(i18n.language)}</p>
            <p>{i.comment}</p>
          </div></article>
        ))}
      </section> : null}
      {data && tab === "config" ? <section>
        <p className="muted">{t("readOnly")}</p>
        <ul>{Object.entries((data as Config).weights).map(([k, v]) => <li key={k}>{t(`${k}Part`)}: {v}</li>)}</ul>
        <p>{t("calibration")}: {(data as Config).semantic_calibration.join(" – ")}</p>
      </section> : null}
    </main>
  );
}
