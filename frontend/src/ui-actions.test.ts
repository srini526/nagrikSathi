import { describe, expect, it, vi } from 'vitest'
import { dispatchUiAction, validatedUiAction } from './ui-actions'
import type { ChatReply, UiAction } from './contracts'

const reply = (action: unknown, overrides: Partial<ChatReply> = {}) => ({
  status: 'ok', intent: 'follow_up', language: 'mr', active_scheme_id: 'ignoaps',
  scheme_cards: [{ id: 'ignoaps' }], application_steps: [], ui_actions: [action], ...overrides,
}) as ChatReply

describe('action authorization at dispatch', () => {
  it.each([
    ['open_assessment', { eligibility: { scheme_id: 'ignoaps' } }],
    ['open_checklist', { checklist: { scheme_id: 'ignoaps' } }],
    ['open_application_guidance', { application_steps: [{ text: 'Visit the official office' }] }],
  ])('binds %s to matching evidence and the active scheme', (type, evidence) => {
    const action = { type, scheme_id: 'ignoaps' }
    expect(validatedUiAction(reply(action))).toBeUndefined()
    expect(validatedUiAction(reply(action, evidence as Partial<ChatReply>))).toEqual(action)
    expect(validatedUiAction(reply({ ...action, scheme_id: 'shravan_bal' }, evidence as Partial<ChatReply>))).toBeUndefined()
  })

  it('rejects malformed, repeated and unsupported actions and accepts an older API response', () => {
    for (const value of [null, {}, { type: 'run_code' }, { type: 'navigate_home', url: '/' },
      { type: 'open_applicant_summary', confirmed_fields: ['phone'] }]) {
      expect(validatedUiAction(reply(value))).toBeUndefined()
    }
    const home = { type: 'navigate_home' } as const
    for (const overrides of [{ ui_actions: [home, home] }, { ui_actions: undefined }, { status: 'rejected' }] as Partial<ChatReply>[]) {
      expect(validatedUiAction(reply(home, overrides))).toBeUndefined()
    }
    expect(validatedUiAction(reply({ type: 'open_applicant_summary', confirmed_fields: ['age'] }))?.type).toBe('open_applicant_summary')
  })

  it.each([
    ['replay_response', 'repeat_previous_response', 'replay'],
    ['navigate_home', 'follow_up', 'home'],
    ['change_language', 'language_switching', 'changeLanguage'],
    ['request_reset_confirmation', 'confirm_reset_conversation', 'confirmReset'],
  ] as const)('dispatches %s once for an active response and ignores a stale one', (type, intent, name) => {
    const handlers = { replay: vi.fn(), home: vi.fn(), changeLanguage: vi.fn(), confirmReset: vi.fn() }
    const action = (type === 'change_language' ? { type, language: 'mr' } : { type }) satisfies UiAction
    const result = { message: reply(action, { intent }), voiceId: 'reply-id' }
    expect(dispatchUiAction(result, false, handlers)).toBeUndefined()
    expect(handlers[name]).not.toHaveBeenCalled()
    expect(dispatchUiAction(result, true, handlers)).toEqual(action)
    expect(handlers[name]).toHaveBeenCalledTimes(1)
  })
})
