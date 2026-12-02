// TypeScript mirrors of contracts/openapi/*.json. Keep field-for-field in sync.
// Money/decimal fields are strings (e.g. "2360.00"); never do float math on them.

export type Role = "CLIENT" | "ADMIN";
export type Category = "HEALTH" | "LIFE" | "MOTOR" | "TRAVEL";
export type Rider = "CRITICAL_ILLNESS" | "ACCIDENTAL_DEATH";
export type PolicyStatus = "PENDING_PAYMENT" | "ACTIVE" | "CANCELLED";
export type PaymentMethod = "UPI" | "CARD" | "NETBANKING";
export type Relationship = "SPOUSE" | "CHILD" | "PARENT" | "SIBLING" | "OTHER";

export interface Page<T> {
  items: T[];
  total: number;
}

// auth-service
export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}
export interface RegisterIn {
  email: string;
  password: string;
  full_name: string;
  phone: string;
}
export interface LoginIn {
  email: string;
  password: string;
}
export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
  user: UserOut;
}

// customer-service
export interface ProfileOut {
  user_id: string;
  email: string;
  full_name: string;
  phone: string;
  date_of_birth: string | null;
  city: string | null;
  smoker: boolean;
  created_at: string;
  updated_at: string;
}
export interface ProfileUpdate {
  full_name: string;
  phone: string;
  date_of_birth: string | null;
  city: string | null;
  smoker: boolean;
}
export interface NomineeIn {
  name: string;
  relationship: Relationship;
  share_percent: number;
}
export interface NomineeOut extends NomineeIn {
  id: string;
}

// catalog-service
export interface ProductIn {
  code: string;
  name: string;
  category: Category;
  insurer_name: string;
  description: string;
  base_rate_per_thousand: string;
  min_sum_insured: string;
  max_sum_insured: string;
  min_age: number;
  max_age: number;
  allowed_terms: number[];
  features: string[];
}
export interface ProductOut extends ProductIn {
  id: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}
export type ProductUpdate = Partial<Omit<ProductIn, "code" | "category">> & { is_active?: boolean };

// premium-calculation-service
export interface QuoteIn {
  product_id: string;
  age: number;
  sum_insured: string;
  term_years: number;
  smoker: boolean;
  riders: Rider[];
}
export interface QuoteOut {
  id: string;
  product_id: string;
  product_name: string;
  category: string;
  user_id: string | null;
  age: number;
  sum_insured: string;
  term_years: number;
  smoker: boolean;
  riders: string[];
  base_premium: string;
  age_loading: string;
  smoker_loading: string;
  rider_premium: string;
  annual_premium: string;
  gst: string;
  total_payable: string;
  created_at: string;
  valid_until: string;
}

// policy-service
export interface PolicyOut {
  id: string;
  policy_number: string | null;
  user_id: string;
  quote_id: string;
  product_id: string;
  product_name: string;
  category: string;
  sum_insured: string;
  term_years: number;
  premium_amount: string;
  status: PolicyStatus;
  start_date: string | null;
  end_date: string | null;
  created_at: string;
  updated_at: string;
}

// payment-service
export interface PaymentIn {
  policy_id: string;
  method: PaymentMethod;
  simulate_failure?: boolean;
}
export interface PaymentOut {
  id: string;
  policy_id: string;
  user_id: string;
  amount: string;
  method: PaymentMethod;
  status: "SUCCESS" | "FAILED";
  failure_reason: string | null;
  gateway_reference: string;
  created_at: string;
}

// notification-service
export interface NotificationOut {
  id: string;
  event_type: string;
  title: string;
  body: string;
  channel: string;
  is_read: boolean;
  created_at: string;
}
export interface NotificationPage extends Page<NotificationOut> {
  unread: number;
}

// admin-service
export interface Dashboard {
  users_registered: number;
  policies_created: number;
  policies_issued: number;
  policies_cancelled: number;
  payments_completed: number;
  payments_failed: number;
  premium_collected: string;
  last_event_at: string | null;
}
export interface AuditEventOut {
  event_id: string;
  event_type: string;
  producer: string;
  occurred_at: string;
  correlation_id: string | null;
  payload: Record<string, unknown>;
}

// assistant-service
export type AnswerStatus = "ANSWERED" | "NOT_IN_DOCUMENTS" | "NEEDS_DETAILS" | "QUOTED";
export type ConsistencyVerdict = "CONSISTENT" | "CONTRADICTS" | "NOT_IN_DOCUMENT";
export interface AskIn {
  question: string;
  product_ids?: string[];
  policy_id?: string | null;
}
export interface Citation {
  clause_id: string;
  product_id: string;
  product_name: string;
  document_version: number;
  section_ref: string;
  heading: string;
  label: string;
  excerpt: string;
}
export interface AnswerPart {
  text: string;
  citations: Citation[];
}
/** Copied verbatim from premium-calculation-service; money fields are decimal strings. */
export interface QuoteSummary {
  quote_id: string;
  product_id: string;
  product_name: string;
  age: number;
  sum_insured: string;
  term_years: number;
  smoker: boolean;
  annual_premium: string;
  gst: string;
  total_payable: string;
  valid_until: string;
}
export interface AskScope {
  policy_id: string | null;
  product_ids: string[];
  document_versions: Record<string, number>;
}
export interface AskOut {
  status: AnswerStatus;
  answer: string;
  parts: AnswerPart[];
  missing_details: string[];
  quote: QuoteSummary | null;
  support_message: string | null;
  disclaimer: string;
  scope: AskScope;
}
export interface DocumentIn {
  product_id: string;
  title: string;
  content: string;
  effective_from?: string | null;
}
export interface DocumentOut {
  id: string;
  product_id: string;
  version: number;
  title: string;
  clause_count: number;
  effective_from: string;
  uploaded_by: string;
  created_at: string;
}
export type DocumentPage = Page<DocumentOut>;
export interface SkippedBlob {
  blob_name: string;
  reason: string;
}
export interface BlobSyncOut {
  imported: DocumentOut[];
  unchanged_blobs: string[];
  skipped_blobs: SkippedBlob[];
}
export interface ClauseOut {
  id: string;
  ordinal: number;
  section_ref: string;
  heading: string;
  text: string;
}
export interface ReindexOut {
  embedding_model: string;
  clauses_reindexed: number;
}
export interface ConsistencyIn {
  product_id: string;
}
export interface ConsistencyFinding {
  statement: string;
  verdict: ConsistencyVerdict;
  explanation: string;
  citations: Citation[];
}
export interface ConsistencyOut {
  product_id: string;
  product_name: string;
  document_version: number;
  findings: ConsistencyFinding[];
  contradictions: number;
}
