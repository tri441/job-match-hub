import { useTranslation } from "react-i18next";

type Props = {
  page: number;
  pages: number;
  onChange: (page: number) => void;
};

export default function Pagination({ page, pages, onChange }: Props) {
  const { t } = useTranslation();
  if (pages <= 1) return null;

  return (
    <nav className="pagination" aria-label={t("pagination")}>
      <button
        type="button"
        className="pagination-arrow"
        aria-label={t("previousPage")}
        disabled={page === 1}
        onClick={() => onChange(page - 1)}
      >
        ‹
      </button>
      {Array.from({ length: pages }, (_, index) => {
        const number = index + 1;
        return (
          <button
            key={number}
            type="button"
            className={number === page ? "pagination-dot current" : "pagination-dot"}
            aria-label={t("pageNumber", { number })}
            aria-current={number === page ? "page" : undefined}
            onClick={() => onChange(number)}
          />
        );
      })}
      <button
        type="button"
        className="pagination-arrow"
        aria-label={t("nextPage")}
        disabled={page === pages}
        onClick={() => onChange(page + 1)}
      >
        ›
      </button>
    </nav>
  );
}
