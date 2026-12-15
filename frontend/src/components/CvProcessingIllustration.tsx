/** Decorative illustration shown while the existing CV worker is pending or running. */
export default function CvProcessingIllustration() {
  return (
    <svg className="cv-processing" viewBox="0 0 170 100" aria-hidden="true">
      <path d="M10 83h150M23 59h122v5H23z" stroke="currentColor" fill="none" strokeWidth="3" />
      <path d="M94 32h48v27H94z" fill="#fff" stroke="currentColor" strokeWidth="2" />
      <path className="cv-processing-lines" d="M100 39h31m-31 6h23m-23 6h27" stroke="#b8892b" strokeWidth="2" />
      <circle cx="50" cy="24" r="10" fill="#dfbd93" />
      <path d="M39 23q0-15 13-12 10 1 9 12" fill="#263e3b" />
      <path d="M35 59q0-25 14-25t18 25" fill="currentColor" />
      <path className="cv-processing-arm" d="M57 39l13 10 20-10" fill="none" stroke="#dfbd93" strokeWidth="5" strokeLinecap="round" />
      <path d="M68 29h18v25H68z" fill="#fff" stroke="currentColor" />
      <path d="M71 35h12m-12 5h12m-12 5h8" stroke="#b8892b" />
      <path d="M41 62l-5 21m20-21 7 21m66-20 5 20" stroke="#263e3b" strokeWidth="3" />
    </svg>
  );
}
