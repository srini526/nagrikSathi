// @vitest-environment jsdom
import { act, StrictMode } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from './main'

const apiUrl = 'https://api.example'
const health = () => Response.json({ status: 'ok' })
const voice = () => Response.json({ transcription_available: true, synthesis_available: true })
const fetchMock = vi.fn<typeof fetch>()
const paths = () => fetchMock.mock.calls.map(([url]) => new URL(String(url)).pathname)
let host: HTMLElement
let root: Root

beforeEach(() => {
  localStorage.clear()
  vi.useFakeTimers()
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  vi.stubGlobal('fetch', fetchMock)
  vi.spyOn(navigator, 'language', 'get').mockReturnValue('en-IN')
  vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
  fetchMock.mockReset()
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
})

afterEach(() => {
  act(() => root.unmount())
  host.remove()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const mount = (url = apiUrl) => act(async () => {
  root.render(<StrictMode><App apiUrl={url} /></StrictMode>)
})
const advance = (milliseconds: number) => act(() => vi.advanceTimersByTimeAsync(milliseconds))
const button = (selector: string) => host.querySelector<HTMLButtonElement>(selector)!
const serviceStatus = () => host.querySelector('#service-status')?.textContent

it('checks a warm backend immediately once and checks voice only after health succeeds', async () => {
  fetchMock.mockResolvedValueOnce(health()).mockResolvedValueOnce(voice())
  await mount()

  expect(paths()).toEqual(['/api/health', '/api/voice/status'])
  expect(serviceStatus()).toBeUndefined()
  expect(button('.suggestion').disabled).toBe(false)
  await advance(90_000)
  expect(fetchMock).toHaveBeenCalledTimes(2)
})

it('waits through cold startup without treating a loading page or alternate JSON as ready', async () => {
  let finishHealth!: (response: Response) => void
  fetchMock.mockResolvedValueOnce(new Response(null, { status: 503 }))
    .mockResolvedValueOnce(new Response('<title>Waking up</title>'))
    .mockResolvedValueOnce(Response.json({ status: 'starting' }))
    .mockImplementationOnce(() => new Promise((resolve) => { finishHealth = resolve }))
    .mockResolvedValueOnce(voice())
  const guide = vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
  vi.spyOn(HTMLMediaElement.prototype, 'load').mockImplementation(() => undefined)
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => undefined)
  await mount()

  expect(serviceStatus()).toBe('Connecting to NagrikSaathi…')
  expect(host.querySelector('h1')?.textContent).toBe('Namaste, how can we help?')
  expect(button('.mic-button').disabled).toBe(true)
  expect(button('.suggestion').disabled).toBe(true)
  act(() => {
    button('.language-trigger').click()
  })
  act(() => button('[role=menuitemradio][lang=mr]').click())
  expect(serviceStatus()).toBe('नागरिकसाथीशी जोडत आहे…')
  act(() => button('.guide-button').click())
  expect(guide).toHaveBeenCalledOnce()
  expect(guide.mock.contexts[0]).toHaveProperty('src', new URL('/guide/mr.mp3', location.href).href)
  act(() => button('.type-link').click())
  const draft = host.querySelector<HTMLTextAreaElement>('#message')!
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(draft, 'पात्रता तपासा')
    draft.dispatchEvent(new Event('input', { bubbles: true }))
  })
  expect(button('.send-button').disabled).toBe(true)
  act(() => { draft.form!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
  expect(paths()).toEqual(['/api/health'])

  await advance(40_000)
  expect(paths()).toEqual(Array(4).fill('/api/health'))
  expect(button('.send-button').disabled).toBe(true)
  expect(serviceStatus()).toBe('नागरिकसाथीशी जोडत आहे…')

  await act(async () => finishHealth(health()))
  expect(serviceStatus()).toBeUndefined()
  expect(button('.send-button').disabled).toBe(false)
  expect(draft.value).toBe('पात्रता तपासा')
  expect(paths().at(-1)).toBe('/api/voice/status')
})

it('aborts an unfinished request at 90 seconds, ignores its late success, and retries manually once', async () => {
  let finishExpired!: (response: Response) => void
  fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finishExpired = resolve }))
    .mockResolvedValueOnce(health()).mockResolvedValueOnce(voice())
  await mount()
  const signal = fetchMock.mock.calls[0][1]?.signal
  await advance(89_999)
  expect(signal?.aborted).toBe(false)
  expect(serviceStatus()).toBe('Connecting to NagrikSaathi…')
  await advance(1)
  expect(signal?.aborted).toBe(true)
  expect(serviceStatus()).toContain('Could not connect')
  await act(async () => finishExpired(health()))
  expect(paths()).toEqual(['/api/health'])
  expect(button('.suggestion').disabled).toBe(true)

  const retry = button('.service-alert button')
  await act(async () => { retry.click(); retry.click() })
  expect(paths()).toEqual(['/api/health', '/api/health', '/api/voice/status'])
  expect(serviceStatus()).toBeUndefined()
})

