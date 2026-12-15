import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "../api";

type JobSummary = { saved: boolean };
type JobResponse = { jobs: JobSummary[] };

type Props = {
  role: string | null;
};

/** A single shortcut to the existing saved-jobs view. */
export default function SavedJobsDock({ role }: Props) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const [count, setCount] = useState<number | null>(null);

  useEffect(() => {
    let active = true;

    function refresh() {
      if (role !== "candidate") {
        setCount(null);
        return;
      }

      api("/jobs")
        .then((response: JobResponse) => {
          if (active) {
            setCount(response.jobs.filter((job) => job.saved).length);
          }
        })
        .catch(() => {
          if (active) setCount(null);
        });
    }

    refresh();
    window.addEventListener("saved-jobs-changed", refresh);
    return () => {
      active = false;
      window.removeEventListener("saved-jobs-changed", refresh);
    };
  }, [role, pathname]);

  // Other account roles cannot save jobs through the existing API.
  if (role && role !== "candidate") return null;

  const destination = role === "candidate"
    ? "/jobs?view=saved"
    : `/login?next=${encodeURIComponent("/jobs?view=saved")}`;

  return (
    <Link className="saved-dock" to={destination} aria-label={t("savedJobs")} title={t("savedJobs")}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 20s-8-4.5-8-10a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 10c0 5.5-8 10-8 10Z" />
      </svg>
      {count !== null && <span className="saved-dock-count">{count}</span>}
    </Link>
  );
}
