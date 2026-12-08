import React from "react";

/** Lightweight, theme-aware Markdown renderer for evaluation_summary.md tables and lists. */
export const MarkdownPreview: React.FC<{ markdown: string }> = ({ markdown }) => {
  const lines = markdown.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();
    if (!line) {
      i += 1;
      continue;
    }

    if (line.startsWith("# ")) {
      blocks.push(<h2 key={`h1-${i}`}>{line.slice(2)}</h2>);
      i += 1;
      continue;
    }
    if (line.startsWith("## ")) {
      blocks.push(<h3 key={`h2-${i}`}>{line.slice(3)}</h3>);
      i += 1;
      continue;
    }
    if (line.startsWith("### ")) {
      blocks.push(
        <div key={`h3-${i}`} style={{ fontWeight: 600, margin: "0.85rem 0 0.35rem" }}>
          {line.slice(4)}
        </div>,
      );
      i += 1;
      continue;
    }

    // Markdown pipe table
    if (line.startsWith("|") && i + 1 < lines.length && lines[i + 1].trim().startsWith("|")) {
      const parseCells = (rowLine: string) =>
        rowLine
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((c) => c.trim());

      const headers = parseCells(line);
      i += 2; // skip header and separator
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(parseCells(lines[i]));
        i += 1;
      }

      blocks.push(
        <div key={`tbl-${i}`} className="table-wrap" style={{ margin: "0.65rem 0 1rem" }}>
          <table className="data-table compact">
            <thead>
              <tr>
                {headers.map((h, idx) => (
                  <th key={idx}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, rIdx) => (
                <tr key={rIdx}>
                  {r.map((cell, cIdx) => (
                    <td key={cIdx}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }

    // Bullet list
    if (line.startsWith("- ")) {
      const items: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith("- ")) {
        items.push(lines[i].trim().slice(2));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`}>
          {items.map((it, idx) => (
            <li key={idx}>{it}</li>
          ))}
        </ul>,
      );
      continue;
    }

    blocks.push(
      <p key={`p-${i}`} style={{ color: "var(--text-secondary)", margin: "0.35rem 0" }}>
        {line.replace(/^\*\(/, "(").replace(/\)\*$/, ")")}
      </p>,
    );
    i += 1;
  }

  return <div className="md-body">{blocks}</div>;
};
