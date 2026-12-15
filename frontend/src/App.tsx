import { useEffect, useState } from "react";
import { BrowserRouter, Link, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { api } from "./api";
import { Toaster } from "./ui";
import SavedJobsDock from "./components/SavedJobsDock";
import { AuthPage, Mode } from "./pages/AuthPage";
import { CATEGORIES } from "./categories";
import Profile from "./pages/Profile";
import Feedback from "./pages/Feedback";
import Admin from "./pages/Admin";
import EmployerJobs from "./pages/EmployerJobs";
import Candidates from "./pages/Candidates";
import { JobList, JobDetail } from "./pages/Jobs";

function useSmoothScroll() {
  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let lenis: Lenis | undefined;
    let frame = 0;
    const stop = () => { cancelAnimationFrame(frame); lenis?.destroy(); lenis = undefined; };
    const start = () => {
      stop();
      if (reduced.matches) return;
      lenis = new Lenis({ prevent: (node) => node.tagName === "TEXTAREA" });
      const raf = (time: number) => { lenis?.raf(time); frame = requestAnimationFrame(raf); };
      frame = requestAnimationFrame(raf);
    };
    start();
    reduced.addEventListener("change", start);
    return () => { reduced.removeEventListener("change", start); stop(); };
  }, []);
}

function Shell() {
  const { t, i18n } = useTranslation();
  const { pathname, search, hash } = useLocation();
  const go = useNavigate();
  const [user, setUser] = useState<{ email: string; role: string } | null>(null);
  useSmoothScroll();
  useEffect(() => { api("/auth/me").then(setUser).catch(() => setUser(null)); }, [pathname]);
  useEffect(() => { if (!hash) window.scrollTo(0, 0); }, [pathname]);
  const next = i18n.language === "vi" ? "en" : "vi";
  function toggle() {
    i18n.changeLanguage(next);
    document.documentElement.lang = next;
    try { localStorage.setItem("lang", next); } catch { /* storage unavailable */ }
  }
  const active = new URLSearchParams(search).get("cat");
  const profile = user ? "/profile" : "/login?next=/profile";
  // The key closes an open dropdown after navigation.
  const menu = (label: string, items: [string, string][]) => (
    <details className="menu" key={label + pathname + search}>
      <summary>{t(label)}</summary>
      <div>{items.map(([to, text]) => <Link key={text} to={to}>{t(text)}</Link>)}</div>
    </details>
  );
  return (
    <>
      <header className="top">
        <Link to="/" className="brand">AI Job Match Hub</Link>
        {menu("navJobs", [["/jobs?view=all", "jobList"], [user ? "/jobs?view=recommended" : "/login?next=/jobs", "aiMatches"], [user ? "/jobs?view=saved" : "/login?next=/jobs?view=saved", "savedJobs"]])}
        {menu("tools", [[profile, "toolCv"], [profile, "toolProfile"], [user ? "/jobs?view=recommended" : "/login?next=/jobs", "skillGap"]])}
        <div className="account">
          {user ? <>
            <span>{user.email} <small>{t(user.role)}</small></span>
            {user.role === "candidate" && <><Link to="/profile">{t("navProfile")}</Link><Link to="/feedback">{t("navFeedback")}</Link></>}
            {user.role === "employer" && <><Link to="/employer">{t("navEmployer")}</Link><Link to="/feedback">{t("navFeedback")}</Link></>}
            {user.role === "admin" && <Link to="/admin">{t("adminPanel")}</Link>}
            <button onClick={() => api("/auth/logout", {}).then(() => { setUser(null); go("/login"); })}>{t("logout")}</button>
          </> : <>
            <span className="group">{t("forSeekers")}: <Link to="/register">{t("signUp")}</Link> / <Link to="/login">{t("login")}</Link></span>
            <Link className="group" to="/register?role=employer">{t("forEmployers")}</Link>
          </>}
          <button onClick={toggle}>{next === "en" ? "English" : "Tiếng Việt"}</button>
        </div>
      </header>
      <div className="categories">
        <nav aria-label={t("allCategories")}>{CATEGORIES.map((c) => <Link key={c.id} to={`/jobs?cat=${c.id}`} className={active === c.id ? "active" : ""}>{t(c.id)}</Link>)}</nav>
        <Link className="promo" to={profile}>{t("createNow")}</Link>
      </div>
      <Routes>
        <Route path="/" element={<JobList />} />
        <Route path="/jobs" element={<JobList />} />
        <Route path="/jobs/:id" element={<JobDetail />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/feedback" element={<Feedback />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="/employer" element={<EmployerJobs />} />
        <Route path="/employer/jobs/:id/candidates" element={<Candidates />} />
        {(["register", "login", "forgot", "reset", "verify"] as Mode[]).map((m) => <Route key={m} path={`/${m}`} element={<AuthPage key={m} mode={m} />} />)}
      </Routes>
      <SavedJobsDock role={user?.role ?? null} />
      <Toaster />
    </>
  );
}

export default function App() {
  return <BrowserRouter><Shell /></BrowserRouter>;
}
