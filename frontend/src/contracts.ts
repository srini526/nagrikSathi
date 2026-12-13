export type Language = 'en' | 'hi' | 'mr'

export type Source = { id: string; title: string; url: string }
export type Evidence = { text: string; source_ids: string[] }
export type Benefit = Evidence & { monthly_inr: number; effective_from: string | null }
export type Limitation = { text: string; source_ids: string[] }
export type SchemeCard = {
  id: string
  name: string
  description: string
  verified_on: string
  limitations: Limitation[]
  eligibility_criteria: Evidence[]
}
export type SchemeDetails = {
  benefits: Benefit[]
  application_steps: Evidence[]
  sources: Source[]
  related_schemes: Evidence[]
  portals: Portal[]
}
export type AssessmentStatus =
  | 'potentially_eligible' | 'criteria_not_met' | 'insufficient_information'
  | 'requires_manual_verification' | 'outside_supported_scope'
export type ApplicantField =
  | 'state' | 'age' | 'annual_income_inr' | 'is_bpl' | 'beneficiary_category'
  | 'maharashtra_residency_years' | 'disability_percent' | 'has_other_monthly_government_benefit'
export type Criterion = Evidence & {
  id: string
  field: ApplicantField
  route: string | null
  status: 'satisfied' | 'not_satisfied' | 'information_required' | 'manual_verification_required' | 'not_applicable'
  explanation: Record<Language, string>
}
export type Assessment = {
  criteria?: Criterion[]
  sources?: Source[]
  suggested_next_question?: string | null
  scheme_id: string
  status: AssessmentStatus
  reasons: string[]
  matched_criteria: Evidence[]
  unmet_criteria: Evidence[]
  missing_information: ApplicantField[]
  related_schemes: Evidence[]
  disclaimer: string
}
export type DocumentItem = { name: string; guidance: string; source_ids?: string[] }
export type Portal = Evidence & { url: string; live_access_verified: boolean }
export type Checklist = {
  scheme_id: string
  required_documents: DocumentItem[]
  suggested_documents: DocumentItem[]
  application_steps: Evidence[]
  portals: Portal[]
  limitations: Limitation[]
  sources: Source[]
  disclaimer: string
}
export type UiAction =
  | { type: 'open_report' | 'open_recommendations' | 'navigate_home' | 'replay_response' | 'request_reset_confirmation' }
  | { type: 'open_assessment' | 'open_checklist' | 'open_application_guidance'; scheme_id: 'ignoaps' | 'shravan_bal' | 'sanjay_gandhi' }
  | { type: 'open_applicant_summary'; confirmed_fields: ApplicantField[] }
  | { type: 'change_language'; language: Language }

export type ApplicantProgress = {
  confirmed_fields: ApplicantField[]
  missing_fields: ApplicantField[]
  scheme: { id: string; name: string } | null
}

export type CitizenReport = {
  language?: Language
  generated_at: string
  verified_on: string
  applicant_progress: ApplicantProgress
  age: number | null
  maharashtra_residency_years: number | null
  is_bpl: boolean | null
  has_other_monthly_government_benefit: boolean | null
  assessment: Assessment
  checklist: Checklist
  sources: Source[]
}

export type ChatReply = {
  applicant_progress?: ApplicantProgress
  ui_actions?: UiAction[]
  provider_failed?: true
  active_scheme_id?: string | null
  applicant_changed?: boolean
  screening_changed?: boolean
  conversation_id: string
  intent: string
  language: Language
  input_language?: Language | 'unsupported'
  code_mixed?: boolean
  display_text: string
  scheme_cards: SchemeCard[]
  eligibility: Assessment | null
  candidate_assessments?: Assessment[]
  checklist: Checklist | null
  benefits: Benefit[]
  application_steps: Evidence[]
  sources: Source[]
  status: 'ok' | 'degraded' | 'unsupported' | 'rejected'
}
export type SubmittedReply = { message: ChatReply; voiceId: string | null }
export type Turn = { action?: UiAction; superseded?: boolean; id: number; input: string | null; inputLanguage?: Language; reply: SubmittedReply }
