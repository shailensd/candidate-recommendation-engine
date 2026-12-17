import type { Candidate } from "./api";

function cell(value: string | number) {
  let text = String(value);
  // A spreadsheet would run a cell starting with these as a formula; resume text is untrusted.
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

export function downloadCsv(candidates: Candidate[]) {
  const header = ["Rank", "Name", "Email", "Phone", "Similarity Score", "Status", "Source"];
  const rows = candidates.map((c) => [c.rank, c.name, c.email, c.phone, c.similarity_score, c.status, c.source]);
  const csv = [header, ...rows].map((row) => row.map(cell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `recommendations_${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}
