// @vitest-environment jsdom
import { act, StrictMode } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from './main'

type Stage = 'transcribe' | 'chat' | 'synthesize'
type Pending = { resolve: (response: Response) => void; signal?: AbortSignal | null }

const streams: Track[] = []
const audio: TestAudio[] = []
const transcripts: { transcript: string; auto_submit_safe?: true; language_code?: string; language_probability?: number }[] = []
const calls: Stage[] = []
const contexts: TestContext[] = []
let host: HTMLElement
let root: Root
let rms: number
let show: DocumentVisibilityState
let held: Stage | undefined
let pending: Pending | undefined
let override: Partial<Record<Stage, () => Response>>
let ttl: number
let speechAvailable: boolean
let failPlayback: boolean
let permission: EventTarget & { state: PermissionState }

class Track extends EventTarget {
  readyState: MediaStreamTrackState = 'live'
  stop = vi.fn(() => { this.readyState = 'ended' })
}

function stream() {
  const track = new Track()
  streams.push(track)
  return { getTracks: () => [track] }
}

const getUserMedia = vi.fn(async () => stream())

class TestRecorder {
  static isTypeSupported = () => true
  state = 'inactive'
  mimeType = 'audio/webm'
  onstop?: () => void
  ondataavailable?: (event: { data: Blob }) => void

  start() { this.state = 'recording' }

  stop() {
    this.state = 'inactive'
    setTimeout(() => {
      this.ondataavailable?.({ data: new Blob(['recording fixture']) })
      this.onstop?.()
    }, 0)
  }
}

class TestContext {
  close = vi.fn(async () => {})
  resume = vi.fn(async () => {})
  createMediaStreamSource = () => ({ connect: () => {} })
  createAnalyser = () => ({
    fftSize: 8,
    getFloatTimeDomainData: (samples: Float32Array) => { samples.fill(rms) },
  })

  constructor() { contexts.push(this) }
}

class TestAudio {
  onended?: (() => void) | null
  onerror?: (() => void) | null
  currentTime = 0
  play = vi.fn(async () => { if (failPlayback) throw new DOMException('blocked', 'NotAllowedError') })
  pause = vi.fn()
  removeAttribute = vi.fn()
  load = vi.fn()

  constructor() { audio.push(this) }
}

function response(stage: Stage) {
  if (override[stage]) return override[stage]!()
  if (stage === 'transcribe') return Response.json(transcripts.shift() ?? { transcript: 'Yes' })
  if (stage === 'synthesize') return new Response('WAV fixture', { headers: { 'Content-Type': 'audio/wav' } })
  return Response.json({
    conversation_id: 'session', intent: 'eligibility_assessment', language: 'en',
    display_text: 'A grounded pension reply.', status: 'ok', active_scheme_id: 'ignoaps',
    eligibility: null, scheme_cards: [], benefits: [], application_steps: [], sources: [],
  }, { headers: { 'X-Voice-Response-Id': 'response-' + calls.filter((value) => value === 'chat').length } })
}

beforeEach(() => {
  localStorage.clear()
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'performance'] })
  vi.stubEnv('VITE_FINALE_VOICE_LOOP', 'true')
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  streams.length = audio.length = calls.length = transcripts.length = contexts.length = 0
  rms = 0.004
  show = 'visible'
  pending = held = undefined
  override = {}
  ttl = 1800
  speechAvailable = true
  failPlayback = false
  permission = Object.assign(new EventTarget(), { state: 'granted' as PermissionState })
  vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => show)
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  vi.spyOn(navigator, 'language', 'get').mockReturnValue('en-IN')
  vi.stubGlobal('navigator', Object.assign(Object.create(navigator), {
    mediaDevices: { getUserMedia },
    permissions: { query: async () => permission },
  }))
  getUserMedia.mockClear()
  vi.stubGlobal('AudioContext', TestContext)
  vi.stubGlobal('MediaRecorder', TestRecorder)
  vi.stubGlobal('Audio', TestAudio)
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL() { return 'blob:audio-fixture' }
    static revokeObjectURL() {}
  })
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const path = new URL(url).pathname
    if (path === '/api/health') return Response.json({ status: 'ok' })
    if (path === '/api/voice/status') return Response.json({
      transcription_available: speechAvailable, synthesis_available: speechAvailable,
      max_audio_seconds: 25, max_audio_bytes: 2_097_152, audio_types: ['audio/webm'],
    })
    if (path === '/api/conversations') return Response.json({ conversation_id: 'session', expires_in_seconds: ttl })
    if (path === '/api/conversations/session') return new Response(null, { status: 204 })
    const stage = path.split('/').at(-1) as Stage
    calls.push(stage)
    if (held === stage) return new Promise<Response>((resolve) => { pending = { resolve, signal: init?.signal } })
    return response(stage)
  }))
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
})