it('backs off failed requests, stops after the deadline and recovers on reconnect', async () => {
  fetchMock.mockRejectedValue(new TypeError('Network unavailable'))
  await mount()
  await advance(999)
  expect(fetchMock).toHaveBeenCalledTimes(1)
  await advance(1)
  expect(fetchMock).toHaveBeenCalledTimes(2)
  await advance(1_999)
  expect(fetchMock).toHaveBeenCalledTimes(2)
  await advance(1)
  expect(fetchMock).toHaveBeenCalledTimes(3)
  await advance(87_000)
  expect(serviceStatus()).toContain('Could not connect')
  expect(paths()).toEqual(Array(14).fill('/api/health'))
  await advance(60_000)
  expect(fetchMock).toHaveBeenCalledTimes(14)

  fetchMock.mockResolvedValueOnce(health()).mockResolvedValueOnce(voice())
  await act(async () => {
    window.dispatchEvent(new Event('online'))
    window.dispatchEvent(new Event('online'))
  })
  expect(paths().slice(14)).toEqual(['/api/health', '/api/voice/status'])
  expect(serviceStatus()).toBeUndefined()
})

it('reports a missing API configuration without opening any requests', async () => {
  await mount('')
  expect(serviceStatus()).toBe('The assistant server is not configured.')
  expect(button('.suggestion').disabled).toBe(true)
  expect(fetchMock).not.toHaveBeenCalled()
})

it('uses the browser origin for Compose and keeps text available when speech is disabled', async () => {
  vi.stubEnv('VITE_API_URL', '/')
  vi.stubGlobal('MediaRecorder', class {})
  const mediaDevices = { getUserMedia: vi.fn() }
  vi.stubGlobal('navigator', Object.assign(Object.create(navigator), { mediaDevices }))
  fetchMock.mockResolvedValueOnce(health()).mockResolvedValueOnce(Response.json({
    transcription_available: false, synthesis_available: false,
  }))
  try {
    await act(async () => root.render(<App />))
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      location.origin + '/api/health', location.origin + '/api/voice/status',
    ])
    expect(host.querySelector('#voice-activity')?.textContent).toBe(
      'Voice recording and spoken replies are unavailable. You can type your question.',
    )
    expect(button('.mic-button').disabled).toBe(true)
    expect(button('.suggestion').disabled).toBe(false)
    expect(mediaDevices.getUserMedia).not.toHaveBeenCalled()
  } finally {
    vi.unstubAllEnvs()
  }
})

