import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";
import { BackButton, toast } from "../ui";

export default function Feedback() {
  const { t } = useTranslation();
  const go = useNavigate();
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [stars, setStars] = useState(0);
  useEffect(() => { api("/auth/me").then((u) => setRole(u.role)).catch(() => go("/login")); }, [go]);

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const f = Object.fromEntries(new FormData(e.currentTarget));
    api("/feedback", { ...f, rating: Number(f.rating) }).then(() => { setSent(true); toast("feedbackSent"); }).catch((err: Error) => { setError(err.message); toast(err.message); });
  }

  if (!role) return null;
  return (
    <main>
      <BackButton to="/" />
      <h1>{t("feedback")}</h1>
      {role === "admin" ? <p>{t("forbidden")}</p> : sent ? <p role="status">{t("feedbackSent")}</p> : (
        <form onSubmit={submit}>
          <fieldset className="stars">
            <legend>{t("rating")}</legend>
            {[1, 2, 3, 4, 5].map((n) => <label key={n} className={n <= stars ? "on" : ""}><input type="radio" name="rating" value={n} required aria-label={`${n}/5`} onChange={() => setStars(n)} />★</label>)}
          </fieldset>
          <label>{t("topic")}<select name="topic">{["recommendations", "experience", "other"].map((v) => <option key={v} value={v}>{t(`topic_${v}`)}</option>)}</select></label>
          <label>{t("comment")}<textarea name="comment" rows={5} maxLength={2000} /></label>
          {error && <p className="error" role="alert">{t(error)}</p>}
          <button>{t("sendFeedback")}</button>
        </form>
      )}
    </main>
  );
}
