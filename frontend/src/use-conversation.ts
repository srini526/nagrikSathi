import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import type { ChatReply, CitizenReport, Language, SubmittedReply, Turn } from './contracts'
import { initialLanguage, readPreference, savePreference, type CopyKey } from './language'
import { dispatchUiAction, validatedUiAction } from './ui-actions'
import { canDetectSpeech, canRecord, RecordingError, ReplyAudio, startRecording } from './media'
import { clearVoiceTiming, measureVoice, readServerTiming, recordPlayback, type VoiceTurnTiming } from './voice-timing'
import { continuousVoiceDefaults } from './voice-activity'

type VoiceStatus = {
  transcription_available: boolean
  synthesis_available: boolean
  voice_configuration?: string
  max_audio_seconds: number
  max_audio_bytes: number
  audio_types: string[]
}

type Transcript = {
  transcript: string
  language?: Language
  language_code?: string
  language_probability?: number
  auto_submit_safe?: true
}
type Phase = 'idle' | 'permission' | 'recording' | 'transcribing' | 'confirming' | 'thinking' | 'synthesizing' | 'speaking'
type Issue = Extract<CopyKey, 'network' | 'speechError' | 'chatError' | 'privateAudio' |
  'loopLimit' | 'loopSilence' | 'tooLong' | 'unsupportedMic' | 'unclear' | 'audioExpired' | 'denied' | 'microphoneError' | 'playbackError'>
const DEFAULT_TTL_SECONDS = 1800

type LoopStatus = 'idle' | 'active' | 'paused' | 'error' | 'stopped'
type VoiceLoop = {
  expiresAt: number
  timer: number
  permission: AbortController
  lastSpeechAt?: number
}

function audioKey(reply: SubmittedReply, configuration?: string) {
  return reply.voiceId ? JSON.stringify([reply.message.conversation_id, reply.voiceId, reply.message.language, configuration]) : undefined
}

function releaseLoop(loop: VoiceLoop | null) {
  if (!loop) return
  window.clearTimeout(loop.timer)
  loop.permission.abort()
}

class ApiError extends Error {
  constructor(readonly status: number, readonly detail: string) {
    super('Request failed')
  }
}

function issueFor(cause: unknown, action: 'chat' | 'transcribe' | 'synthesize'): Issue {
  if (cause instanceof TypeError || (cause instanceof DOMException && cause.name === 'TimeoutError')) return 'network'
  if (action === 'chat') return 'chatError'
  if (cause instanceof ApiError) {
    if (action === 'synthesize' && [404, 410].includes(cause.status)) return 'audioExpired'
    if (cause.status === 415) return 'unsupportedMic'
    if (cause.status === 413) return 'tooLong'
    if (cause.status === 408) return 'network'
    if (action === 'transcribe' && [400, 422].includes(cause.status)) {
      return cause.detail.includes('private information') ? 'privateAudio' : 'unclear'
    }
  }
  return 'speechError'
}

