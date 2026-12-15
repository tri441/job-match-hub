// Display-side grouping of postings by title and skills; ids double as i18n keys.
export const CATEGORIES = [
  { id: "catBackend", match: /backend|fastapi|spring|\bjava\b|node/i },
  { id: "catFrontend", match: /frontend|react|typescript|css|web/i },
  { id: "catData", match: /dữ liệu|data|học máy|pytorch|power bi|nlp/i },
  { id: "catMobile", match: /di động|mobile|flutter|dart|android|ios\b/i },
  { id: "catDevops", match: /devops|cloud|docker|ci\/cd/i },
  { id: "catQa", match: /kiểm thử|tester|\bqa\b|selenium|test case/i },
  { id: "catDesign", match: /ui\/ux|figma|thiết kế/i },
];

export function inCategory(job: { title: string; skills: string[] }, id: string) {
  const category = CATEGORIES.find((c) => c.id === id);
  return !category || category.match.test(`${job.title} ${job.skills.join(" ")}`);
}
