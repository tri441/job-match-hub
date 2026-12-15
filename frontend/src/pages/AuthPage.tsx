import { FormEvent, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import i18n from "../i18n";
import { api } from "../api";
import { BackButton } from "../ui";

export type Mode = "register" | "login" | "forgot" | "reset" | "verify";

export function AuthPage({ mode }: { mode: Mode }) {
  const { t } = useTranslation();
  const go = useNavigate();
  const token = useLocation().hash.slice(1);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const form = Object.fromEntries(new FormData(e.currentTarget));
    const body = { ...form, token, lang: i18n.language, consent: form.consent === "on" };
    try {
      await api(`/auth/${mode}`, body);
      if (mode === "login") go(new URLSearchParams(window.location.search).get("next") || "/");
      else setDone(mode === "verify" ? "verified" : mode === "reset" ? "changed" : "check");
    } catch (err) {
      const code = (err as Error).message;
      setError(i18n.exists(code) ? code : "failed");
    }
  }

  if (done) return (
    <main>
      <h1>{t(done)}</h1>
      {done === "check" && <p className="muted">{t("checkHint")}</p>}
      <Link to="/login">{t("login")}</Link>
    </main>
  );
  return (
    <main>
      <BackButton to="/" />
      <h1>{t(mode)}</h1>
      <form onSubmit={submit}>
        {["register", "login", "forgot"].includes(mode) && <label>{t("email")}<input name="email" type="email" required autoComplete="email" /></label>}
        {["register", "login", "reset"].includes(mode) && <label>{t("password")}<input name="password" type="password" required minLength={mode === "login" ? 1 : 10} autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>}
        {mode === "register" && <>
          <label>{t("role")}<select name="role" defaultValue={new URLSearchParams(window.location.search).get("role") === "employer" ? "employer" : "candidate"}><option value="candidate">{t("candidate")}</option><option value="employer">{t("employer")}</option></select></label>
          <label className="check"><input name="consent" type="checkbox" required />{t("consent")}</label>
        </>}
        {error && <p className="error" role="alert">{t(error)}</p>}
        <button>{t(mode === "forgot" ? "send" : mode)}</button>
      </form>
      {mode === "login" && <p><Link to="/register">{t("register")}</Link><br /><Link to="/forgot">{t("forgot")}</Link></p>}
      {mode !== "login" && <p><Link to="/login">{t("login")}</Link></p>}
    </main>
  );
}