export function useConversation(apiUrl: string | undefined, backendReady: boolean, onHomeAction?: () => void) {
  const [phase, setPhase] = useState<Phase>('idle')
  const loopEnabled = import.meta.env.VITE_FINALE_VOICE_LOOP === 'true'
  const [loopStatus, setLoopStatus] = useState<LoopStatus>('idle')
  const loopRef = useRef<VoiceLoop>(null)
  const loopPlayback = useRef<AbortController>(null)
  const [voice, setVoice] = useState<VoiceStatus | null | undefined>(apiUrl ? undefined : null)
  const [voiceCheck, setVoiceCheck] = useState(0)
  const [transcriptionFailures, setTranscriptionFailures] = useState(0)
  const [consent, setConsent] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const audioBar = useRef<HTMLSpanElement>(null)
  const audioOrb = useRef<HTMLDivElement>(null)
  const [autoReview, setAutoReview] = useState(false)
  const autoReviewEnabled = useRef(false)
  const [countdown, setCountdown] = useState<number>()
  const [resetPrompt, setResetPrompt] = useState(false)
  const [draft, setDraft] = useState('')
  const [transcript, setTranscript] = useState<Transcript>()
  const [turns, setTurns] = useState<Turn[]>([])
  const [audioReady, setAudioReady] = useState(false)
  const [guidePlaying, setGuidePlaying] = useState(false)
  const [language, setLanguage] = useState(() => {
    const saved = readPreference('language')
    return saved === 'mr' || saved === 'hi' || saved === 'en' ? saved : initialLanguage(navigator.language)
  })
  const [error, setError] = useState<Issue>()
  const [expired, setExpired] = useState<'expired' | 'sessionLost'>()
  const [reportRequest, setReportRequest] = useState<{ count: number; language: Language }>()
  const [sessionVersion, setSessionVersion] = useState(0)
  const [clearVersion, setClearVersion] = useState(0)
  const operation = useRef<AbortController>(null)
  const synthesisOperation = useRef<AbortController>(null)
  const conversationId = useRef<string>(null)
  const ttl = useRef(DEFAULT_TTL_SECONDS)
  const deadline = useRef<number>(0)
  const idleTimer = useRef<number | undefined>(undefined)
  const statusCheck = useRef<AbortController>(null)
  const recording = useRef<Awaited<ReturnType<typeof startRecording>>>(null)
  const reviewTiming = useRef<{ started: number; ready: number }>(null)
  const turnId = useRef(0)
  const navigation = useRef(0)
  const autoSend = useRef<ReturnType<typeof setInterval> | undefined>(undefined)
  const [player] = useState(() => new ReplyAudio())
  const [guidePlayer] = useState(() => new ReplyAudio())
  const reply = turns.at(-1)?.reply

  async function request<T>(path: string, signal: AbortSignal, read: (res: Response) => Promise<T>, init?: RequestInit) {
    const controller = new AbortController()
    const cancel = () => controller.abort()
    if (signal.aborted) cancel()
    signal.addEventListener('abort', cancel, { once: true })
    let timedOut = false
    const timeout = window.setTimeout(() => {
      timedOut = true
      cancel()
    }, 65000)
    try {
      const response = await fetch(apiUrl + '/api/' + path, {
        ...init, cache: 'no-store', signal: controller.signal,
      })
      if (!response.ok) {
        const detail = (await response.json().catch(() => null))?.detail
        throw new ApiError(response.status, typeof detail === 'string' ? detail : '')
      }
      return await read(response)
    } catch (cause) {
      if (timedOut) throw new DOMException('Request timed out', 'TimeoutError')
      throw cause
    } finally {
      window.clearTimeout(timeout)
      signal.removeEventListener('abort', cancel)
    }
  }

  useEffect(() => {
    if (!apiUrl || !backendReady) return
    const controller = new AbortController()
    const timeout = window.setTimeout(() => {
      controller.abort()
      setVoice(null)
    }, 5000)
    fetch(apiUrl + '/api/voice/status', { cache: 'no-store', signal: controller.signal })
      .then((res) => res.ok ? res.json() : null)
      .then((status: VoiceStatus | null) => {
        if (!controller.signal.aborted) setVoice(status)
      })
      .catch(() => { if (!controller.signal.aborted) setVoice(null) })
      .finally(() => window.clearTimeout(timeout))
    return () => {
      window.clearTimeout(timeout)
      controller.abort()
    }
  }, [apiUrl, backendReady, voiceCheck])

  useEffect(() => () => {
    releaseLoop(loopRef.current)
    loopRef.current = null
    loopPlayback.current = null
    operation.current?.abort()
    operation.current = null
    synthesisOperation.current = null
    window.clearInterval(autoSend.current)
    window.clearTimeout(idleTimer.current)
    statusCheck.current?.abort()
    player.clear()
    guidePlayer.clear()
  }, [apiUrl, player, guidePlayer])

  function retryVoiceStatus() {
    if (!apiUrl || !backendReady || voice !== null) return
    setVoice(undefined)
    setVoiceCheck((check) => check + 1)
  }

  function begin(next: Phase) {
    if (operation.current) return
    const controller = new AbortController()
    operation.current = controller
    setError(undefined)
    setPhase(next)
    return controller
  }

  function finish(controller: AbortController, next: Phase = 'idle') {
    if (operation.current !== controller) return
    operation.current = null
    setPhase(next)
  }

  function endLoop(status: Exclude<LoopStatus, 'active'> = 'stopped', keepTranscript = false) {
    if (!loopRef.current) return
    const loop = loopRef.current
    loopRef.current = null
    releaseLoop(loop)
    operation.current?.abort()
    operation.current = null
    synthesisOperation.current = null
    loopPlayback.current = null
    recording.current = null
    stopAutoSend()
    player.stop()
    setElapsed(0)
    if (!keepTranscript) setTranscript(undefined)
    setLoopStatus(status)
    setPhase(keepTranscript ? 'confirming' : 'idle')
  }

  function failLoop(loop: VoiceLoop, issue: Issue, keepTranscript = false) {
    if (loopRef.current !== loop) return
    endLoop('error', keepTranscript)
    setError(issue)
  }

  function canContinue(loop: VoiceLoop) {
    if (loopRef.current !== loop) return false
    if (document.visibilityState === 'hidden') {
      endLoop('paused')
      return false
    }
    if (Date.now() >= loop.expiresAt) {
      failLoop(loop, 'loopLimit')
      return false
    }
    return !checkExpiry()
  }

  function startLoop() {
    if (!loopEnabled || phase !== 'idle' || loopRef.current || operation.current || !backendReady ||
        !consent || !voice?.transcription_available || !voice.synthesis_available ||
        !canDetectSpeech() || document.visibilityState === 'hidden' || checkExpiry()) return
    const loop: VoiceLoop = {
      expiresAt: Date.now() + continuousVoiceDefaults.sessionMs,
      timer: window.setTimeout(() => failLoop(loop, 'loopLimit'), continuousVoiceDefaults.sessionMs),
      permission: new AbortController(),
    }
    loopRef.current = loop
    setLoopStatus('active')
    void capture(loop)
    const permissionQuery = navigator.permissions?.query?.({ name: 'microphone' as PermissionName })
    void permissionQuery?.then((permission) => {
      if (loopRef.current !== loop) return
      const changed = () => { if (permission.state === 'denied') failLoop(loop, 'denied') }
      permission.addEventListener('change', changed, { signal: loop.permission.signal })
      changed()
    }).catch(() => undefined)
  }

  function stopGuide() {
    guidePlayer.clear()
    setGuidePlaying(false)
  }

  function changeLanguage(next: Language) {
    stopGuide()
    stopAutoSend()
    setLanguage(next)
    savePreference('language', next)
  }

  function toggleGuide() {
    if (guidePlaying) {
      stopGuide()
    } else if (phase === 'idle') {
      setError(undefined)
      guidePlayer.loadSource(import.meta.env.BASE_URL + 'guide/' + language + '.mp3')
      setGuidePlaying(true)
      guidePlayer.play(stopGuide, () => {
        stopGuide()
        setError('playbackError')
      })
    }
  }

  async function transcribe(audio: Blob, controller: AbortController, loop?: VoiceLoop) {
    if (operation.current !== controller || checkExpiry() || (loop && !canContinue(loop))) return
    recording.current = null
    setPhase('transcribing')
    const started = performance.now()
    reviewTiming.current = null
    clearVoiceTiming('end-of-speech', 'stt', 'confirmation', 'chat', 'llm', 'retrieval', 'tts', 'tts-generation',
      'audio-transfer', 'cache-server', 'cache-browser', 'cache-miss', 'playback-start', 'turn', 'system')
    if (loop?.lastSpeechAt !== undefined) measureVoice('end-of-speech', loop.lastSpeechAt, started - loop.lastSpeechAt)
    try {
      const path = loop ? 'voice/transcribe?continuous=true' : 'voice/transcribe'
      const result = await request<Transcript>(path, controller.signal, (res) => res.json(), {
        method: 'POST', headers: { 'Content-Type': audio.type }, body: audio,
      })
      if (operation.current !== controller || checkExpiry() || (loop && !canContinue(loop))) return
      const ready = performance.now()
      measureVoice('stt', started, ready - started)
      if (!result.transcript?.trim()) throw new ApiError(422, '')
      reviewTiming.current = { started: loop?.lastSpeechAt ?? started, ready }
      setTranscript(result)
      setTranscriptionFailures(0)
      finish(controller, 'confirming')
      if (autoReviewEnabled.current && result.auto_submit_safe && reply?.message.active_scheme_id) {
        let remaining = 5
        setCountdown(remaining)
        autoSend.current = window.setInterval(() => {
          if (--remaining === 0) {
            stopAutoSend()
            // This callback has the recording render's closure. Submit through the current review state.
            void submitCurrent.current(undefined, true)
          } else {
            setCountdown(remaining)
          }
        }, 1000)
      }
    } catch (cause) {
      if (operation.current !== controller) return
      setTranscriptionFailures((count) => Math.min(count + 1, 2))
      if (loop) {
        measureVoice('stt', started)
        failLoop(loop, issueFor(cause, 'transcribe'))
      } else {
        setError(issueFor(cause, 'transcribe'))
        finish(controller)
      }
    }
  }

  function discardTranscript() {
    stopAutoSend()
    if (operation.current) return
    if (loopRef.current) endLoop('paused')
    setTranscript(undefined)
    setError(undefined)
    setPhase('idle')
  }

  function stop() {
    const active = operation.current
    if (active && active !== synthesisOperation.current) return
    if (active) {
      active.abort()
      operation.current = null
      synthesisOperation.current = null
    }
    player.stop()
    setPhase('idle')
  }

  async function record() {
    if (checkExpiry()) return
    if (phase === 'recording') {
      recording.current?.stop()
      return
    }
    const loop = loopRef.current
    if (loop) {
      if (phase === 'confirming' && !operation.current) {
        stopAutoSend()
        setTranscript(undefined)
        await capture(loop)
      }
      return
    }
    if ((operation.current && operation.current !== synthesisOperation.current) ||
        !['idle', 'speaking', 'synthesizing', 'confirming'].includes(phase) ||
        !backendReady || !consent || !voice?.transcription_available) return
    if (phase === 'speaking' || phase === 'synthesizing') stop()
    if (phase === 'confirming') discardTranscript()
    await capture()
  }

  async function capture(loop?: VoiceLoop) {
    if (loop && !canContinue(loop)) return
    if (!backendReady || !consent || !voice?.transcription_available) {
      if (loop) failLoop(loop, 'speechError')
      return
    }
    stopGuide()
    const controller = begin('permission')
    if (!controller) return
    if (loop) loop.lastSpeechAt = undefined
    else if (!deadline.current) renewDeadline()
    setElapsed(0)
    audioOrb.current?.style.setProperty('--voice-level', '0')
    try {
      const active = await startRecording({
        audioTypes: voice.audio_types,
        maxSeconds: voice.max_audio_seconds,
        maxBytes: voice.max_audio_bytes,
        signal: controller.signal,
        onElapsed: setElapsed,
        onLevel: (level) => {
          audioOrb.current?.style.setProperty('--voice-level', String(level))
          audioBar.current?.style.setProperty('transform', `scaleX(${level})`)
        },
        onSpeechEnd: loop ? (lastSpeechAt) => {
          if (operation.current !== controller || !canContinue(loop)) return
          loop.lastSpeechAt = lastSpeechAt
        } : undefined,
        onComplete: (audio) => void transcribe(audio, controller, loop),
        onError: (issue) => {
          if (operation.current !== controller) return
          recording.current = null
          if (issue === 'unclear') setTranscriptionFailures((count) => Math.min(count + 1, 2))
          if (loop) failLoop(loop, issue)
          else {
            setError(issue)
            finish(controller)
          }
        },
      })
      if (operation.current === controller && !checkExpiry() && (!loop || canContinue(loop))) {
        recording.current = active
        setPhase('recording')
      }
    } catch (cause) {
      if (controller.signal.aborted) return
      const denied = cause instanceof DOMException && ['NotAllowedError', 'SecurityError'].includes(cause.name)
      const issue = denied ? 'denied' : cause instanceof RecordingError ? cause.issue : 'microphoneError'
      if (loop) failLoop(loop, issue)
      else {
        setError(issue)
        finish(controller)
      }
    }
  }

  function resumeAfterPlayback(loop: VoiceLoop, controller: AbortController) {
    if (loopPlayback.current !== controller || operation.current !== controller || !canContinue(loop)) return
    loopPlayback.current = null
    player.stop()
    finish(controller)
    void captureCurrent.current(loop)
  }

  function interruptLoop() {
    const loop = loopRef.current
    const controller = loopPlayback.current
    if (loop && controller) resumeAfterPlayback(loop, controller)
  }

  function playAudio(loop?: VoiceLoop, controller?: AbortController, timing?: VoiceTurnTiming, cached = false) {
    const started = performance.now()
    if (cached) {
      clearVoiceTiming('tts', 'tts-generation', 'audio-transfer', 'cache-server', 'cache-miss')
      measureVoice('cache-browser', started, 0)
    }
    if (loop && controller) {
      if (!canContinue(loop) || operation.current !== controller) return
      loopPlayback.current = controller
      setPhase('speaking')
      player.play(() => resumeAfterPlayback(loop, controller), () => failLoop(loop, 'playbackError'), () => {
        if (loopPlayback.current !== controller || !canContinue(loop)) return
        recordPlayback(started, timing)
      })
      return
    }
    stopGuide()
    setError(undefined)
    setPhase('speaking')
    player.play(() => setPhase('idle'), () => {
      setPhase('idle')
      setError('playbackError')
    }, () => recordPlayback(started, timing))
  }

  async function synthesize(result: SubmittedReply, controller: AbortController, loop?: VoiceLoop, timing?: VoiceTurnTiming) {
    synthesisOperation.current = controller
    setPhase('synthesizing')
    const started = performance.now()
    try {
      const path = loop ? 'voice/synthesize?continuous=true' : 'voice/synthesize'
      clearVoiceTiming('tts', 'tts-generation', 'audio-transfer', 'cache-server', 'cache-browser', 'cache-miss')
      const { audio, headersAt, server } = await request(path, controller.signal, async (res) => {
        const headersAt = performance.now()
        const server = res.headers.get('Server-Timing')
        return { audio: await res.blob(), headersAt, server }
      }, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversation_id: result.message.conversation_id, response_id: result.voiceId }),
      })
      if (operation.current !== controller || checkExpiry() || (loop && !canContinue(loop))) return
      if (audio.type !== 'audio/wav' || !audio.size) throw new Error('Invalid spoken audio')
      const received = performance.now()
      measureVoice('tts', started, received - started)
      measureVoice('audio-transfer', headersAt, received - headersAt)
      const generation = readServerTiming(server, 'tts-generation')
      if (generation !== undefined) {
        measureVoice('tts-generation', started, generation)
        measureVoice('cache-miss', started, 0)
      }
      if (readServerTiming(server, 'cache-hit') !== undefined) measureVoice('cache-server', started, 0)
      player.load(audio, audioKey(result, voice?.voice_configuration))
      setAudioReady(true)
      if (!loop) finish(controller)
      playAudio(loop, controller, timing)
    } catch (cause) {
      if (operation.current !== controller) return
      if (cause instanceof ApiError && (cause.status === 410 ||
          (cause.status === 404 && cause.detail.startsWith('Conversation not found')))) {
        clearSession(cause.status === 410 ? 'expired' : 'sessionLost')
        return
      }
      if (loop) {
        measureVoice('tts', started)
        failLoop(loop, issueFor(cause, 'synthesize'))
      } else {
        setError(issueFor(cause, 'synthesize'))
        finish(controller)
      }
    } finally {
      if (synthesisOperation.current === controller) synthesisOperation.current = null
    }
  }

  function deleteSession(id: string) {
    if (!apiUrl) return
    void fetch(apiUrl + '/api/conversations/' + encodeURIComponent(id), {
      method: 'DELETE', cache: 'no-store', keepalive: true,
    }).catch(() => undefined)
  }

  async function submit(suggestion?: string, autoConfirmed = false) {
    if (checkExpiry()) return
    if (operation.current && operation.current !== synthesisOperation.current) return
    const fromVoice = phase === 'confirming'
    const loop = loopRef.current ?? undefined
    if (loop && (!fromVoice || suggestion !== undefined || !canContinue(loop))) return
    const message = (suggestion ?? (fromVoice ? transcript?.transcript : draft))?.trim()
    if ((!fromVoice && !['idle', 'speaking', 'synthesizing'].includes(phase)) || !message || message.length > 1200) return
    if (!backendReady) return
    const review = fromVoice ? reviewTiming.current : null
    const confirmed = performance.now()
    const confirmation = review ? confirmed - review.ready : 0
    const timing = review ? { started: review.started, confirmation: autoConfirmed ? 0 : confirmation } : undefined
    if (review) measureVoice('confirmation', review.ready, confirmation)
    stopAutoSend()
    if (phase === 'speaking' || phase === 'synthesizing') stop()
    stopGuide()
    const controller = begin('thinking')
    if (!controller) return
    if (!loop && !deadline.current) renewDeadline()
    setExpired(undefined)
    let chatStarted: number | undefined
    const signal = controller.signal
    const startedIn = navigation.current
    player.stop()

    async function send() {
      if (!conversationId.current) {
        const { conversation_id: id, expires_in_seconds: seconds } = await request<{
          conversation_id: string; expires_in_seconds: number
        }>(
          'conversations', signal, (res) => res.json(), { method: 'POST' },
        )
        if (operation.current !== controller || checkExpiry()) {
          deleteSession(id)
          throw new Error('Conversation changed')
        }
        conversationId.current = id
        ttl.current = Number.isFinite(seconds) && seconds > 0 ? seconds : DEFAULT_TTL_SECONDS
        renewDeadline()
      }
      chatStarted = performance.now()
      const query = new URLSearchParams()
      if (loop) query.set('continuous', 'true')
      if (fromVoice && transcript?.language_code) {
        query.set('speech_language_code', transcript.language_code)
        if (transcript.language_probability !== undefined) {
          query.set('speech_language_probability', String(transcript.language_probability))
        }
      }
      return request(query.size ? 'chat?' + query.toString() : 'chat', signal, async (res) => ({
        result: { message: await res.json() as ChatReply, voiceId: res.headers.get('X-Voice-Response-Id') },
        server: res.headers.get('Server-Timing'),
      }), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversation_id: conversationId.current, message, language, confirm_reset: false }),
      })
    }

    try {
      const { result, server } = await send()
      if (operation.current !== controller || checkExpiry() || (loop && !canContinue(loop))) return
      if (result.message.conversation_id !== conversationId.current) {
        if (loop) failLoop(loop, 'chatError', true)
        else finish(controller)
        return
      }
      if (fromVoice && chatStarted !== undefined) {
        measureVoice('chat', chatStarted)
        for (const stage of ['retrieval', 'llm']) {
          const duration = readServerTiming(server, stage)
          if (duration !== undefined) measureVoice(stage, chatStarted, duration)
        }
      }
      let replayRequested = false
      let homeRequested = false
      const current = navigation.current === startedIn
      const action = dispatchUiAction(result, current, {
        replay: () => { replayRequested = true },
        home: () => { homeRequested = true },
        changeLanguage: (next) => { setLanguage(next); savePreference('language', next) },
        confirmReset: () => setResetPrompt(true),
      })
      if (!current && validatedUiAction(result.message)?.type === 'replay_response') {
        finish(controller)
        return
      }
      if (replayRequested) {
        setTranscript(undefined)
        if (!suggestion && !fromVoice) setDraft('')
        if (player.matches(audioKey(result, voice?.voice_configuration))) {
          if (!loop) finish(controller)
          playAudio(loop, controller, timing, true)
        } else if (result.voiceId && voice?.synthesis_available) {
          await synthesize(result, controller, loop, timing)
        } else if (loop) {
          failLoop(loop, 'speechError')
        } else {
          finish(controller)
        }
        return
      }
      if (homeRequested) {
        if (!suggestion && !fromVoice) setDraft('')
        if (loop) endLoop()
        else finish(controller)
        onHomeAction?.()
        return
      }
      if (result.message.intent === 'prepare_report' && import.meta.env.VITE_FINALE_REPORT === 'true') {
        setTranscript(undefined)
        if (!suggestion && !fromVoice) setDraft('')
        if (loop) endLoop('paused')
        else finish(controller)
        if (action?.type === 'open_report') {
          setReportRequest((previous) => ({ count: (previous?.count ?? 0) + 1, language: result.message.language }))
        }
        return
      }
      // A reply arriving after navigation may be kept for resume, but its actions are single-use.
      if (result.message.intent !== 'prepare_report') renewDeadline()
      const detected = result.message.input_language
      const turn = {
        id: ++turnId.current, action, input: result.message.status === 'rejected' ? null : message,
        inputLanguage: detected === 'unsupported' ? undefined : detected, reply: result,
      }
      const resetRequested = result.message.intent === 'reset_conversation'
      const confirmReset = result.message.intent === 'confirm_reset_conversation'
      const reusable = !resetRequested && !result.message.applicant_changed && player.matches(audioKey(result, voice?.voice_configuration))
      if (!reusable) player.clear()
      setAudioReady(reusable)
      setTurns((previous) => {
        if (resetRequested || result.message.applicant_changed) return [turn]
        const recent = previous.slice(-23)
        // Old screening results and tailored checklists must not be actionable after corrections.
        if (!result.message.screening_changed) return [...recent, turn]
        return [...recent.map((item) => ({ ...item, superseded: true })), turn]
      })
      setTranscript(undefined)
      if (confirmReset && current && !result.message.ui_actions?.length) setResetPrompt(true)
      if (resetRequested || result.message.applicant_changed || result.message.screening_changed) {
        setSessionVersion((version) => version + 1)
      }
      if (resetRequested) {
        setExpired(undefined)
        setDraft('')
      } else if (!suggestion && !fromVoice) {
        setDraft((current) => current.trim() === message ? '' : current)
      }
      if (result.message.intent === 'prepare_report') {
        if (loop) endLoop('paused')
        else finish(controller)
      } else if (loop && (confirmReset || resetRequested)) {
        endLoop('paused')
      } else if (loop && result.message.status === 'rejected') {
        failLoop(loop, 'privateAudio')
      } else if (loop && result.message.provider_failed) {
        failLoop(loop, 'chatError')
      } else if (fromVoice && voice?.synthesis_available && result.voiceId && current) {
        if (reusable) {
          if (!loop) finish(controller)
          playAudio(loop, controller, timing, true)
        } else {
          await synthesize(result, controller, loop, timing)
        }
      } else if (loop) {
        failLoop(loop, 'speechError')
      } else {
        finish(controller)
      }
    } catch (cause) {
      if (signal.aborted) return
      if (cause instanceof ApiError && [404, 410].includes(cause.status)) {
        clearSession(cause.status === 410 ? 'expired' : 'sessionLost')
        return
      }
      if (loop) {
        if (chatStarted !== undefined) measureVoice('chat', chatStarted)
        failLoop(loop, issueFor(cause, 'chat'), true)
      } else {
        setError(issueFor(cause, 'chat'))
        finish(controller, fromVoice && navigation.current === startedIn ? 'confirming' : 'idle')
      }
    }
  }

  function play() {
    if (checkExpiry()) return
    if (phase !== 'idle' || operation.current || !reply?.voiceId) return
    stopGuide()
    if (player.matches(audioKey(reply, voice?.voice_configuration))) {
      playAudio(undefined, undefined, undefined, true)
    } else if (backendReady) {
      const controller = begin('synthesizing')
      if (controller) void synthesize(reply, controller)
    }
  }

  function cancelRecording() {
    if (!['permission', 'recording', 'transcribing'].includes(phase)) return
    if (loopRef.current) {
      endLoop('paused')
      return
    }
    const controller = operation.current
    if (!controller) return
    controller.abort()
    recording.current = null
    finish(controller)
  }

  function stopAutoSend() {
    window.clearInterval(autoSend.current)
    autoSend.current = undefined
    setCountdown(undefined)
  }

  function pauseForNavigation() {
    navigation.current += 1
    const wasContinuous = Boolean(loopRef.current)
    endLoop()
    stopAutoSend()
    stopGuide()
    player.stop()
    setTranscript(undefined)
    setResetPrompt(false)
    setError(undefined)
    // A submitted chat turn can finish in the background and is available when the citizen resumes.
    if (phase === 'thinking' && !wasContinuous) return
    operation.current?.abort()
    operation.current = null
    synthesisOperation.current = null
    recording.current = null
    setPhase('idle')
  }

  function clearSession(reason?: 'expired' | 'sessionLost', remove = true) {
    endLoop('idle')
    setLoopStatus('idle')
    const id = conversationId.current
    conversationId.current = null
    deadline.current = 0
    ttl.current = DEFAULT_TTL_SECONDS
    window.clearTimeout(idleTimer.current)
    statusCheck.current?.abort()
    statusCheck.current = null
    operation.current?.abort()
    operation.current = null
    synthesisOperation.current = null
    recording.current = null
    stopAutoSend()
    setResetPrompt(false)
    player.clear()
    stopGuide()
    setPhase('idle')
    setElapsed(0)
    setDraft('')
    setTranscript(undefined)
    setTurns([])
    setAudioReady(false)
    setError(undefined)
    setTranscriptionFailures(0)
    setExpired(reason)
    setSessionVersion((version) => version + 1)
    setClearVersion((version) => version + 1)
    if (id && remove) deleteSession(id)
  }

  function reset() {
    clearSession()
    retryVoiceStatus()
  }

  function checkExpiry(): boolean {
    if (!deadline.current || Date.now() < deadline.current) return false
    clearSession('expired')
    return true
  }

  function renewDeadline() {
    window.clearTimeout(idleTimer.current)
    deadline.current = Date.now() + ttl.current * 1000
    function wait() {
      if (!checkExpiry() && deadline.current) {
        idleTimer.current = window.setTimeout(wait, Math.max(0, deadline.current - Date.now()))
      }
    }
    idleTimer.current = window.setTimeout(wait, ttl.current * 1000)
  }

  async function fetchReport(signal: AbortSignal, reportLanguage = reply?.message.language ?? language): Promise<CitizenReport | 'select' | 'unavailable' | undefined> {
    const id = conversationId.current
    if (checkExpiry() || signal.aborted) return
    if (!id) return 'select'
    try {
      const report = await request<CitizenReport>(
        'conversations/' + encodeURIComponent(id) + '/report?language=' + reportLanguage,
        signal, (res) => res.json(),
      )
      if (!signal.aborted && conversationId.current === id && !checkExpiry()) return report
    } catch (cause) {
      if (signal.aborted || conversationId.current !== id) return
      if (cause instanceof ApiError) {
        if (cause.status === 409) return 'select'
        if (cause.status === 404 || cause.status === 410) {
          clearSession(cause.status === 410 ? 'expired' : 'sessionLost')
          return
        }
      }
      return 'unavailable'
    }
  }

  async function checkSession() {
    const id = conversationId.current
    if (checkExpiry() || !id || !apiUrl || statusCheck.current) return
    const controller = new AbortController()
    statusCheck.current = controller
    try {
      await request('conversations/' + encodeURIComponent(id), controller.signal, async () => undefined)
    } catch (cause) {
      if (!controller.signal.aborted && conversationId.current === id &&
          cause instanceof ApiError && [404, 410].includes(cause.status)) {
        clearSession(cause.status === 410 ? 'expired' : 'sessionLost')
      }
    } finally {
      if (statusCheck.current === controller) statusCheck.current = null
    }
  }

  function editTranscript(value: string) {
    stopAutoSend()
    setTranscript((previous) => previous && (value.trim() === previous.transcript.trim()
      ? { ...previous, transcript: value }
      : { transcript: value }))
  }

  const submitCurrent = useRef(submit)
  const captureCurrent = useRef(capture)
  const lifecycle = useRef({ checkSession, clearSession, checkExpiry, endLoop })
  useEffect(() => {
    submitCurrent.current = submit
    captureCurrent.current = capture
    lifecycle.current = { checkSession, clearSession, checkExpiry, endLoop }
  })
  useEffect(() => {
    const focus = () => { void lifecycle.current.checkSession() }
    const visibility = () => {
      if (document.visibilityState === 'visible') focus()
      else lifecycle.current.endLoop('paused')
    }
    const hide = () => {
      if (deadline.current || operation.current || loopRef.current) {
        flushSync(() => {
          if (!lifecycle.current.checkExpiry()) lifecycle.current.clearSession(undefined, false)
        })
      }
    }
    const show = (event: PageTransitionEvent) => {
      if (event.persisted && (deadline.current || operation.current || loopRef.current)) {
        flushSync(() => {
          if (!lifecycle.current.checkExpiry()) lifecycle.current.clearSession(undefined, false)
        })
      }
      focus()
    }
    window.addEventListener('focus', focus)
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('pagehide', hide)
    window.addEventListener('pageshow', show)
    return () => {
      window.removeEventListener('focus', focus)
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('pagehide', hide)
      window.removeEventListener('pageshow', show)
    }
  }, [])

  return {
    phase, backendReady, voice, consent, elapsed, audioBar, audioOrb, draft,
    setConsent: (enabled: boolean) => {
      if (!enabled) endLoop('paused')
      setConsent(enabled)
    },
    loopEnabled, loopStatus, loopSupported: loopEnabled && canDetectSpeech(),
    startLoop, interruptLoop, endLoop: () => endLoop(),
    manualVoice: () => { endLoop(); setLoopStatus('idle'); setError(undefined) },
    setDraft: (value: string) => { if (!deadline.current && value) renewDeadline(); setDraft(value) },
    transcript, editTranscript, turns, audioReady,
    language, changeLanguage, error, expired, sessionVersion, clearVersion, record, submit, play, stop, reset,
    autoReview, setAutoReview: (enabled: boolean) => {
      autoReviewEnabled.current = enabled
      setAutoReview(enabled)
      if (!enabled) stopAutoSend()
    },
    countdown, stopAutoSend, pauseForNavigation, fetchReport, checkExpiry, reportRequest, resetPrompt, dismissReset: () => setResetPrompt(false),
    guidePlaying, toggleGuide, discardTranscript, cancelRecording, recordingSupported: canRecord(),
    transcriptionFailures, retryVoiceStatus, canRetryVoice: Boolean(backendReady && voice === null && canRecord()),
  }
}