afterEach(() => {
  act(() => root.unmount())
  host.remove()
  vi.useRealTimers()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const mount = () => act(async () => { root.render(<StrictMode><App apiUrl="https://api.example" /></StrictMode>) })
const button = (selector: string) => host.querySelector<HTMLButtonElement>(selector)!
const click = (selector: string) => act(async () => button(selector).click())
const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
const phase = () => host.querySelector('.voice-panel')?.getAttribute('data-phase')
const loop = () => host.querySelector('.voice-panel')?.getAttribute('data-loop-state')
const send = () => click('.review button[type=submit]')

async function utterance(ms = 300) {
  rms = 0.004
  await advance(550)
  rms = 0.045
  await advance(ms)
  rms = 0.004
  await advance(1250)
}

async function start() {
  await mount()
  await click('.voice-panel .consent input')
  expect(getUserMedia).not.toHaveBeenCalled()
  await click('.loop-start')
}

it('runs three turns, keeps the microphone off during playback and confirms facts before sending', async () => {
  transcripts.push(
    { transcript: 'My age is 68' },
    { transcript: 'What documents do I need?', auto_submit_safe: true },
    { transcript: 'Yes' },
  )
  await start()
  await click('header dialog label:nth-of-type(2) input')
  expect(phase()).toBe('recording')
  await utterance()
  expect(calls).toEqual(['transcribe'])
  expect(streams[0].stop).toHaveBeenCalledOnce()
  expect(contexts[0].close).toHaveBeenCalledOnce()
  await advance(6000)
  expect(calls).toEqual(['transcribe'])
  expect(host.querySelector<HTMLTextAreaElement>('#transcript')?.value).toBe('My age is 68')
  await send()
  expect(phase()).toBe('speaking')
  expect(calls).toEqual(['transcribe', 'chat', 'synthesize'])
  expect(getUserMedia).toHaveBeenCalledOnce()
  await advance(1400)
  expect(getUserMedia).toHaveBeenCalledOnce()
  const ended = audio[0].onended!
  await act(async () => { ended(); ended() })
  expect(getUserMedia).toHaveBeenCalledTimes(2)
  expect(phase()).toBe('recording')

  await utterance()
  expect(host.querySelector('[role=timer]')?.textContent).toContain('5')
  await advance(4800)
  expect(calls).toEqual(['transcribe', 'chat', 'synthesize', 'transcribe'])
  await advance(200)
  expect(phase()).toBe('speaking')
  await click('.loop-interrupt')
  expect(getUserMedia).toHaveBeenCalledTimes(3)
  expect(phase()).toBe('recording')
  await utterance(150)
  expect(phase()).toBe('confirming')
  expect(host.querySelector('[role=timer]')).toBeNull()
  expect(host.querySelector<HTMLTextAreaElement>('#transcript')?.value).toBe('Yes')
  await send()
  expect(calls).toEqual(Array.from({ length: 3 }, () => ['transcribe', 'chat', 'synthesize']).flat())
  const lastEnded = audio.at(-1)!.onended!
  await click('.loop-end')
  await act(async () => lastEnded())
  expect(loop()).toBe('stopped')
  expect(getUserMedia).toHaveBeenCalledTimes(3)
})

it('does not upload sustained background noise, a click, or a silent manual stop', async () => {
  await start()
  rms = 0.031
  await advance(650)
  rms = 0.5
  await advance(50)
  rms = 0.031
  await advance(14_350)
  expect(loop()).toBe('error')
  expect(calls).toEqual([])
  expect(streams[0].stop).toHaveBeenCalledOnce()
  await click('.loop-start')
  await click('.mic-button')
  await advance(10)
  expect(calls).toEqual([])
  expect(loop()).toBe('error')
})

it('supports finishing detected speech manually', async () => {
  await start()
  await advance(550)
  rms = 0.05
  await advance(300)
  await click('.mic-button')
  await advance(1)
  expect(phase()).toBe('confirming')
  expect(calls).toEqual(['transcribe'])
})

it.each([
  ['permission', undefined],
  ['recording', undefined],
  ['transcribing', 'transcribe'],
  ['confirming', undefined],
  ['thinking', 'chat'],
  ['synthesizing', 'synthesize'],
  ['speaking', undefined],
] as const)('stops during %s and ignores late events', async (expected, stage) => {
  held = stage
  let grant: ((value: ReturnType<typeof stream>) => void) | undefined
  if (expected === 'permission') {
    getUserMedia.mockImplementationOnce(() => new Promise((resolve) => { grant = resolve }))
  }
  await start()
  if (['transcribing', 'confirming', 'thinking', 'synthesizing', 'speaking'].includes(expected)) await utterance()
  if (['thinking', 'synthesizing', 'speaking'].includes(expected)) await send()
  expect(phase()).toBe(expected)
  const ended = audio.at(-1)?.onended
  await click('.loop-end')
  await act(async () => {
    if (grant) grant(stream())
    if (pending && stage) {
      expect(pending.signal?.aborted).toBe(true)
      pending.resolve(response(stage))
    }
    ended?.()
  })
  await advance(100)
  expect(loop()).toBe('stopped')
  expect(phase()).toBe('idle')
  expect(getUserMedia).toHaveBeenCalledOnce()
  expect(streams.every((track) => track.readyState === 'ended')).toBe(true)
  expect(host.querySelector('#transcript')).toBeNull()
})

it.each(['transcribe', 'chat', 'synthesize'] as const)('stops with no retries when %s fails', async (stage) => {
  override[stage] = () => Response.json({ detail: 'Unavailable' }, { status: 503 })
  await start()
  await utterance()
  if (stage !== 'transcribe') await send()
  expect(loop()).toBe('error')
  expect(host.querySelector('[role=alert]')).not.toBeNull()
  await advance(20_000)
  expect(getUserMedia).toHaveBeenCalledOnce()
  expect(calls.filter((value) => value === stage)).toHaveLength(1)
  expect(streams[0].readyState).toBe('ended')
})

it.each([true, false])('stops for a private response from %s', async (raw) => {
  if (raw) override.transcribe = () => Response.json({ detail: 'Audio contains private information' }, { status: 422 })
  else {
    transcripts.push({ transcript: 'Private test fixture input' })
    override.chat = () => Response.json({
      conversation_id: 'session', language: 'en', display_text: 'Please omit private information.',
      status: 'rejected', scheme_cards: [], eligibility: null, checklist: null, sources: [],
    })
  }
  await start()
  await utterance()
  if (!raw) await send()
  expect(loop()).toBe('error')
  expect(calls).toEqual(raw ? ['transcribe'] : ['transcribe', 'chat'])
  expect(host.textContent).not.toContain('Private test fixture input')
})

it('stops with a localized error on audio playback denial and offers the manual fallback', async () => {
  failPlayback = true
  await start()
  await utterance()
  await send()
  expect(loop()).toBe('error')
  expect(host.querySelector('[role=alert]')?.textContent).toContain('play')
  await click('.loop-manual')
  expect(loop()).toBe('idle')
  await click('.mic-button')
  expect(phase()).toBe('recording')
  await advance(16_000)
  expect(phase()).toBe('recording')
})

it('stops on microphone denial and on revocation', async () => {
  getUserMedia.mockRejectedValueOnce(new DOMException('denied', 'NotAllowedError'))
  await start()
  expect(loop()).toBe('error')
  await click('.loop-start')
  expect(phase()).toBe('recording')
  await act(async () => {
    permission.state = 'denied'
    permission.dispatchEvent(new Event('change'))
  })
  expect(loop()).toBe('error')
  expect(streams[0].readyState).toBe('ended')
  expect(calls).toEqual([])
})

it('does not restart on tab return, navigation or BFCache restoration', async () => {
  await start()
  await act(async () => {
    show = 'hidden'
    document.dispatchEvent(new Event('visibilitychange'))
  })
  expect(loop()).toBe('paused')
  await act(async () => {
    show = 'visible'
    document.dispatchEvent(new Event('visibilitychange'))
  })
  expect(getUserMedia).toHaveBeenCalledOnce()
  await click('.loop-start')
  await click('.brand')
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(streams[1].readyState).toBe('ended')
  await click('.loop-start')
  await utterance()
  expect(phase()).toBe('confirming')
  await act(async () => {
    window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true }))
    window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))
  })
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(host.querySelector('#transcript')).toBeNull()
  expect(getUserMedia).toHaveBeenCalledTimes(3)
})

