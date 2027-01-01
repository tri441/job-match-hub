import { useTranslation } from "react-i18next";
import { Bar } from "../ui";

export type SkillMatch = {
  skill: string;
  canonical: string;
  profile_skill: string;
  match_type: "direct" | "alias";
};

export type WhatIfItem = {
  skill: string;
  base_total: number;
  new_total: number;
  delta: number;
  cosine_held_constant: boolean;
};

export type PartDiagnostic = {
  key: string;
  status: string;
  points: number;
  max: number;
  lost_points: number;
  configured_weight: number;
  counted: boolean;
  detail: Record<string, unknown>;
};

export type Explanation = {
  total: number;
  direct_matches: SkillMatch[];
  alias_matches: SkillMatch[];
  missing: string[];
  has_required_skills: boolean;
  biggest_drag: {
    key: string;
    lost_points: number;
    points: number;
    max: number;
    status: string;
  } | null;
  semantic: {
    status: string;
    cosine: number | null;
    calibration: [number, number];
    calibration_status: string;
    position: "below_range" | "in_range" | "above_range" | null;
    embedding_model: string;
    embedding_dimensions: number | null;
  };
  parts: PartDiagnostic[];
  excluded_parts: string[];
  what_if: WhatIfItem[];
  what_if_all: {
    base_total: number;
    new_total: number;
    delta: number;
    cosine_held_constant: boolean;
  } | null;
};

const num = (detail: Record<string, unknown>, key: string) => Number(detail[key] ?? 0);
const str = (detail: Record<string, unknown>, key: string) => String(detail[key] ?? "");

