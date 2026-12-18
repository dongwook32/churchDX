import { useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import {
  Search,
  Plus,
  LayoutGrid,
  List as Rows,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
} from "lucide-react";
import { useMe, useData } from "../hooks/data";
import { Docs, Options, Status } from "../features/common";
import { Button } from "../components/ui/button";
import type { List } from "../types";

export function Documents() {
  const me = useMe(),
    [params, set] = useSearchParams();
  const [cards, view] = useState(false),
    [text, type] = useState(params.get("q") || "");
  const page = Number(params.get("page") || 1);
  function update(k: string, v: string) {
    if (k !== "page") params.delete("page");
    if (v) params.set(k, v);
    else params.delete(k);
    set(params);
  }
  const { value: data, error } = useData<List>("/documents?" + params);
  return (
    <div className="container-page">
      <div className="page-title">
        <div>
          <h1>통합 문서함</h1>
          <p>제목과 본문에서 필요한 자료를 찾아보세요.</p>
        </div>
        {me.role !== "member" && (
          <Button asChild>
            <Link to="/documents/upload">
              <Plus size={18} />
              문서 등록
            </Link>
          </Button>
        )}
      </div>
      <div className="panel">
        <form
          className="search"
          onSubmit={(e) => {
            e.preventDefault();
            update("q", text);
          }}
        >
          <input
            type="search"
            aria-label="문서 검색"
            value={text}
            onChange={(e) => type(e.target.value)}
            placeholder="제목 또는 본문 입력"
          />
          <Button>
            <Search size={18} />
            검색
          </Button>
        </form>
        <div className="filters">
          {["department_id", "document_type_id"].map((k, i) => (
            <select
              key={k}
              aria-label={i ? "문서 유형" : "부서"}
              value={params.get(k) || ""}
              onChange={(e) => update(k, e.target.value)}
            >
              <option value="">{i ? "모든 유형" : "모든 부서"}</option>
              <Options items={i ? me.types : me.departments} />
            </select>
          ))}
          {["date_from", "date_to"].map((k, i) => (
            <input
              key={k}
              aria-label={i ? "종료일" : "시작일"}
              type="date"
              value={params.get(k) || ""}
              onChange={(e) => update(k, e.target.value)}
            />
          ))}
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              type("");
              set({});
            }}
          >
            <RotateCcw size={16} />
            초기화
          </Button>
        </div>
        <div className="flex flex-wrap gap-3 items-center my-5">
          <b>총 {data?.total ?? "–"}건</b>
          <small>작성일 최신순</small>
          {me.role !== "member" && (
            <label className="check">
              <input
                type="checkbox"
                checked={params.has("manage")}
                onChange={(e) =>
                  update("manage", e.target.checked ? "true" : "")
                }
              />
              검수·보관 포함
            </label>
          )}
          <div className="ml-auto flex">
            {[Rows, LayoutGrid].map((Icon, i) => (
              <Button
                key={i}
                variant={cards === !!i ? "secondary" : "ghost"}
                size="icon"
                aria-label={i ? "카드 보기" : "목록 보기"}
                onClick={() => view(!!i)}
              >
                <Icon size={19} />
              </Button>
            ))}
          </div>
        </div>
        {data ? (
          <>
            <Docs items={data.items} cards={cards} />
            <div className="flex items-center justify-center mt-6 gap-3">
              <Button
                variant="outline"
                size="icon"
                aria-label="이전 페이지"
                disabled={page <= 1}
                onClick={() => update("page", String(page - 1))}
              >
                <ChevronLeft />
              </Button>
              {page} / {Math.max(1, Math.ceil(data.total / 10))}
              <Button
                size="icon"
                variant="outline"
                aria-label="다음 페이지"
                disabled={page * 10 >= data.total}
                onClick={() => update("page", String(page + 1))}
              >
                <ChevronRight />
              </Button>
            </div>
          </>
        ) : (
          <Status error={error} />
        )}
      </div>
    </div>
  );
}
