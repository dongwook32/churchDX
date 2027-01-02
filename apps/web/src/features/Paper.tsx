import { useEffect, useMemo, useState } from "react";
import { Minus, Plus, FileText } from "lucide-react";
import { Button } from "../components/ui/button";
import { api, original } from "../services/api";
import type { Part } from "../types";

type Cell = { text: string; cols?: number; rows?: number };
type Block = string | Cell[][];
export type Visual = { blocks: Block[]; png: string | null };

// Quoted commas, escaped quotes and line breaks belong to the same CSV field.
function csvRows(text: string) {
  const rows: string[][] = [];
  let row: string[] = [], value = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === '"' && quoted && text[i + 1] === '"') {
      value += '"';
      i++;
    } else if (c === '"' && (quoted || !value)) quoted = !quoted;
    else if (!quoted && (c === "," || c === "\n")) {
      row.push(value);
      value = "";
      if (c === "\n") {
        rows.push(row);
        row = [];
      }
    } else value += c;
  }
  if (value || row.length) rows.push([...row, value]);
  return rows;
}

function reviewed(text: string, ext: string): Block[] {
  text = text.replace(/\r\n?/g, "\n");
  const blocks: Block[] = [];
  const rows = ext === "csv" ? csvRows(text) : text.split("\n").map(line => line.split("\t"));
  let count = 0;
  for (const row of rows) {
    if ((count += row.length) > 20000) return [text];
    const last = blocks.at(-1);
    if (row.length > 1 || ext === "csv" || ext === "tsv") {
      const cells = row.map(value => ({ text: value }));
      if (Array.isArray(last)) last.push(cells);
      else blocks.push([cells]);
    } else if (typeof last === "string") blocks[blocks.length - 1] += "\n" + row[0];
    else blocks.push(row[0]);
  }
  return blocks;
}

function Sheet({ blocks }: { blocks: Block[] }) {
  return <article className="paper-sheet">
    {blocks.map((block, i) => typeof block === "string"
      ? <p key={i}>{block}</p>
      : <table key={i} aria-label="문서 표">
          <tbody>{block.map((row, j) => (
            <tr key={j}>{row.map((cell, k) => (
              <td key={k} colSpan={cell.cols} rowSpan={cell.rows}>{cell.text}</td>
            ))}</tr>
          ))}</tbody>
        </table>)}
  </article>;
}

type Props = { fileName: string; pages: Part[]; id?: string; file?: File; visual?: Visual };

export function Paper({ fileName, pages, id, file, visual }: Props) {
  const ext = fileName.split(".").pop()?.toLowerCase() || "";
  const hangul = ext === "hwp" || ext === "hwpx";
  const pdf = ext === "pdf";
  const [saved, setSaved] = useState<Visual>();
  const [url, setURL] = useState("");
  const [failed, fail] = useState(false);
  const [zoom, scale] = useState(100);
  const [mode, select] = useState<"image" | "layout" | "text">("image");
  useEffect(() => {
    let active = true, link = "";
    async function load() {
      if (pdf) {
        const blob = file || (id && await original(id));
        if (active && blob) {
          link = URL.createObjectURL(new Blob([blob], { type: "application/pdf" }));
          setURL(link);
        }
      } else if (id && hangul) {
        const data = await api<Visual>("/documents/" + id + "/preview");
        if (active) setSaved(data);
      }
    }
    load().catch(() => { if (active) fail(true); });
    return () => {
      active = false;
      if (link) URL.revokeObjectURL(link);
    };
  }, [id, file, pdf, hangul]);

  const source = visual || saved;
  const image = !failed && source?.png;
  const layout = source?.blocks.length ? source.blocks : null;
  const showPdf = pdf && mode !== "text" && !failed;
  const showImage = !!image && mode === "image";
  const pending = !failed && ((pdf && !url) || (hangul && !source));
  const body = useMemo(() => {
    // Stored chunks may split a row or even a word at character 1800.
    const groups = new Map<number | null, string>();
    for (const p of pages) groups.set(p.page_number, (groups.get(p.page_number) || "") + p.content);
    return Array.from(groups, ([number, text]) => ({ number, blocks: reviewed(text, ext) }));
  }, [pages, ext]);
  return <section className="paper-view" aria-label="문서 미리보기">
    <div className="paper-bar">
      <strong className="inline-flex items-center gap-2"><FileText size={17} /> 문서 미리보기</strong>
      {!showPdf && <div className="flex items-center gap-1">
        <Button type="button" size="sm" variant="ghost" aria-label="축소" disabled={zoom <= 75} onClick={() => scale(zoom - 25)}><Minus size={15}/></Button>
        <button type="button" className="text-sm tabular-nums" onClick={() => scale(100)} aria-label="기본 크기로 보기">{zoom}%</button>
        <Button type="button" size="sm" variant="ghost" aria-label="확대" disabled={zoom >= 200} onClick={() => scale(zoom + 25)}><Plus size={15}/></Button>
      </div>}
    </div>
    {(image || layout || pdf) && <div className="paper-tabs">
      {(image || pdf) && <button type="button" aria-pressed={mode === "image"} onClick={() => select("image")}>{pdf ? "원본 PDF" : "첫 장 그림"}</button>}
      {layout && <button type="button" aria-pressed={mode === "layout" || (!image && mode === "image")} onClick={() => select("layout")}>전체 문서</button>}
      <button type="button" aria-pressed={mode === "text"} onClick={() => select("text")}>검수 본문</button>
    </div>}
    {failed && <p role="status" className="p-3 text-sm">미리보기를 불러오지 못해 읽을 수 있는 본문을 표시합니다.</p>}
    {pending && mode !== "text" ? <p className="p-5" role="status">원본을 읽고 있습니다…</p>
      : showPdf ? <iframe className="w-full h-[62vh]" title="원본 PDF" src={url} />
      : <div className="paper-desk" tabIndex={0}>
          <div style={{ width: zoom + "%", margin: "auto", fontSize: zoom + "%" }}>
            {showImage ? <img className="paper-image" alt="문서에 저장된 첫 장 미리보기" src={"data:image/png;base64," + image} onError={() => fail(true)} />
              : layout && mode !== "text" ? <Sheet blocks={layout}/>
              : body.map(({ number, blocks }, i) => <div key={i}>
                  {number && <div className="text-center text-xs my-2">{number}쪽</div>}
                  <Sheet blocks={blocks} />
                </div>)}
          </div>
        </div>}
    <small>{showImage ? "파일에 저장된 그림입니다. 나머지 내용은 전체 문서에서 확인하세요."
      : showPdf ? "미리보기가 열리지 않으면 검수 본문을 선택하세요."
      : "표와 문단을 읽기 쉽게 배치했습니다. 정확한 서식과 그림은 원본에서 확인하세요."}</small>
  </section>;
}
