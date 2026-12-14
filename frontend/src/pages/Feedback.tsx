import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";

export default function Feedback() {
  const { t } = useTranslation();
  const go = useNavigate();
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  useEffect(() => { api("/auth/me").then((u) => setRole(u.role)).catch(() => go("/login")); }, [go]);

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const f = Object.fromEntries(new FormData(e.currentTarget));
    api("/feedback", { ...f, rating: Number(f.rating) }).then(() => setSent(true)).catch((err: Error) => setError(err.message));
  }

  if (!role) return null;
  return (
    <main>
      <h1>{t("feedback")}</h1>
      {role === "admin" ? <p>{t("forbidden")}</p> : sent ? <p role="status">{t("feedbackSent")}</p> : (
        <form onSubmit={submit}>
          <fieldset className="stars">
            <legend>{t("rating")}</legend>
            {[1, 2, 3, 4, 5].map((n) => <label key={n}><input type="radio" name="rating" value={n} required />{n} ★</label>)}
          </fieldset>
          <label>{t("topic")}<select name="topic">{["recommendations", "experience", "other"].map((v) => <option key={v} value={v}>{t(`topic_${v}`)}</option>)}</select></label>
          <label>{t("comment")}<textarea name="comment" rows={5} maxLength={2000} /></label>
          {error && <p className="error" role="alert">{t(error)}</p>}
          <button>{t("sendFeedback")}</button>
        </form>
      )}
      <p><Link to="/">AI Job Match Hub</Link></p>
    </main>
  );
}
