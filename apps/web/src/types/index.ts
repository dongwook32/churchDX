export type Item = { id: string; name: string };
export type Member = Item & {
  email: string;
  role: string;
  status: string;
  teams: Record<string, string>;
};
export type Me = Member & {
  church: Item;
  departments: Item[];
  types: Item[];
  mode: string;
};
export type Part = { content: string; page_number: number | null };
export type Doc = {
  id: string;
  title: string;
  department_id: string;
  document_type_id: string;
  document_date: string;
  created_at: string;
  keywords: string[];
  status: string;
  visibility: string;
  external_ai_allowed: boolean;
  mime_type: string;
  file_name: string;
  parts: Part[];
  readers?: string[];
  event_key: string | null;
};
export type List = { items: Doc[]; total: number };
export type Source = Part & {
  document_id: string;
  chunk_id: string;
  document_date: string;
  title: string;
  original_url: string;
};
export type Turn = {
  session_id: string;
  question: string;
  answer: string;
  sources: Source[];
  search_type: string;
  mode: string;
  status: string;
};
export type Stats = {
  counts: Record<string, number>;
  logs: {
    id: number;
    user_id: string;
    action: string;
    target: string;
    created_at: string;
  }[];
};
