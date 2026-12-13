import type { ApplicantField, ChatReply, SubmittedReply, UiAction } from './contracts'

const schemes = ['ignoaps', 'shravan_bal', 'sanjay_gandhi']
const fields: ApplicantField[] = [
  'state', 'age', 'annual_income_inr', 'is_bpl', 'beneficiary_category', 'maharashtra_residency_years',
  'disability_percent', 'has_other_monthly_government_benefit',
]

export function validatedUiAction(reply: ChatReply): UiAction | undefined {
  if (reply.status === 'rejected' || reply.status === 'unsupported' ||
      !Array.isArray(reply.ui_actions) || reply.ui_actions.length !== 1) return
  const action = reply.ui_actions[0]
  if (!action || typeof action !== 'object') return
  const size = Object.keys(action).length
  switch (action.type) {
    case 'open_report':
      if (size === 1 && reply.intent === 'prepare_report') return action
      break
    case 'open_recommendations':
      if (size === 1 && reply.candidate_assessments?.length &&
          reply.candidate_assessments.every((item) => reply.scheme_cards.some((card) => card.id === item.scheme_id))) return action
      break
    case 'open_assessment':
    case 'open_checklist':
    case 'open_application_guidance': {
      const scheme = action.scheme_id
      if (size !== 2 || !schemes.includes(scheme) || scheme !== reply.active_scheme_id ||
          !reply.scheme_cards.some((card) => card.id === scheme)) break
      if (action.type === 'open_assessment' && reply.eligibility?.scheme_id === scheme ||
          action.type === 'open_checklist' && reply.checklist?.scheme_id === scheme ||
          action.type === 'open_application_guidance' && reply.application_steps.length) return action
      break
    }
    case 'open_applicant_summary':
      if (size === 2 && Array.isArray(action.confirmed_fields) && action.confirmed_fields.length > 0 &&
          action.confirmed_fields.length <= fields.length && new Set(action.confirmed_fields).size === action.confirmed_fields.length &&
          action.confirmed_fields.every((field) => fields.includes(field))) return action
      break
    case 'change_language':
      if (size === 2 && ['en', 'mr', 'hi'].includes(action.language) && action.language === reply.language &&
          reply.intent === 'language_switching') return action
      break
    case 'replay_response':
      if (size === 1 && reply.intent === 'repeat_previous_response') return action
      break
    case 'request_reset_confirmation':
      if (size === 1 && reply.intent === 'confirm_reset_conversation') return action
      break
    case 'navigate_home':
      if (size === 1) return action
  }
}

export function dispatchUiAction(result: SubmittedReply, current: boolean, handlers: {
  replay: () => void
  home: () => void
  changeLanguage: (language: ChatReply['language']) => void
  confirmReset: () => void
}): UiAction | undefined {
  const action = current ? validatedUiAction(result.message) : undefined
  switch (action?.type) {
    case 'replay_response': handlers.replay(); break
    case 'navigate_home': handlers.home(); break
    case 'change_language': handlers.changeLanguage(action.language); break
    case 'request_reset_confirmation': handlers.confirmReset(); break
  }
  return action
}
