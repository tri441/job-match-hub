import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";

export default function Home() {
  const { t } = useTranslation();
  const go = useNavigate();
  const [user, setUser] = useState<{ email: string; role: string }>();
  useEffect(() => { api("/auth/me").then(setUser).catch(() => go("/login", { replace: true })); }, [go]);
  if (!user) return null;
  return (
    <main>
      <h1>{t("signedIn")}</h1>
      <p>{user.email}<br /><span className="muted">{t(user.role)}</span></p>
      {user.role === "candidate" && <p><Link to="/jobs">{t("recommended")}</Link><br /><Link to="/profile">{t("profile")}</Link></p>}
      {user.role === "employer" && <p><Link to="/employer">{t("myJobs")}</Link></p>}
      {user.role === "admin" && <p><Link to="/admin">{t("adminPanel")}</Link></p>}
      {user.role !== "admin" && <p><Link to="/feedback">{t("feedback")}</Link></p>}
      <button onClick={() => api("/auth/logout", {}).then(() => go("/login"))}>{t("logout")}</button>
    </main>
  );
}
