export const label: Record<string, string> = {
  admin: "관리자",
  staff: "업무 담당자",
  member: "일반 교인",
  pending: "승인 대기",
  approved: "승인",
  disabled: "비활성",
  draft: "초안",
  reviewing: "검수 중",
  published: "게시 완료",
  archived: "보관",
  church: "교회 전체",
  department: "부서 전용",
  restricted: "지정 사용자",
  keyword: "키워드 검색",
  structured: "조건 검색",
  semantic: "의미 검색",
  hybrid: "통합 검색",
  create: "문서 등록",
  edit: "문서 변경",
  view: "문서 열람",
  download: "원본 열람",
  search: "문서 검색",
  chat: "질문",
};
export const day = (v: string) => v.replaceAll("-", ".");
export const time = (v: string) =>
  new Date(v).toLocaleString("ko-KR", {
    timeZone: "Asia/Seoul",
    dateStyle: "medium",
    timeStyle: "short",
  });
export const prompts = [
  "2026년 3월 주보를 보여줘",
  "청소년부 하계 수련회 예산과 실제 지출 비교",
  "연탄나눔 보고서 찾아줘",
];