it('expires the conversation during playback and cancels an ended callback', async () => {
  ttl = 2
  await start()
  await utterance()
  await send()
  const ended = audio[0].onended!
  await advance(2000)
  await act(async () => ended())
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(getUserMedia).toHaveBeenCalledOnce()
  expect(loop()).toBe('idle')
})

it('stops during transcript review at the continuous session limit', async () => {
  await start()
  await utterance()
  await advance(300_000)
  expect(loop()).toBe('error')
  expect(host.querySelector('[role=alert]')?.textContent).toContain('five-minute')
  expect(calls).toEqual(['transcribe'])
  expect(host.querySelector('#transcript')).toBeNull()
})

it('stops on a spoken reset request and after explicit confirmation clears the session', async () => {
  override.chat = () => Response.json({
    conversation_id: 'session', language: 'en', display_text: 'Start a new conversation?',
    intent: 'confirm_reset_conversation', status: 'ok', scheme_cards: [], sources: [],
    ui_actions: [{ type: 'request_reset_confirmation' }],
  })
  await start()
  const dialog = host.querySelector('#reset-heading')!.closest('dialog')!
  dialog.showModal = () => { dialog.open = true }
  dialog.close = () => { dialog.open = false }
  await utterance()
  expect(dialog.open).toBe(false)
  await send()
  expect(dialog.open).toBe(true)
  expect(loop()).toBe('paused')
  expect(calls).toEqual(['transcribe', 'chat'])
  await click('#reset-heading ~ .actions .primary-button')
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(dialog.open).toBe(false)
  expect(getUserMedia).toHaveBeenCalledOnce()
})