export default function ScoreBreakdown({
  explanation,
  totalSkills,
}: {
  explanation: Explanation;
  totalSkills: number;
}) {
  const { t } = useTranslation();
  const { semantic, biggest_drag: drag } = explanation;
  const dimsLabel = semantic.embedding_dimensions ? ` (${semantic.embedding_dimensions}d)` : "";
  const matchedCount = explanation.direct_matches.length + explanation.alias_matches.length;
  const calibrationNote = semantic.calibration_status === "calibrated"
    ? t("calibrationCalibrated")
    : t("calibrationProvisional");

  const renderDetail = (part: PartDiagnostic) => {
    const d = part.detail;
    const reason = str(d, "reason");

    if (part.key === "skills") {
      return (
        <>
          {!explanation.has_required_skills && <p className="muted">{t("noRequiredSkills")}</p>}
          {part.status === "missing_profile" && <p className="muted">{t("missing_profile")}</p>}
          {explanation.has_required_skills && (
            <p style={{ marginTop: 4 }}>
              <strong>{t("matched")} ({matchedCount}/{totalSkills}):</strong>{" "}
              {t("directMatched")}:{" "}
              {explanation.direct_matches.map((m) => m.skill).join(", ") || "—"}
              <br />
              {t("aliasMatched")}:{" "}
              {explanation.alias_matches.length
                ? explanation.alias_matches.map((m) => `${m.skill} ← ${m.profile_skill}`).join(", ")
                : "—"}
              <br />
              {t("missing")}: {explanation.missing.join(", ") || "—"}
            </p>
          )}
        </>
      );
    }

    if (part.key === "semantic") {
      if (part.status === "ok" && semantic.cosine !== null) {
        const posKey =
          semantic.position === "below_range"
            ? "cosineBelow"
            : semantic.position === "above_range"
            ? "cosineAbove"
            : "cosineInRange";
        return (
          <p className="muted" style={{ marginTop: 4 }}>
            {t("cosineLabel")}: <strong>{semantic.cosine.toFixed(4)}</strong> · {t("calibrationRange")}:{" "}
            [{semantic.calibration[0].toFixed(2)}, {semantic.calibration[1].toFixed(2)}] ({calibrationNote}).{" "}
            {t(posKey)}
            <br />
            {t("embeddingModelLabel")}: <code>{semantic.embedding_model}</code>{dimsLabel}
          </p>
        );
      }
      return (
        <p className="muted" style={{ marginTop: 4 }}>
          {t(part.status === "pending" ? "analysing" : "missing_profile")}
          <br />
          {t("embeddingModelLabel")}: <code>{semantic.embedding_model}</code>{dimsLabel}
          {part.status === "pending" ? ` (${t("embeddingPending")})` : ""}
        </p>
      );
    }

    if (reason === "no_requirement") return <p className="muted">{t("no_requirement")}</p>;
    if (reason === "not_provided_excluded") return <p className="muted">{t("not_provided")}</p>;
    if (reason === "missing_profile_zero") return <p className="muted">{t("missing_profile")}</p>;

    if (part.key === "experience") {
      if (reason === "below_requirement") {
        return (
          <p className="muted">
            {t("expBelowReason", {
              have: num(d, "candidate_years"),
              need: num(d, "required_years"),
              gap: num(d, "gap_years"),
              lost: part.lost_points,
            })}
          </p>
        );
      }
      return (
        <p className="muted">
          {t("expMeetsReason", {
            have: num(d, "candidate_years"),
            need: num(d, "required_years"),
          })}
        </p>
      );
    }

    if (part.key === "salary") {
      if (reason === "negotiable_expectation") return <p className="muted">{t("salaryNegotiableReason")}</p>;
      if (reason === "below_expectation") {
        return (
          <p className="muted">
            {t("salaryBelowReason", {
              offered: num(d, "offered"),
              expected: num(d, "expected"),
              gap: num(d, "gap_million"),
              lost: part.lost_points,
            })}
          </p>
        );
      }
      return (
        <p className="muted">
          {t("salaryMeetsReason", {
            offered: num(d, "offered"),
            expected: num(d, "expected"),
          })}
        </p>
      );
    }

    if (part.key === "location") {
      if (reason === "location_match") {
        return (
          <p className="muted">
            {Boolean(d.normalized_match)
              ? t("locationNormalizedMatch", { mine: str(d, "candidate_location"), job: str(d, "job_location") })
              : t("locationMatchReason", { job: str(d, "job_location") })}
          </p>
        );
      }
      return (
        <p className="muted">
          {t("locationMismatchReason", {
            mine: str(d, "candidate_location"),
            job: str(d, "job_location"),
            lost: part.lost_points,
          })}
        </p>
      );
    }

    return null;
  };

  return (
    <div>
      {drag ? (
        <p className="draft">
          {t("biggestDrag", {
            part: t(`${drag.key}Part`),
            lost: drag.lost_points,
            max: drag.max,
          })}
        </p>
      ) : (
        <p className="draft">{t("perfectScore")}</p>
      )}

      {explanation.parts.map((part) => (
        <div key={part.key} style={{ marginBottom: 12 }}>
          <Bar label={t(`${part.key}Part`)} points={part.points} max={part.max} />
          {renderDetail(part)}
        </div>
      ))}

      {explanation.excluded_parts.length > 0 && (
        <p className="muted">
          {t("excludedRedistributed")}:{" "}
          {explanation.excluded_parts.map((key) => t(`${key}Part`)).join(", ")}.
        </p>
      )}

      {explanation.what_if.length > 0 && (
        <details style={{ marginTop: 12 }} open>
          <summary>{t("whatIfTitle")}</summary>
          <ul style={{ marginTop: 8 }}>
            {explanation.what_if.map((item) => (
              <li key={item.skill}>
                <strong>{item.skill}</strong>:{" "}
                {t("whatIfDelta", {
                  delta: item.delta,
                  base: item.base_total,
                  next: item.new_total,
                })}
              </li>
            ))}
            {explanation.what_if_all && explanation.what_if.length > 1 && (
              <li>
                <strong>{t("whatIfAll")}</strong>:{" "}
                {t("whatIfDelta", {
                  delta: explanation.what_if_all.delta,
                  base: explanation.what_if_all.base_total,
                  next: explanation.what_if_all.new_total,
                })}
              </li>
            )}
          </ul>
          {explanation.what_if.some((item) => item.cosine_held_constant) && (
            <p className="muted">{t("whatIfConstantCosine")}</p>
          )}
        </details>
      )}

      <p className="muted" style={{ marginTop: 8 }}>{t("deterministicNote")}</p>
    </div>
  );
}
