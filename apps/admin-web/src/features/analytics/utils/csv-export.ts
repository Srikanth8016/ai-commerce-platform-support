export interface AnalyticsCsvRow {
  section: string;
  metric: string;
  value: string | number;
}

function escapeCsvCell(value: string | number): string {
  const str = String(value);
  if (str.includes(",") || str.includes('"') || str.includes("\n")) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function buildAnalyticsSummaryCsv(rows: AnalyticsCsvRow[]): string {
  const header = "Section,Metric,Value";
  const lines = rows.map(
    (row) =>
      `${escapeCsvCell(row.section)},${escapeCsvCell(row.metric)},${escapeCsvCell(row.value)}`,
  );
  return [header, ...lines].join("\n");
}

export function downloadCsvFile(filename: string, csvContent: string): void {
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
