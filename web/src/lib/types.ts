export type LeadState = "PENDING" | "REACHED_OUT";

export type User = {
  id: string;
  email: string;
  full_name: string;
  role: "ATTORNEY" | "ADMIN";
  is_active: boolean;
  created_at: string;
};

export type LeadListItem = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  state: LeadState;
  created_at: string;
};

export type LeadListResponse = {
  items: LeadListItem[];
  total: number;
  limit: number;
  offset: number;
};

export type LeadTransition = {
  id: string;
  from_state: LeadState | null;
  to_state: LeadState;
  actor_id: string | null;
  note: string | null;
  created_at: string;
};

export type LeadDetail = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  state: LeadState;
  resume_filename: string;
  resume_content_type: string;
  resume_size_bytes: number;
  first_contacted_at: string | null;
  created_at: string;
  updated_at: string;
  transitions: LeadTransition[];
};

export type ProblemDetail = {
  type: string;
  title: string;
  status: number;
  detail: string;
  correlation_id: string | null;
  [key: string]: unknown;
};
