import { FormEvent, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import i18n from "./i18n";
import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/500.css";
import "@fontsource/be-vietnam-pro/600.css";
import "./tokens.css";
import "./global.css";

async function api(path: string, body?: object) {
  const res = await fetch(`http://localhost:8000${path}`, {
    method: body ? "POST" : "GET", credentials: "include",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "failed");
  return data;
}

type Mode = "register" | "login" | "forgot" | "reset" | "verify";

function AuthPage({ mode }: { mode: Mode }) {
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
      if (mode === "login") go("/");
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
      <h1>{t(mode)}</h1>
      <form onSubmit={submit}>
        {["register", "login", "forgot"].includes(mode) && <label>{t("email")}<input name="email" type="email" required autoComplete="email" /></label>}
        {["register", "login", "reset"].includes(mode) && <label>{t("password")}<input name="password" type="password" required minLength={mode === "login" ? 1 : 10} autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>}
        {mode === "register" && <>
          <label>{t("role")}<select name="role"><option value="candidate">{t("candidate")}</option><option value="employer">{t("employer")}</option></select></label>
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

function Home() {
  const { t } = useTranslation();
  const go = useNavigate();
  const [user, setUser] = useState<{ email: string; role: string }>();
  useEffect(() => { api("/auth/me").then(setUser).catch(() => go("/login", { replace: true })); }, [go]);
  if (!user) return null;
  return (
    <main>
      <h1>{t("signedIn")}</h1>
      <p>{user.email}<br /><span className="muted">{t(user.role)}</span></p>
      <button onClick={() => api("/auth/logout", {}).then(() => go("/login"))}>{t("logout")}</button>
    </main>
  );
}

function App() {
  const { i18n: lang } = useTranslation();
  const next = lang.language === "vi" ? "en" : "vi";
  function toggle() {
    lang.changeLanguage(next);
    document.documentElement.lang = next;
    try { localStorage.setItem("lang", next); } catch { /* storage unavailable */ }
  }
  return (
    <BrowserRouter>
      <header><strong>AI Job Match Hub</strong><button onClick={toggle}>{next === "en" ? "English" : "Tiếng Việt"}</button></header>
      <Routes>
        <Route path="/" element={<Home />} />
        {(["register", "login", "forgot", "reset", "verify"] as Mode[]).map((m) => <Route key={m} path={`/${m}`} element={<AuthPage key={m} mode={m} />} />)}
      </Routes>
    </BrowserRouter>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
