// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChatReply } from './contracts'
import { assessmentLabel, translator } from './language'
import { ReplyAudio } from './media'
import * as media from './media'
import { SchemeInformation } from './scheme-information'
import { useConversation } from './use-conversation'
import { TranscriptReview, VoicePanel } from './voice-panel'

const example: ChatReply = {
  conversation_id: 'test-session', intent: 'checklist_generation', language: 'hi',
  display_text: 'पेंशन की जानकारी', status: 'degraded', eligibility: null, benefits: [], application_steps: [],
  scheme_cards: [{
    id: 'ignoaps', name: 'इंदिरा गांधी पेंशन', description: 'Example scheme record',
    verified_on: '2026-11-27', eligibility_criteria: [], limitations: [],
  }],
  checklist: {
    scheme_id: 'ignoaps', required_documents: [{ name: 'Proof of age', guidance: 'Show it at the office.' }],
    suggested_documents: [{ name: 'Copy', guidance: 'Keep a copy for yourself.' }],
    application_steps: [], sources: [], portals: [], limitations: [], disclaimer: 'Ask the receiving office.',
  },
  sources: [{ id: 'official', title: 'Official department page', url: 'https://sjsa.maharashtra.gov.in/' }],
}

let host: HTMLElement
let root: Root

beforeEach(() => {
  localStorage.clear()
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
})

