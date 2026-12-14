import { BrowserRouter, Route, Routes } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { AuthPage, Mode } from "./pages/AuthPage";
import Home from "./pages/Home";
import Profile from "./pages/Profile";
import Candidates from "./pages/Candidates";
import Feedback from "./pages/Feedback";
import Admin from "./pages/Admin";
import EmployerJobs from "./pages/EmployerJobs";
import { JobList, JobDetail } from "./pages/Jobs";

export default function App() {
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
        <Route path="/jobs" element={<JobList />} />
        <Route path="/jobs/:id" element={<JobDetail />} />
        <Route path="/employer" element={<EmployerJobs />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="/feedback" element={<Feedback />} />
        <Route path="/employer/jobs/:id/candidates" element={<Candidates />} />
        <Route path="/profile" element={<Profile />} />
        {(["register", "login", "forgot", "reset", "verify"] as Mode[]).map((m) => <Route key={m} path={`/${m}`} element={<AuthPage key={m} mode={m} />} />)}
      </Routes>
    </BrowserRouter>
  );
}
