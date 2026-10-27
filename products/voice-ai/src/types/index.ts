export interface Customer {
  id: number;
  name: string;
  email: string;
  phone?: string | null;
  language?: string | null;
  investigated_course?: string | null;
  internship_or_course?: string | null;
  course_duration?: string | null;
  custom_fields?: Record<string, string>;
  source: "inbound" | "outbound";
  created_at: string;
}

export interface CustomerField {
  id: number;
  key: string;
  label: string;
  type: "text" | "number" | "date" | "select";
  options: string[];
  cleared_values?: number;
}

export type CustomerPayload = Omit<Customer, "id" | "created_at" | "source">;

export type CallDirection = "inbound" | "outbound" | "both";

export interface Campaign {
  id: number;
  campaign_name: string;
  objective: string;
  ai_prompt: string;
  /** inbound answers calls to phone_number, outbound dials from it, both does both. */
  call_direction: CallDirection;
  phone_number: string | null;
}

/** One of the workspace's own numbers, as offered on the campaign form. */
export interface WorkspaceNumber {
  number: string;
  inbound: boolean;
  outbound: boolean;
}

export type CampaignPayload = Omit<Campaign, "id" | "call_direction" | "phone_number"> &
  Partial<Pick<Campaign, "call_direction" | "phone_number">>;

export interface CallLog {
  followup_time?: string | null;
  followup_timezone?: string | null;
  followup_status?: "requested" | null;
  id: number;
  customer_id?: number | null;
  campaign_id?: number | null;
  call_sid?: string | null;
  call_direction?: "inbound" | "outbound" | string | null;
  provider?: string | null;
  provider_request_id?: string | null;
  provider_call_id?: string | null;
  provider_stream_id?: string | null;
  provider_recording_id?: string | null;
  provider_status?: string | null;
  status?: string | null;
  call_status?: string | null;
  transcript?: string | null;
  summary?: string | null;
  quick_summary?: string | null;
  duration?: number | null;
  lead_score?: number | null;
  lead_status?: string | null;
  qualification?: "hot" | "warm" | "cold" | "unqualified" | string | null;
  language?: string | null;
  outcome?: string | null;
  failure_reason?: string | null;
  conversation_end_reason?: string | null;
  realtime_model?: string | null;
  realtime_voice?: string | null;
  voice_style_profile?: string | null;
  knowledge_profile?: string | null;
  conversation_profile?: string | null;
  turn_gate_profile?: string | null;
  avg_response_latency_ms?: number | null;
  first_response_latency_ms?: number | null;
  maximum_response_latency_ms?: number | null;
  estimated_openai_cost_usd?: number | null;
  estimated_twilio_cost_usd?: number | null;
  estimated_telephony_cost_usd?: number | null;
  input_audio_tokens?: number | null;
  output_audio_tokens?: number | null;
  input_text_tokens?: number | null;
  output_text_tokens?: number | null;
  interruption_count?: number | null;
  false_turn_count?: number | null;
  total_turns?: number | null;
  duration_minutes?: number | null;
  turns_per_minute?: number | null;
  interruptions_per_minute?: number | null;
  estimated_total_inr?: number | null;
  estimated_cost_per_minute_inr?: number | null;
  is_abnormal?: boolean;
  abnormal_reasons?: string[];
  call_duration_limit_seconds?: number | null;
  recording_sid?: string | null;
  recording_status?: string | null;
  recording_duration_seconds?: number | null;
  created_at?: string | null;
}

export interface LeadQualification {
  id: number;
  call_log_id: number;
  customer_id: number;
  customer_name?: string | null;
  customer_email?: string | null;
  extracted_name?: string | null;
  extracted_phone?: string | null;
  company?: string | null;
  requirement?: string | null;
  budget?: string | null;
  timeline?: string | null;
  lead_score: number;
  qualification: "hot" | "warm" | "cold" | "unqualified";
  created_at?: string | null;
}

export interface CustomerMemory {
  id?: number;
  customer_id: number;
  name?: string | null;
  intent?: string | null;
  previous_questions?: string[];
  lead_status?: string | null;
  summary?: string | null;
  updated_at?: string | null;
}

export interface KBDocument {
  id: string;
  preview: string;
  metadata?: Record<string, string>;
}

export interface KBStatus {
  available: boolean;
  error?: string | null;
  collections: string[];
}

export interface StartCallResponse {
  message: string;
  call_sid: string | null;
  status: "initiated" | "simulated" | "failed" | string;
  provider?: string;
  provider_call_id?: string | null;
  request_id?: string | null;
  setup_path?: string;
}

export interface RunSheetRequest {
  sheet_url: string;
  campaign_id: number;
}

export interface RunSheetResult {
  message: string;
  calls_triggered?: Array<Record<string, string | number | null>>;
  sheet_url?: string;
}

export interface SheetStatusRow {
  row_number: number;
  name: string;
  phone: string;
  language: string;
  status: string;
}

export interface SheetStatusResult {
  rows: SheetStatusRow[];
}

export interface ChatResponse {
  reply?: string;
  error?: string;
}

export interface LeadScoreRequest {
  interested: boolean;
  budget: boolean;
  decision_maker: boolean;
  callback_requested: boolean;
}

export interface LeadScoreResponse {
  lead_score: number;
  status: string;
}

export interface ApiErrorBody {
  detail?: string;
  error?: string;
  message?: string;
}