it.each(['flag off', 'speech unavailable'] as const)('retains the text input with %s', async (scenario) => {
  if (scenario === 'flag off') vi.stubEnv('VITE_FINALE_VOICE_LOOP', 'false')
  else speechAvailable = false
  await mount()
  expect(host.querySelector('.loop-start')).toBeNull()
  expect(button('.suggestion').disabled).toBe(false)
  expect(getUserMedia).not.toHaveBeenCalled()
})


it('keeps a grounded reply visible and pauses automatic recording on a reported chat provider failure', async () => {
  override.chat = () => Response.json({
    conversation_id: 'session', language: 'en', display_text: 'A deterministic response is available.',
    status: 'degraded', provider_failed: true, scheme_cards: [], sources: [],
  }, { headers: { 'X-Voice-Response-Id': 'degraded-response' } })
  await start()
  await utterance()
  await send()
  expect(loop()).toBe('error')
  expect(host.querySelector('.focused-reply')?.textContent).toContain('A deterministic response is available.')
  expect(calls).toEqual(['transcribe', 'chat'])
  expect(getUserMedia).toHaveBeenCalledOnce()
})


it('keeps display immediate, accounts for human review once, and plays the same current audio locally', async () => {
  const durations = new Map<string, number>()
  vi.spyOn(performance, 'measure').mockImplementation((name, options) => {
    if (typeof options === 'object' && options.duration !== undefined) durations.set(name, options.duration)
    return {} as PerformanceMeasure
  })
  vi.spyOn(performance, 'clearMeasures').mockImplementation((name) => { if (name) durations.delete(name) })
  override.chat = () => Response.json({
    conversation_id: 'session', intent: 'eligibility_assessment', language: 'en',
    display_text: 'Preliminary verified evidence.', status: 'ok', active_scheme_id: 'ignoaps',
    eligibility: null, scheme_cards: [], benefits: [], application_steps: [], sources: [],
  }, { headers: { 'X-Voice-Response-Id': 'same-audio', 'Server-Timing': 'retrieval;dur=2.5, llm;dur=11.5' } })
  override.synthesize = () => new Response('WAV fixture', { headers: {
    'Content-Type': 'audio/wav', 'Server-Timing': 'tts-generation;dur=200',
  } })
  held = 'synthesize'
  await start()
  await utterance()
  await advance(2500)
  await send()
  expect(phase()).toBe('synthesizing')
  expect(host.querySelector('.focused-reply')?.textContent).toContain('Preliminary verified evidence.')
  await advance(250)
  await act(async () => pending!.resolve(response('synthesize')))
  expect(phase()).toBe('speaking')
  const duration = (name: string) => durations.get('nagriksaathi.voice.' + name)
  expect(duration('turn')! - duration('system')!).toBeCloseTo(duration('confirmation')!)
  expect(duration('confirmation')).toBeGreaterThanOrEqual(2500)
  expect(duration('tts')).toBeGreaterThanOrEqual(250)
  expect(duration('tts-generation')).toBe(200)
  expect(duration('retrieval')).toBe(2.5)
  expect(duration('llm')).toBe(11.5)
  await act(async () => audio[0].onended?.())
  await utterance()
  await send()
  expect(calls).toEqual(['transcribe', 'chat', 'synthesize', 'transcribe', 'chat'])
  expect(audio).toHaveLength(1)
  expect(duration('cache-browser')).toBe(0)
  expect(duration('tts-generation')).toBeUndefined()
})


