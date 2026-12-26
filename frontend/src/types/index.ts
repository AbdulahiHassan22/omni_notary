export type Role =
  | "PLATFORM_ADMIN"
  | "FIRM_ADMIN"
  | "NOTARY"
  | "LAWYER"
  | "RECEPTIONIST"
  | "CLIENT";

export interface JurisdictionConfig {
  jurisdiction_name?: string;
  allow_remote_notarization: boolean;
  require_witness: boolean;
  retention_years: number;
  currency?: string;
  legal_disclaimer?: string;
}

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  plan: "STARTER" | "PROFESSIONAL" | "ENTERPRISE";
  is_active: boolean;
  jurisdiction_config: JurisdictionConfig;
  tax_rate: string;
  contact_email: string;
  phone: string;
  website: string;
  tagline: string;
  office_count?: number;
  user_count?: number;
  created_at?: string;
}

export interface Office {
  id: string;
  tenant: string;
  tenant_name?: string;
  name: string;
  address: string;
  city: string;
  timezone: string;
  phone: string;
  is_active: boolean;
}

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: Role;
  phone: string;
  title: string;
  tenant: string | null;
  tenant_name: string | null;
  tenant_slug: string | null;
  office: string | null;
  office_name: string | null;
  is_active: boolean;
  client_id?: string | null;
  kyc_status?: string | null;
  jurisdiction_config?: JurisdictionConfig;
  tax_rate?: string;
  prototype_notice?: string;
}

export interface AuditEvent {
  id: string;
  tenant: string | null;
  tenant_name: string;
  actor_email: string;
  action: string;
  target_model: string;
  target_id: string;
  changes: Record<string, any>;
  ip_address: string | null;
  timestamp: string;
}

export interface Client {
  id: string;
  client_type: "INDIVIDUAL" | "BUSINESS";
  full_name: string;
  business_name: string;
  email: string;
  phone: string;
  address: string;
  kyc_status: "UNVERIFIED" | "PENDING" | "VERIFIED" | "REJECTED" | "EXPIRED";
  notes: string;
  consents: { id: string; consent_type: string; accepted_at: string }[];
  latest_id_check: {
    id: string;
    document_type: string;
    document_number_masked: string;
    status: string;
    expires_at: string | null;
  } | null;
  created_at: string;
}

export interface IdentityCheck {
  id: string;
  client: string;
  client_name: string;
  document_type: string;
  document_number_masked: string;
  evidence_url: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXPIRED";
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  expires_at: string | null;
  rejection_reason: string;
  is_simulated: boolean;
  created_at: string;
}

export interface Service {
  id: string;
  name: string;
  category: "AFFIDAVIT" | "ACKNOWLEDGMENT" | "CERTIFIED_COPY" | "WITNESSING" | "CUSTOM";
  description: string;
  base_fee: string;
  duration_minutes: number;
  requires_id_verification: boolean;
  is_active: boolean;
}

export interface Appointment {
  id: string;
  office: string;
  office_name: string;
  client: string;
  client_name: string;
  client_email: string;
  client_kyc_status: string;
  service: string;
  service_name: string;
  service_fee: string;
  assigned_staff: string | null;
  assigned_staff_name: string | null;
  mode: "IN_PERSON" | "REMOTE_DEMO";
  scheduled_start: string;
  scheduled_end: string;
  status:
    | "REQUESTED"
    | "CONFIRMED"
    | "RESCHEDULED"
    | "NEEDS_EVIDENCE"
    | "COMPLETED"
    | "REJECTED"
    | "CANCELLED";
  notes: string;
  reference_code: string;
  document_count: number;
}

export interface NotarialAct {
  id: string;
  appointment: string;
  appointment_reference: string;
  notary: string | null;
  notary_name: string | null;
  client: string;
  client_name: string;
  service: string;
  service_name: string;
  act_type: string;
  participants: string[];
  location_text: string;
  status: "DRAFT" | "READY" | "COMPLETED" | "VOIDED";
  outcome_notes: string;
  completed_at: string | null;
  journal_sequence_number: string | null;
  has_approved_id: boolean;
  attached_document_count: number;
}

export interface NotaryJournalEntry {
  id: string;
  notarial_act: string | null;
  sequence_number: string;
  recorded_at: string;
  notary_name: string;
  client_name: string;
  act_type: string;
  id_check_reference: string;
  evidence_document_ids: string[];
  fee_charged: string;
  previous_entry: string | null;
  previous_sequence_number: string | null;
  correction_note: string;
  is_correction: boolean;
  seal_hash: string;
}

