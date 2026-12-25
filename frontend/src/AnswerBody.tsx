import type { ReactNode } from "react";

type Block = {
  kind: "heading" | "paragraph" | "bullets" | "steps";
  text?: string;
  items?: string[];
  start?: number;
};
const bullet = /^(?:[-*•])\s+(.+)$/;
const numbered = /^(\d+)[.)]\s+(.+)$/;
function heading(line: string, next: string) {
  const marked =
    line.match(/^#{1,6}\s+(.+)$/) || line.match(/^\*\*(.+?)\*\*\s*:?$/);
  if (marked) return marked[1];
  if (
    line.length <= 110 &&
    (line.endsWith(":") || (next && (bullet.test(next) || numbered.test(next))))
  )
    return line.replace(/:$/, "");
  return null;
}
function inline(text: string): ReactNode {
  return text
    .split(/(\*\*[^*]+\*\*)/g)
    .map((part, i) =>
      part.startsWith("**") && part.endsWith("**") ? (
        <strong key={i}>{part.slice(2, -2)}</strong>
      ) : (
        part
      ),
    );
}
export function answerBlocks(text: string): Block[] {
  const lines = text
    .replace(/\r/g, "")
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => !/^(?:\*{1,2}|_{1,2})?Sources?\s*:\s*\d+(?:\s*,\s*\d+)*\s*(?:\*{1,2}|_{1,2})?$/i.test(l));
  const blocks: Block[] = [];
  for (let i = 0; i < lines.length;) {
    const line = lines[i];
    if (!line) {
      i++;
      continue;
    }
    const next = lines.slice(i + 1).find((l) => l) || "";
    const title = heading(line, next);
    if (title && !bullet.test(line) && !numbered.test(line)) {
      blocks.push({ kind: "heading", text: title });
      i++;
      continue;
    }
    const unordered = line.match(bullet),
      ordered = line.match(numbered);
    if (unordered || ordered) {
      const items: string[] = [];
      const pattern = ordered ? numbered : bullet;
      const start = ordered ? Number(ordered[1]) : undefined;
      while (i < lines.length) {
        const match = lines[i].match(pattern);
        if (!match) break;
        items.push(match[ordered ? 2 : 1]);
        i++;
      }
      blocks.push({ kind: ordered ? "steps" : "bullets", items, start });
      continue;
    }
    const paragraph = [line];
    i++;
    while (
      i < lines.length &&
      lines[i] &&
      !bullet.test(lines[i]) &&
      !numbered.test(lines[i]) &&
      !heading(lines[i], lines.slice(i + 1).find((l) => l) || "")
    )
      paragraph.push(lines[i++]);
    blocks.push({ kind: "paragraph", text: paragraph.join(" ") });
  }
  return blocks;
}

export default function AnswerBody({
  text,
  language,
}: {
  text: string;
  language: "en" | "hi";
}) {
  return (
    <div className="answer-text answer-body" lang={language}>
      {answerBlocks(text).map((block, i) =>
        block.kind === "heading" ? (
          <h3 key={i}>{inline(block.text || "")}</h3>
        ) : block.kind === "paragraph" ? (
          <p key={i}>{inline(block.text || "")}</p>
        ) : block.kind === "steps" ? (
          <ol key={i} start={block.start}>
            {block.items?.map((item, j) => (
              <li key={j}>{inline(item)}</li>
            ))}
          </ol>
        ) : (
          <ul key={i}>
            {block.items?.map((item, j) => (
              <li key={j}>{inline(item)}</li>
            ))}
          </ul>
        ),
      )}
    </div>
  );
}