it.each([
  ['en', 'English', 'Confirmed', 'Applicant', 'Speaking…'],
  ['mr', 'मराठी', 'पुष्टी झाली', 'अर्जदाराच्या', 'बोलत आहे…'],
  ['hi', 'हिन्दी', 'पुष्टि हो गई', 'आवेदक', 'बोल रहे हैं…'],
] as const)('renders the refined %s voice state and scoped progress', async (language, name, confirmed, applicant, speaking) => {
  vi.stubEnv('VITE_FINALE_VOICE_UI', 'true')
  localStorage.setItem('nagriksaathi.language', language)
  let changed = false
  override.chat = () => Response.json({
    conversation_id: 'session', intent: 'eligibility_assessment', language,
    display_text: 'Verified pension reply.', status: 'ok', active_scheme_id: 'ignoaps',
    eligibility: null, scheme_cards: [], benefits: [], application_steps: [], sources: [],
    applicant_progress: {
      confirmed_fields: changed ? [] : ['age'], missing_fields: ['is_bpl'],
      scheme: { id: 'ignoaps', name: 'IGNOAPS' },
    },
  }, { headers: { 'X-Voice-Response-Id': 'reply-test' } })
  await start()
  expect(host.querySelector('.voice-ui.voice-mode')).not.toBeNull()
  expect(phase()).toBe('recording')
  await advance(550)
  rms = 0.04
  await advance(300)
  expect(Number(host.querySelector<HTMLElement>('.mic-frame')?.style.getPropertyValue('--voice-level'))).toBeGreaterThan(0)
  rms = 0.004
  await advance(1250)
  await send()
  expect(host.querySelector('#voice-activity')?.textContent).toContain(speaking)
  expect(host.querySelector('.audio-level')).toBeNull()
  expect(host.querySelector('.voice-language')?.textContent).toBe(name)
  expect(host.querySelector('.selected-scheme')?.textContent).toContain('IGNOAPS')
  expect(host.querySelector('.applicant-progress summary')?.textContent).toContain(applicant)
  expect(host.querySelector('.applicant-progress h3')?.textContent).toBe(confirmed)
  expect(host.querySelectorAll('.quick-action-grid button')).toHaveLength(5)
  expect(button('.quick-action-grid button').disabled).toBe(true)
  await click('.loop-end')
  changed = true
  await click('.quick-action-grid button')
  expect(calls.filter((stage) => stage === 'chat')).toHaveLength(2)
  expect(host.querySelector('.applicant-progress')?.textContent).not.toContain(confirmed)
})