afterEach(() => {
  act(() => root.unmount())
  host.remove()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('localized scheme UI', () => {
  it('uses distinct preliminary status labels in all three languages', () => {
    const statuses = ['potentially_eligible', 'criteria_not_met', 'insufficient_information',
      'requires_manual_verification', 'outside_supported_scope'] as const
    for (const language of ['en', 'hi', 'mr'] as const) {
      const labels = statuses.map((status) => assessmentLabel(status, language))
      expect(new Set(labels).size).toBe(statuses.length)
    }
    expect(assessmentLabel('potentially_eligible', 'en')).toBe('May be eligible')
  })

  it('offers a localized selection for each current candidate without changing the applicant', () => {
    const onChoose = vi.fn()
    const other = { ...example.scheme_cards[0], id: 'shravan_bal', name: 'श्रवण बाल' }
    const scheme_cards = [...example.scheme_cards, other]
    const reply: ChatReply = { ...example, checklist: null, scheme_cards,
      candidate_assessments: scheme_cards.map(({ id }) => ({
        scheme_id: id, status: 'insufficient_information', matched_criteria: [], unmet_criteria: [],
        reasons: [], missing_information: ['age'], related_schemes: [], disclaimer: 'Preliminary',
      })) }
    act(() => root.render(<SchemeInformation reply={reply} t={translator('hi')} language="hi" onChoose={onChoose}
      progress={{}} printActive={false} onToggle={vi.fn()} onPrint={vi.fn()} />))
    const choices = host.querySelectorAll<HTMLButtonElement>('.scheme-card > button')
    expect(choices).toHaveLength(2)
    expect(choices[1].getAttribute('aria-label')).toContain(other.name)
    act(() => choices[1].click())
    expect(onChoose).toHaveBeenCalledWith('पात्रता जाँचें श्रवण बाल')
  })

  it.each([
    ['potentially_eligible', 'satisfied', 'nextDocuments'],
    ['requires_manual_verification', 'manual_verification_required', 'nextReview'],
    ['insufficient_information', 'information_required', 'nextFact'],
    ['criteria_not_met', 'not_satisfied', 'nextCorrect'],
    ['outside_supported_scope', 'not_satisfied', 'nextState'],
  ] as const)('shows %s with an actionable, localized, cited explanation', (status, ruleStatus, next) => {
    for (const language of ['mr', 'hi', 'en'] as const) {
      const t = translator(language)
      const explanation = { en: 'Age rule', mr: 'वयाची अट', hi: 'उम्र की शर्त' }
      const reply: ChatReply = { ...example, language, checklist: null, eligibility: {
        scheme_id: 'ignoaps', status, missing_information: status === 'insufficient_information' ? ['age'] : [],
        matched_criteria: [], unmet_criteria: [], related_schemes: [], reasons: [], disclaimer: 'Preliminary only.',
        sources: example.sources, criteria: [{
          id: 'ignoaps.1', field: 'age', status: ruleStatus, route: 'ignoaps.1',
          text: 'Original requirement', source_ids: ['official'], explanation,
        }],
      } }
      act(() => root.render(<SchemeInformation reply={reply} language={language} t={t}
        progress={{}} printActive={false} onToggle={vi.fn()} onPrint={vi.fn()} />))
      expect(host.querySelector('.eligibility-status')?.textContent).toBe(assessmentLabel(status, language))
      expect(host.querySelector('.next-action')?.textContent).toContain(t(next))
      expect(host.querySelector('.decision-note')?.textContent).toContain(t('officialDecision'))
      const group = host.querySelector('[data-outcome="' + ruleStatus + '"]')!
      expect(group.textContent).toContain('Original requirement')
      if (ruleStatus !== 'information_required') expect(group.textContent).toContain(explanation[language])
      expect(group.querySelector('a')?.href).toBe(example.sources[0].url)
      expect(group.querySelector('summary')?.textContent).toBeTruthy()
    }
  })

  it('keeps different candidate explanations collapsed and separates unused routes from failures', () => {
    const scheme_cards = [example.scheme_cards[0], { ...example.scheme_cards[0], id: 'shravan_bal', name: 'श्रवण बाल' }]
    const reply: ChatReply = { ...example, scheme_cards, checklist: null, candidate_assessments:
      scheme_cards.map(({ id }) => ({
        scheme_id: id, status: 'potentially_eligible', missing_information: [], reasons: [], related_schemes: [],
        matched_criteria: [], unmet_criteria: [], disclaimer: 'Preliminary', sources: example.sources,
        criteria: [{ id: id + '.1', field: 'annual_income_inr', status: 'not_applicable', text: 'Unused income route',
          source_ids: ['official'], route: id + '.1', explanation: { en: 'Unused', mr: 'लागू नाही', hi: 'लागू नहीं' } }],
      })) }
    act(() => root.render(<SchemeInformation reply={reply} t={translator('hi')} language="hi"
      progress={{}} printActive={false} onToggle={vi.fn()} onPrint={vi.fn()} />))
    expect(host.querySelectorAll('.scheme-card > .eligibility-status')).toHaveLength(2)
    expect(host.querySelector('.scheme-card details[open]')).toBeNull()
    expect(host.querySelector('[data-outcome="not_satisfied"]')).toBeNull()
    expect(host.textContent).toContain(translator('hi')('unusedRoutes'))
    for (const card of scheme_cards) {
      const label = translator('hi')('whyResult') + ' · ' + card.name
      expect(host.querySelector('summary[aria-label="' + label + '"]')).toBeTruthy()
    }
  })

  it('renders real response fields and separates required and suggested documents', () => {
    const toggle = vi.fn()
    const print = vi.fn()
    act(() => root.render(<SchemeInformation reply={example} t={translator('hi')} language="hi"
      progress={{}} printActive={false} onToggle={toggle} onPrint={print} />))
    const checklist = host.querySelector<HTMLDetailsElement>('.checklist')!
    expect(checklist.open).toBe(true)
    expect(checklist.textContent).toContain('आधिकारिक रूप से ज़रूरी')
    expect(checklist.textContent).toContain('सुझाए गए दस्तावेज़')
    expect(checklist.textContent).toContain('Proof of age')
    expect(host.textContent).toContain('स्रोतों की विस्तृत जानकारी अंग्रेज़ी में है।')
    expect(host.querySelector('a')?.href).toBe(example.sources[0].url)
    act(() => checklist.querySelector('input')!.click())
    expect(toggle).toHaveBeenCalledOnce()
    const key = toggle.mock.calls[0][0]
    act(() => root.render(<SchemeInformation reply={example} t={translator('hi')} language="hi"
      progress={{ [key]: true }} printActive={false} onToggle={toggle} onPrint={print} />))
    expect(checklist.querySelector('progress')?.value).toBe(1)
    act(() => checklist.querySelector('button')!.click())
    expect(print).toHaveBeenCalledOnce()
  })
})

describe('conversation controls', () => {
  async function setup(failFirstStatus = false) {
    const fetch = vi.fn<typeof globalThis.fetch>()
    if (failFirstStatus) fetch.mockRejectedValueOnce(new TypeError('Network unavailable'))
    fetch.mockImplementation(async (url) => {
      if (String(url).endsWith('/voice/status')) return Response.json({
        transcription_available: true, synthesis_available: false,
        max_audio_seconds: 25, max_audio_bytes: 1000, audio_types: ['audio/webm'],
      })
      if (String(url).endsWith('/conversations')) return Response.json({ conversation_id: 'test-session' })
      return Response.json(example)
    })
    vi.stubGlobal('fetch', fetch)
    let current!: ReturnType<typeof useConversation>
    function Harness() {
      current = useConversation('http://localhost', true)
      const t = translator(current.language)
      return <>
        <VoicePanel chat={current} t={t} onType={() => undefined} />
        {current.transcript && <TranscriptReview chat={current} t={t} />}
        <button onClick={() => void current.submit('Pension documents')}>Send example</button>
        <button onClick={current.reset}>Reset</button>
        {current.turns.map((turn) => <p key={turn.id}>{turn.input}</p>)}
      </>
    }
    await act(async () => root.render(<Harness />))
    return { fetch, current: () => current }
  }

  it('retires obsolete evidence after corrections and removes previous applicant turns', async () => {
    const { fetch, current } = await setup()
    await act(async () => current().submit('Documents'))
    fetch.mockResolvedValueOnce(Response.json({ ...example, screening_changed: true, checklist: null }))
    await act(async () => current().submit('Actually 60'))
    expect(current().turns[0].superseded).toBe(true)
    expect(current().sessionVersion).toBe(1)
    fetch.mockResolvedValueOnce(Response.json({ ...example, applicant_changed: true }))
    await act(async () => current().submit('My mother'))
    expect(current().turns.map((turn) => turn.input)).toEqual(['My mother'])
  })

  it('pins the chosen language and discards a response that resolves after reset', async () => {
    const { fetch, current } = await setup()
    let complete!: (response: Response) => void
    fetch.mockImplementationOnce(async () => Response.json({ conversation_id: 'test-session' }))
    fetch.mockImplementationOnce(() => new Promise((resolve) => { complete = resolve }))
    act(() => current().changeLanguage('mr'))
    await act(async () => { void current().submit('Pension documents') })
    const [, chatRequest] = fetch.mock.calls.find(([url]) => String(url).endsWith('/chat'))!
    expect(JSON.parse(String(chatRequest?.body)).language).toBe('mr')
    act(() => current().reset())
    await act(async () => complete(Response.json(example)))
    expect(current().turns).toEqual([])
    expect(current().language).toBe('mr')
    expect(fetch.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(true)
  })

  it('recovers voice capability after an initial network failure', async () => {
    const { fetch, current } = await setup(true)
    expect(current().voice).toBeNull()
    await act(async () => current().retryVoiceStatus())
    expect(current().voice?.transcription_available).toBe(true)
    expect(fetch.mock.calls.filter(([url]) => String(url).endsWith('/voice/status'))).toHaveLength(2)
  })

  it('keeps a new chat request active after a stale stop action and submits it once', async () => {
    const { fetch, current } = await setup()
    const spokenReply = () => Response.json(example, { headers: { 'X-Voice-Response-Id': 'test-audio' } })
    fetch.mockImplementationOnce(async () => Response.json({ conversation_id: 'test-session' }))
    fetch.mockImplementationOnce(async () => spokenReply())
    await act(async () => current().submit('First turn'))
    let finishAudio!: (response: Response) => void
    fetch.mockImplementationOnce(() => new Promise((resolve) => { finishAudio = resolve }))
    await act(async () => current().play())
    const oldStop = current().stop
    let finishChat!: (response: Response) => void
    fetch.mockImplementationOnce(() => new Promise((resolve) => { finishChat = resolve }))
    await act(async () => {
      void current().submit('New turn')
      void current().submit('Duplicate turn')
      oldStop()
    })
    const chatCalls = fetch.mock.calls.filter(([url]) => String(url).endsWith('/chat'))
    expect(chatCalls).toHaveLength(2)
    expect(chatCalls.at(-1)?.[1]?.signal?.aborted).toBe(false)
    await act(async () => {
      finishAudio(new Response(null, { status: 503 }))
      finishChat(spokenReply())
    })
    expect(current().turns.map(({ input }) => input)).toEqual(['First turn', 'New turn'])
    expect(current().error).toBeUndefined()
  })

  it('requires consent and localizes denied microphone access', async () => {
    const getUserMedia = vi.fn().mockRejectedValue(new DOMException('denied', 'NotAllowedError'))
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia } })
    vi.stubGlobal('MediaRecorder', class { static isTypeSupported() { return true } })
    const { current } = await setup()
    try {
      const mic = host.querySelector<HTMLButtonElement>('.mic-button')!
      expect(mic.disabled).toBe(true)
      expect(getUserMedia).not.toHaveBeenCalled()
      act(() => { current().changeLanguage('hi'); current().setConsent(true) })
      await act(async () => mic.click())
      expect(host.querySelector('[role=alert]')?.textContent).toContain('माइक्रोफ़ोन की अनुमति नहीं मिली')
      expect(getUserMedia).toHaveBeenCalledOnce()
    } finally {
      Reflect.deleteProperty(navigator, 'mediaDevices')
    }
  })

  it('stops spoken instructions before the microphone permission request', async () => {
    const pause = vi.spyOn(ReplyAudio.prototype, 'clear')
    const getUserMedia = vi.fn().mockRejectedValue(new DOMException('denied', 'NotAllowedError'))
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia } })
    vi.stubGlobal('MediaRecorder', class { static isTypeSupported() { return true } })
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => undefined)
    vi.spyOn(HTMLMediaElement.prototype, 'load').mockImplementation(() => undefined)
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
    const { current } = await setup()
    try {
      act(() => { current().setConsent(true); current().toggleGuide() })
      expect(current().guidePlaying).toBe(true)
      await act(async () => { await current().record() })
      expect(current().guidePlaying).toBe(false)
      expect(pause.mock.invocationCallOrder.at(-1)!).toBeLessThan(getUserMedia.mock.invocationCallOrder[0])
    } finally {
      Reflect.deleteProperty(navigator, 'mediaDevices')
    }
  })

  it('keeps voice review manual by default and only auto-sends opted-in, safe questions', async () => {
    const { fetch, current } = await setup()
    const record = vi.spyOn(media, 'startRecording').mockResolvedValue({ stop: vi.fn() })
    vi.useFakeTimers()
    try {
      fetch.mockResolvedValueOnce(Response.json({ conversation_id: 'test-session' }))
      fetch.mockResolvedValueOnce(Response.json({ ...example, active_scheme_id: 'ignoaps', language: current().language }))
      await act(async () => current().submit('IGNOAPS eligibility'))
      act(() => current().setConsent(true))
      const review = async (safe: boolean) => {
        await act(async () => current().record())
        fetch.mockResolvedValueOnce(Response.json({ transcript: 'What documents do I need?', auto_submit_safe: safe }))
        await act(async () => record.mock.lastCall![0].onComplete(new Blob(['fixture'], { type: 'audio/webm' })))
      }
      await review(true)
      expect(current().countdown).toBeUndefined()
      act(() => { current().discardTranscript(); current().setAutoReview(true) })
      await review(false)
      expect(current().countdown).toBeUndefined()
      act(() => current().discardTranscript())
      await review(true)
      expect(current().countdown).toBe(5)
      act(() => current().stopAutoSend())
      await act(() => vi.advanceTimersByTimeAsync(5000))
      expect(fetch.mock.calls.filter(([url]) => String(url).endsWith('/chat'))).toHaveLength(1)
      act(() => current().discardTranscript())
      await review(true)
      await act(() => vi.advanceTimersByTimeAsync(5000))
      expect(fetch.mock.calls.filter(([url]) => String(url).endsWith('/chat'))).toHaveLength(2)
      expect(current().transcript).toBeUndefined()
    } finally {
      vi.useRealTimers()
    }
  })

  it('aborts recording and clears audio on resume after the inactivity deadline', async () => {
    const { fetch, current } = await setup()
    const audio = vi.spyOn(ReplyAudio.prototype, 'clear')
    const recording = vi.spyOn(media, 'startRecording').mockResolvedValue({ stop: vi.fn() })
    vi.useFakeTimers()
    try {
      await act(async () => current().submit('Pension documents'))
      act(() => current().setConsent(true))
      await act(async () => current().record())
      const options = recording.mock.lastCall![0]
      audio.mockClear()
      vi.setSystemTime(Date.now() + 24 * 60 * 60 * 1000)
      await act(async () => window.dispatchEvent(new Event('focus')))
      expect(options.signal.aborted).toBe(true)
      expect(audio).toHaveBeenCalledTimes(2)
      expect(current().phase).toBe('idle')
      expect(current().audioReady).toBe(false)
      expect(current().turns).toEqual([])
      await act(async () => options.onComplete(new Blob(['late recording'])))
      expect(fetch.mock.calls.some(([url]) => String(url).endsWith('/voice/transcribe'))).toBe(false)
    } finally {
      vi.useRealTimers()
    }
  })
})
