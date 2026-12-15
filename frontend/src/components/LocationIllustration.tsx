import { useTranslation } from "react-i18next";

type Props = { city: string };

/** Decorative route, not the user's actual location or geographic coordinates. */
export default function LocationIllustration({ city }: Props) {
  const { t } = useTranslation();

  return (
    <div className="location-illustration" role="status">
      <svg viewBox="0 0 700 70" preserveAspectRatio="none" aria-hidden="true">
        <path d="M40 53 Q300 -20 650 40" fill="none" stroke="#b8892b" strokeDasharray="5 6" strokeWidth="2" />
        <circle cx="40" cy="53" r="5" fill="currentColor" />
        <g className="location-runner">
          <circle cx="0" cy="-6" r="4" fill="currentColor" />
          <path d="M0 -2v9m0-6-7 3m7-3 6 3m-6 3-6 7m6-7 6 7" fill="none" stroke="currentColor" strokeWidth="2" />
        </g>
        <circle className="location-radar" cx="650" cy="40" r="12" fill="none" stroke="currentColor" strokeWidth="2" />
        <circle cx="650" cy="40" r="5" fill="currentColor" />
      </svg>
      <span>{t("locationJourney", { city })}</span>
    </div>
  );
}
