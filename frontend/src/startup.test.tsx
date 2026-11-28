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