it('keeps one continuous session and dashboard language across Marathi, English and Hindi', async () => {
  vi.stubEnv('VITE_FINALE_VOICE_UI', 'true')
  localStorage.setItem('nagriksaathi.language', 'mr')
  const messages = [
    { transcript: 'मला सरकारी योजनांची माहिती पाहिजे.', language_code: 'mr-IN', language_probability: .97 },
    { transcript: 'What documents do I need?', language_code: 'en-IN', language_probability: .98 },
    { transcript: 'इसके लिए आवेदन कहाँ करना है?', language_code: 'hi-IN', language_probability: .99 },
  ]
  const replies = [
    ['mr', 'तुम्हाला कोणती योजना तपासायची आहे?'],
    ['en', 'Start with proof of age.'],
    ['hi', 'आवेदन तलाठी कार्यालय में करें।'],
  ]
  transcripts.push(...messages)
  let index = 0
  override.chat = () => {
    const [language, display_text] = replies[index++]
    return Response.json({
      conversation_id: 'session', intent: 'scheme_information', language, input_language: language,
      display_text, status: 'ok', active_scheme_id: 'ignoaps', scheme_cards: [],
      benefits: [], application_steps: [], sources: [],
    }, { headers: { 'X-Voice-Response-Id': 'fixture-id' } })
  }

  await start()
  for (const [language, rendered] of replies) {
    await utterance()
    await send()
    expect(phase()).toBe('speaking')
    expect(loop()).toBe('active')
    expect(host.querySelector('.voice-mode p[lang="' + language + '"]')?.textContent).toBe(rendered)
    expect(host.querySelector('.voice-language [lang]')?.getAttribute('lang')).toBe(language)
    expect(document.documentElement.lang).toBe('mr')
    expect(localStorage.getItem('nagriksaathi.language')).toBe('mr')
    await act(async () => audio.at(-1)?.onended?.())
  }
  const requests = vi.mocked(fetch).mock.calls
  expect(requests.filter(([url, init]) => new URL(String(url)).pathname === '/api/conversations' && init?.method === 'POST')).toHaveLength(1)
  const chats = requests.filter(([url]) => new URL(String(url)).pathname === '/api/chat')
  expect(chats.map(([url, init]) => {
    const query = new URL(String(url)).searchParams
    const body = JSON.parse(String(init?.body))
    return [body.conversation_id, body.language, query.get('speech_language_code'), query.get('speech_language_probability')]
  })).toEqual(messages.map((message) => ['session', 'mr', message.language_code, String(message.language_probability)]))
  expect(calls.filter((stage) => stage === 'synthesize')).toHaveLength(3)
})

it('drops stale recognition metadata when a manual transcript is edited into another language', async () => {
  vi.stubEnv('VITE_FINALE_VOICE_LOOP', 'false')
  transcripts.push({ transcript: 'मला माहिती पाहिजे.', language_code: 'mr-IN', language_probability: .94 })
  await mount()
  await click('.voice-panel .consent input')
  await click('.mic-button')
  await click('.mic-button')
  await advance(1)
  const review = host.querySelector<HTMLTextAreaElement>('#transcript')!
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(review, 'What documents do I need?')
    review.dispatchEvent(new Event('input', { bubbles: true }))
  })
  await send()
  const call = vi.mocked(fetch).mock.calls.find(([url]) => new URL(String(url)).pathname === '/api/chat')!
  expect(new URL(String(call[0])).search).toBe('')
  expect(JSON.parse(String(call[1]?.body)).message).toBe('What documents do I need?')
  expect(calls).toEqual(['transcribe', 'chat', 'synthesize'])
})

it('keeps the focused F4 layout when the UI flag is disabled', async () => {
  vi.stubEnv('VITE_FINALE_VOICE_UI', 'false')
  await start()
  expect(host.querySelector('.voice-mode')).not.toBeNull()
  expect(host.querySelector('.voice-aura')).toBeNull()
  expect(button('.mic-button').disabled).toBe(false)
})
