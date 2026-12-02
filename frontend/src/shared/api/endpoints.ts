// One typed function per endpoint in docs/api-contracts.md. Do not add endpoints that aren't there.
import { api } from "./client";
import type {
  AskIn,
  AskOut,
  AuditEventOut,
  BlobSyncOut,
  ClauseOut,
  ConsistencyIn,
  ConsistencyOut,
  DocumentIn,
  DocumentOut,
  DocumentPage,
  Category,
  Dashboard,
  LoginIn,
  NomineeIn,
  NomineeOut,
  NotificationOut,
  NotificationPage,
  Page,
  PaymentIn,
  PaymentOut,
  PolicyOut,
  PolicyStatus,
  ProductIn,
  ProductOut,
  ProductUpdate,
  ProfileOut,
  ProfileUpdate,
  QuoteIn,
  QuoteOut,
  RegisterIn,
  ReindexOut,
  TokenPair,
  UserOut,
} from "./types";

// auth-service
export const authApi = {
  register: (body: RegisterIn) => api<UserOut>("/api/v1/auth/register", { method: "POST", body, auth: false }),
  login: (body: LoginIn) => api<TokenPair>("/api/v1/auth/login", { method: "POST", body, auth: false }),
  refresh: (refresh_token: string) =>
    api<TokenPair>("/api/v1/auth/refresh", { method: "POST", body: { refresh_token }, auth: false }),
  logout: (refresh_token: string) =>
    api<void>("/api/v1/auth/logout", { method: "POST", body: { refresh_token }, auth: false }),
  me: () => api<UserOut>("/api/v1/auth/me"),
  listUsers: (limit = 50, offset = 0) => api<Page<UserOut>>("/api/v1/auth/users", { query: { limit, offset } }),
};

// customer-service
export const customerApi = {
  me: () => api<ProfileOut>("/api/v1/customers/me"),
  update: (body: ProfileUpdate) => api<ProfileOut>("/api/v1/customers/me", { method: "PUT", body }),
  nominees: () => api<NomineeOut[]>("/api/v1/customers/me/nominees"),
  addNominee: (body: NomineeIn) => api<NomineeOut>("/api/v1/customers/me/nominees", { method: "POST", body }),
  deleteNominee: (id: string) => api<void>(`/api/v1/customers/me/nominees/${encodeURIComponent(id)}`, { method: "DELETE" }),
  list: (limit = 50, offset = 0) => api<Page<ProfileOut>>("/api/v1/customers", { query: { limit, offset } }),
};

// catalog-service
export const catalogApi = {
  list: (category?: Category, includeInactive = false) =>
    api<Page<ProductOut>>("/api/v1/catalog/products", {
      query: { category, include_inactive: includeInactive || undefined, limit: 100 },
    }),
  get: (id: string) => api<ProductOut>(`/api/v1/catalog/products/${encodeURIComponent(id)}`),
  create: (body: ProductIn) => api<ProductOut>("/api/v1/catalog/products", { method: "POST", body }),
  update: (id: string, body: ProductUpdate) =>
    api<ProductOut>(`/api/v1/catalog/products/${encodeURIComponent(id)}`, { method: "PUT", body }),
  deactivate: (id: string) => api<void>(`/api/v1/catalog/products/${encodeURIComponent(id)}`, { method: "DELETE" }),
};

// premium-calculation-service
export const quoteApi = {
  create: (body: QuoteIn) => api<QuoteOut>("/api/v1/quotes", { method: "POST", body }),
  get: (id: string) => api<QuoteOut>(`/api/v1/quotes/${encodeURIComponent(id)}`),
};

// policy-service
export const policyApi = {
  purchase: (quote_id: string) => api<PolicyOut>("/api/v1/policies", { method: "POST", body: { quote_id } }),
  mine: () => api<Page<PolicyOut>>("/api/v1/policies/mine", { query: { limit: 100 } }),
  get: (id: string) => api<PolicyOut>(`/api/v1/policies/${encodeURIComponent(id)}`),
  cancel: (id: string) => api<PolicyOut>(`/api/v1/policies/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  list: (status?: PolicyStatus) => api<Page<PolicyOut>>("/api/v1/policies", { query: { status, limit: 100 } }),
};

// payment-service
export const paymentApi = {
  pay: (body: PaymentIn, idempotencyKey: string) =>
    api<PaymentOut>("/api/v1/payments", { method: "POST", body, headers: { "Idempotency-Key": idempotencyKey } }),
  mine: () => api<Page<PaymentOut>>("/api/v1/payments/mine", { query: { limit: 100 } }),
  list: () => api<Page<PaymentOut>>("/api/v1/payments", { query: { limit: 100 } }),
};

// notification-service
export const notificationApi = {
  mine: () => api<NotificationPage>("/api/v1/notifications/mine", { query: { limit: 50 } }),
  markRead: (id: string) =>
    api<NotificationOut>(`/api/v1/notifications/${encodeURIComponent(id)}/read`, { method: "POST" }),
};

// admin-service
export const adminApi = {
  dashboard: () => api<Dashboard>("/api/v1/admin/dashboard"),
  auditEvents: (eventType?: string) =>
    api<Page<AuditEventOut>>("/api/v1/admin/audit-events", { query: { event_type: eventType, limit: 100 } }),
};

// assistant-service (contracts/openapi/assistant-service.json)
export const assistantApi = {
  ask: (body: AskIn) => api<AskOut>("/api/v1/assistant/ask", { method: "POST", body }),
  uploadDocument: (body: DocumentIn) => api<DocumentOut>("/api/v1/assistant/documents", { method: "POST", body }),
  syncBlobStorage: () =>
    api<BlobSyncOut>("/api/v1/assistant/documents/sync-blob-storage", { method: "POST" }),
  listDocuments: (productId?: string, limit = 50, offset = 0) =>
    api<DocumentPage>("/api/v1/assistant/documents", { query: { product_id: productId, limit, offset } }),
  clauses: (documentId: string) =>
    api<ClauseOut[]>(`/api/v1/assistant/documents/${encodeURIComponent(documentId)}/clauses`),
  reindex: () => api<ReindexOut>("/api/v1/assistant/documents/reindex", { method: "POST" }),
  consistencyCheck: (body: ConsistencyIn) =>
    api<ConsistencyOut>("/api/v1/assistant/consistency-check", { method: "POST", body }),
};