export interface MatterParty {
  id: string;
  matter: string;
  name: string;
  role_in_matter: "OPPOSING_PARTY" | "CO_COUNSEL" | "WITNESS" | "BENEFICIARY";
  contact_info: string;
}

export interface ConflictCheck {
  id: string;
  matter: string;
  searched_query: string;
  matches_found: { type: string; id: string; label: string; detail: string }[];
  resolution: "CLEAR" | "WAIVED" | "CONFLICT_CONFIRMED";
  resolved_by_name: string | null;
  resolved_at: string | null;
  notes: string;
  created_at: string;
}

export interface MatterTask {
  id: string;
  matter: string;
  matter_number?: string;
  matter_title?: string;
  title: string;
  description: string;
  assigned_to: string | null;
  assigned_to_name: string | null;
  priority: "LOW" | "MEDIUM" | "HIGH" | "URGENT";
  status: "TODO" | "IN_PROGRESS" | "IN_REVIEW" | "DONE";
  due_date: string | null;
  requires_review: boolean;
}

export interface Deadline {
  id: string;
  matter: string;
  matter_number?: string;
  matter_title?: string;
  title: string;
  due_at: string;
  reminder_sent: boolean;
  is_completed: boolean;
}

export interface LegalMatter {
  id: string;
  matter_number: string;
  title: string;
  category: string;
  client: string;
  client_name: string;
  responsible_lawyer: string | null;
  responsible_lawyer_name: string | null;
  status: "INTAKE" | "CONFLICT_CHECK" | "ACTIVE" | "REVIEW" | "CLOSED" | "ARCHIVED";
  is_confidential: boolean;
  description: string;
  opened_at: string;
  closed_at: string | null;
  parties: MatterParty[];
  conflict_checks: ConflictCheck[];
  tasks: MatterTask[];
  deadlines: Deadline[];
  open_task_count: number;
  pending_approval_count: number;
}

export interface SignatureRecord {
  id: string;
  signer_name: string;
  signer_role: string;
  signature_type: string;
  signed_at: string;
  verification_hash: string;
  is_simulated: boolean;
  disclaimer: string;
}

export interface DocumentVersion {
  id: string;
  document: string;
  document_title: string;
  version_number: number;
  original_filename: string;
  content_type: string;
  file_size: number;
  checksum_sha256: string;
  created_by_name: string | null;
  change_note: string;
  signatures: SignatureRecord[];
  created_at: string;
}

export interface Approval {
  id: string;
  document: string;
  matter: string | null;
  requested_by_name: string | null;
  approver_name: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED";
  comments: string;
  decided_at: string | null;
  created_at: string;
}

export interface DocumentRecord {
  id: string;
  title: string;
  category: string;
  client: string | null;
  client_name: string | null;
  matter: string | null;
  matter_number: string | null;
  appointment: string | null;
  tags: string[];
  is_restricted: boolean;
  uploaded_by_name: string | null;
  latest_version: DocumentVersion | null;
  version_count: number;
  approvals: Approval[];
  created_at: string;
}

export interface DocumentTemplate {
  id: string;
  name: string;
  category: "NOTARY" | "LEGAL";
  body_html: string;
  schema_fields: string[];
  is_active: boolean;
  created_at: string;
}

export interface InvoiceLine {
  id: string;
  description: string;
  quantity: string;
  unit_price: string;
  line_total: string;
}

export interface Payment {
  id: string;
  invoice: string;
  amount: string;
  method: "SIMULATED_CARD" | "BANK_TRANSFER" | "CASH";
  reference_code: string;
  is_refund: boolean;
  is_simulated: boolean;
  paid_at: string;
  notes: string;
}

export interface Invoice {
  id: string;
  invoice_number: string;
  client: string;
  client_name: string;
  matter: string | null;
  matter_number: string | null;
  appointment: string | null;
  status: "DRAFT" | "ISSUED" | "PARTIALLY_PAID" | "PAID" | "REFUNDED" | "VOID";
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  amount_paid: string;
  balance_due: string;
  due_date: string | null;
  notes: string;
  lines: InvoiceLine[];
  payments: Payment[];
  created_at: string;
}

export interface Message {
  id: string;
  client: string;
  client_name: string;
  matter: string | null;
  matter_number: string | null;
  appointment: string | null;
  sender_name: string;
  sender_role: string;
  body: string;
  is_internal_note: boolean;
  created_at: string;
}

export interface Notification {
  id: string;
  title: string;
  body: string;
  link: string;
  is_read: boolean;
  created_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  page: number;
  page_size: number;
  results: T[];
}
