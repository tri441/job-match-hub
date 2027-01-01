import { ChangeEvent, FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";
import { BackButton, toast } from "../ui";
import CvProcessingIllustration from "../components/CvProcessingIllustration";

type Lists = { education: string[]; skills: string[]; experience: string[] };
type Data = Lists & { location: string; salary_million_vnd: number | null; years: number | null; visible_to_employers: boolean };
type ConfidenceLevel = "high" | "medium" | "low";
type Confidence = Partial<Record<keyof Lists, ConfidenceLevel>>;
type State = { profile: Data | null; cv: { status: string; draft: Lists | null; confidence?: Confidence | null; error: string | null; worker_online: boolean } | null };

export default function Profile() {
  const { t } = useTranslation();
  const go = useNavigate();
  const [state, setState] = useState<State>();
  const [message, setMessage] = useState("");
  const [asking, setAsking] = useState(false);
  const [version, setVersion] = useState(0);

  const fail = useCallback((e: Error) => {
    if (e.message === "not_logged_in") go("/login");
    else setMessage(e.message);
  }, [go]);
  const load = useCallback(() => api("/profile").then(setState).catch(fail), [fail]);
  useEffect(() => { load(); }, [load]);
  const waiting = state?.cv?.status === "pending" || state?.cv?.status === "processing";
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [waiting, load]);

  const run = (request: Promise<unknown>, done = "") => {
    setMessage("");
    return request.then(load).then(() => { if (done) toast(done); }).catch((e: Error) => { toast(e.message); fail(e); });
  };

  function upload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    e.target.value = "";
    run(api("/profile/cv", body));
  }

  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const lines = (k: string) => String(f.get(k)).split("\n").map((s) => s.trim()).filter(Boolean);
    const num = (k: string) => (f.get(k) === "" ? null : Number(f.get(k)));
    run(api("/profile", {
      education: lines("education"), skills: lines("skills"), experience: lines("experience"), location: f.get("location"),
      salary_million_vnd: num("salary"), years: num("years"), visible_to_employers: f.get("visible") === "on",
    }, "PUT"), "saved");
  }

  if (!state) return <main>{message && <p role="alert">{t(message)}</p>}<Link to="/">AI Job Match Hub</Link></main>;
  const { profile, cv } = state;
  const draft = cv?.draft;
  const value = { ...profile, ...draft } as Partial<Data>;
  const area = (k: keyof Lists) => {
    const level = draft ? cv?.confidence?.[k] : undefined;
    return (
      <label>
        <span>
          {t(k)}
          {level && (
            <span
              data-confidence={level}
              style={{ marginLeft: 8, fontSize: "0.85em", fontWeight: 400, opacity: 0.85 }}
            >
              ({t("confidenceLabel")}: {t(`confidence_${level}`)})
            </span>
          )}
        </span>
        <textarea name={k} rows={5} defaultValue={value[k]?.join("\n")} />
      </label>
    );
  };

  return (
    <main className="wide split">
      <aside>
      <BackButton to="/" />
      <h1>{t("profile")}</h1>
      <label>{t("upload")}<input type="file" accept=".pdf,.docx,.jpg,.jpeg,.png" onChange={upload} disabled={waiting} /></label>
      <div aria-live="polite">
        {waiting && (
          <div>
            <CvProcessingIllustration />
            <p>{t(cv!.worker_online ? cv!.status : "offline")}</p>
          </div>
        )}
        {cv?.status === "failed" && <p className="error">{t(cv.error!)}</p>}
        {draft && <p className="draft">{t("draft")}</p>}
        {draft && cv?.confidence && <p className="draft">{t("confidenceHint")}</p>}
      </div>
      </aside>
      <div>
      {/* key remounts the form when a new draft arrives, but not on every poll */}
      <form key={JSON.stringify(draft) + version} onSubmit={save}>
        {area("education")}{area("skills")}{area("experience")}
        <label>{t("location")}<input name="location" maxLength={100} defaultValue={value.location} /></label>
        <label>{t("salary")}<input name="salary" type="number" min={0} max={10000} defaultValue={value.salary_million_vnd ?? ""} /></label>
        <label>{t("years")}<input name="years" type="number" min={0} max={60} defaultValue={value.years ?? ""} /></label>
        <label className="check"><input name="visible" type="checkbox" defaultChecked={value.visible_to_employers} />{t("visible")}</label>
        <p className="draft">{t("visibleNotice")}</p>
        <button>{t("save")}</button>
      </form>
      {message && <p role="status">{t(message)}</p>}
      {(asking
        ? <p>{t("confirmRemove")} <button onClick={() => run(api("/profile", undefined, "DELETE"), "removed").then(() => { setAsking(false); setVersion(version + 1); })}>{t("yes")}</button> <button className="ghost" onClick={() => setAsking(false)}>{t("no")}</button></p>
        : <p><button className="ghost" onClick={() => setAsking(true)}>{t("remove")}</button></p>)}
      </div>
    </main>
  );
}