it('keeps the welcome view open when a pending answer arrives and resumes the same session', async () => {
  let finishChat!: (response: Response) => void
  const reply = Response.json({
    conversation_id: 'session', language: 'en', display_text: 'Here is the answer.', status: 'ok',
    eligibility: null, scheme_cards: [], benefits: [], application_steps: [], sources: [],
  })
  fetchMock.mockResolvedValueOnce(health()).mockResolvedValueOnce(voice())
    .mockResolvedValueOnce(Response.json({ conversation_id: 'session' }))
    .mockImplementationOnce(() => new Promise((resolve) => { finishChat = resolve }))
  await mount()
  await act(async () => button('.suggestion').click())
  expect(button('.language-trigger').disabled).toBe(true)
  act(() => button('.brand').click())
  expect(host.querySelector('.welcome')).not.toBeNull()
  await act(async () => finishChat(reply))
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(host.querySelector('.turn')).toBeNull()
  act(() => button('.resume-button').click())
  expect(host.querySelector('.turn')?.textContent).toContain('Here is the answer.')
  act(() => button('.open-voice').click())
  expect(host.querySelector('.focused-reply')?.textContent).toContain('Here is the answer.')
  expect(paths()).toEqual(['/api/health', '/api/voice/status', '/api/conversations', '/api/chat'])
})

it('supports language-menu focus, arrow keys, Escape and outside dismissal', async () => {
  fetchMock.mockResolvedValueOnce(health()).mockResolvedValueOnce(voice())
  await mount()
  const menu = button('.language-trigger')
  const key = (value: string) => document.activeElement?.dispatchEvent(new KeyboardEvent('keydown', { key: value, bubbles: true }))
  act(() => { menu.focus(); key('ArrowDown') })
  expect(document.activeElement?.textContent).toBe('English')
  act(() => key('ArrowUp'))
  expect(document.activeElement?.textContent).toBe('हिन्दी')
  act(() => key('Escape'))
  expect(menu.getAttribute('aria-expanded')).toBe('false')
  expect(document.activeElement).toBe(menu)
  act(() => menu.click())
  act(() => button('[role=menuitemradio][lang=mr]').click())
  expect(document.documentElement.lang).toBe('mr')
  act(() => menu.click())
  act(() => document.body.dispatchEvent(new Event('pointerdown', { bubbles: true })))
  expect(menu.getAttribute('aria-expanded')).toBe('false')
})

function setupSession(ttl = 1800) {
  let sessions = 0
  fetchMock.mockImplementation(async (url, init) => {
    const path = new URL(String(url)).pathname
    if (path.endsWith('/health')) return health()
    if (path.endsWith('/voice/status')) return voice()
    if (path.endsWith('/conversations')) return Response.json({
      conversation_id: `session-${++sessions}`, expires_in_seconds: ttl,
    })
    if (path.includes('/conversations/')) return new Response(null, { status: 204 })
    const data = JSON.parse(String(init?.body))
    return Response.json({
      conversation_id: data.conversation_id, language: data.language, display_text: 'Private applicant reply', status: 'ok',
      eligibility: null, scheme_cards: [], benefits: [], application_steps: [], sources: [],
    })
  })
}

const submit = () => act(async () => button('.suggestion').click())
const assertWelcome = () => {
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(host.querySelector('.turn, .resume-button, #transcript')).toBeNull()
  expect(host.textContent).not.toContain('Private applicant reply')
}

it('has a fresh conversation after a remount and preserves only saved preferences', async () => {
  setupSession()
  localStorage.setItem('nagriksaathi.language', 'mr')
  localStorage.setItem('nagriksaathi.largerText', 'true')
  await mount()
  assertWelcome()
  expect(paths()).toEqual(['/api/health', '/api/voice/status'])
  await submit()
  expect(host.querySelector('.turn')).not.toBeNull()
  act(() => root.unmount())
  root = createRoot(host)
  await mount()
  assertWelcome()
  expect(document.documentElement.lang).toBe('mr')
  expect(document.documentElement.dataset.large).toBe('true')
  await submit()
  const sent = fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/chat'))
  expect(sent.map(([, init]) => JSON.parse(String(init?.body)).conversation_id)).toEqual(['session-1', 'session-2'])
  expect(Object.keys(localStorage).sort()).toEqual(['nagriksaathi.language', 'nagriksaathi.largerText'])
})

it('clears a suspended conversation after 24 hours on visibility without running timers', async () => {
  setupSession()
  await mount()
  await submit()
  vi.setSystemTime(Date.now() + 86_400_000)
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible')
  await act(async () => document.dispatchEvent(new Event('visibilitychange')))
  assertWelcome()
  expect(host.textContent).toContain('ended after a period of inactivity')
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(true)
})

it('honors the server TTL and ignores a chat reply that arrives after expiry', async () => {
  setupSession(2)
  await mount()
  await submit()
  let finishChat!: (response: Response) => void
  fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finishChat = resolve }))
  await submit()
  const signal = fetchMock.mock.calls.at(-1)?.[1]?.signal
  await advance(1999)
  expect(signal?.aborted).toBe(false)
  await advance(1)
  expect(signal?.aborted).toBe(true)
  await act(async () => finishChat(Response.json({ display_text: 'Late applicant reply' })))
  assertWelcome()
  expect(host.textContent).not.toContain('Late applicant reply')
})

it('scrubs the page before a BFCache snapshot and starts clean on persisted pageshow', async () => {
  setupSession()
  await mount()
  await submit()
  act(() => window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true })))
  assertWelcome()
  act(() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })))
  assertWelcome()
  await submit()
  expect(paths().filter((path) => path === '/api/conversations')).toHaveLength(2)
})

it.each([404, 410])('clears an invalid server session on focus (%s)', async (status) => {
  setupSession()
  await mount()
  await submit()
  fetchMock.mockResolvedValueOnce(new Response(null, { status }))
  await act(async () => window.dispatchEvent(new Event('focus')))
  assertWelcome()
  expect(host.textContent).toContain(status === 410 ? 'inactivity' : 'no longer available')
})

it('does not automatically resend a question after a backend restart and supports explicit reset', async () => {
  setupSession()
  await mount()
  await submit()
  fetchMock.mockResolvedValueOnce(new Response(null, { status: 404 }))
  await submit()
  assertWelcome()
  expect(paths().filter((path) => path === '/api/conversations')).toHaveLength(1)
  await submit()
  act(() => button('.new-button').click())
  assertWelcome()
  expect(fetchMock.mock.calls.at(-1)?.[1]?.method).toBe('DELETE')
})

it('executes a home action once, resumes the conversation, skips replay turns and requires reset confirmation', async () => {
  const base = {
    conversation_id: 'session', language: 'en', display_text: 'Here is the answer.', status: 'ok',
    eligibility: null, scheme_cards: [], benefits: [], application_steps: [], sources: [],
  }
  const command = (intent: string, type: string) => Response.json({
    ...base, intent, ui_actions: [{ type }],
  })
  fetchMock.mockResolvedValueOnce(health()).mockResolvedValueOnce(voice())
    .mockResolvedValueOnce(Response.json({ conversation_id: 'session' }))
    .mockResolvedValueOnce(Response.json(base))
    .mockResolvedValueOnce(command('follow_up', 'navigate_home'))
    .mockResolvedValueOnce(command('repeat_previous_response', 'replay_response'))
    .mockResolvedValueOnce(command('confirm_reset_conversation', 'request_reset_confirmation'))
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(voice())
  await mount()
  const dialog = host.querySelector<HTMLDialogElement>('#reset-heading')!.closest('dialog')!
  dialog.showModal = () => { dialog.open = true }
  dialog.close = () => { dialog.open = false }
  await act(async () => button('.suggestion').click())
  await act(async () => button('.suggestion').click())
  expect(host.querySelector('.welcome')).not.toBeNull()
  act(() => button('.resume-button').click())
  expect(host.querySelectorAll('.turn')).toHaveLength(1)
  await act(async () => button('.suggestion').click())
  expect(host.querySelectorAll('.turn')).toHaveLength(1)
  await act(async () => button('.suggestion').click())
  expect(dialog.open).toBe(true)
  expect(paths().filter((path) => path.endsWith('/session'))).toHaveLength(0)
  await act(async () => dialog.querySelector<HTMLButtonElement>('.primary-button')!.click())
  expect(paths().filter((path) => path.endsWith('/session'))).toHaveLength(1)
  expect(host.querySelector('.welcome')).not.toBeNull()
  expect(host.querySelector('.resume-button')).toBeNull()
})
