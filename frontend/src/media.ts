import { VoiceActivity } from './voice-activity'

const recordingFormats = [
  'audio/webm;codecs=opus',
  'audio/ogg;codecs=opus',
  'audio/mp4',
  'audio/webm',
  'audio/ogg',
]

export type RecordingIssue = 'unsupportedMic' | 'microphoneError' | 'tooLong' | 'unclear' | 'loopSilence'

export class RecordingError extends Error {
  constructor(readonly issue: RecordingIssue) {
    super(issue)
  }
}

type RecordingOptions = {
  audioTypes: string[]
  maxSeconds: number
  maxBytes: number
  signal: AbortSignal
  onElapsed: (seconds: number) => void
  onLevel?: (level: number) => void
  onSpeechEnd?: (lastSpeechAt: number) => void
  onComplete: (audio: Blob) => void
  onError: (issue: RecordingIssue) => void
}

export function canRecord() {
  return typeof navigator.mediaDevices?.getUserMedia === 'function' && typeof MediaRecorder !== 'undefined'
}

export function canDetectSpeech() {
  return canRecord() && typeof AudioContext !== 'undefined'
}

export async function startRecording(options: RecordingOptions) {
  if (!canRecord()) throw new RecordingError('unsupportedMic')
  const mimeType = recordingFormats.find((format) =>
    options.audioTypes.includes(format.split(';')[0]) && MediaRecorder.isTypeSupported(format),
  )
  if (!mimeType) throw new RecordingError('unsupportedMic')

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  })
  const tracks = stream.getTracks()
  let released = false
  const release = () => {
    if (released) return
    released = true
    for (const track of tracks) {
      track.removeEventListener?.('ended', lostTrack)
      track.stop()
    }
  }
  function lostTrack() {
    if (!finished) fail('microphoneError')
  }
  if (options.signal.aborted) {
    release()
    throw new DOMException('Recording canceled', 'AbortError')
  }

  let recorder: MediaRecorder
  try {
    recorder = new MediaRecorder(stream, { mimeType })
  } catch {
    release()
    throw new RecordingError('microphoneError')
  }
  const chunks: Blob[] = []
  let bytes = 0
  let finished = false
  let timer: ReturnType<typeof setInterval> | undefined
  let limit: ReturnType<typeof setTimeout> | undefined
  let monitor: ReturnType<typeof setInterval> | undefined
  let audioContext: AudioContext | undefined
  const speech = options.onSpeechEnd ? new VoiceActivity(performance.now()) : undefined
  const stop = () => {
    if (recorder.state !== 'inactive') recorder.stop()
    release()
  }
  const cleanup = () => {
    finished = true
    clearInterval(timer)
    clearTimeout(limit)
    clearInterval(monitor)
    if (audioContext) void audioContext.close().catch(() => undefined)
    options.signal.removeEventListener('abort', cancel)
    stop()
  }
  const cancel = () => {
    cleanup()
    chunks.length = 0
  }
  const fail = (issue: RecordingIssue) => {
    cancel()
    options.onError(issue)
  }
  recorder.ondataavailable = ({ data }) => {
    if (finished || !data.size) return
    bytes += data.size
    if (bytes > options.maxBytes) {
      fail('tooLong')
    } else {
      chunks.push(data)
    }
  }
  recorder.onerror = () => {
    if (!finished) fail('microphoneError')
  }
  recorder.onstop = () => {
    if (finished) return
    const audio = new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type || mimeType })
    cancel()
    if (speech && speech.lastSpeechAt === undefined) {
      options.onError('loopSilence')
    } else if (audio.size) {
      if (speech?.lastSpeechAt !== undefined) options.onSpeechEnd?.(speech.lastSpeechAt)
      options.onComplete(audio)
    } else {
      options.onError('unclear')
    }
  }
  options.signal.addEventListener('abort', cancel, { once: true })
  for (const track of tracks) track.addEventListener?.('ended', lostTrack, { once: true })
  if (tracks.some((track) => track.readyState === 'ended')) {
    cancel()
    throw new RecordingError('microphoneError')
  }
  try {
    recorder.start(250)
  } catch {
    cancel()
    throw new RecordingError('microphoneError')
  }
  if (speech && typeof AudioContext === 'undefined') {
    cancel()
    throw new RecordingError('unsupportedMic')
  }
  if ((options.onLevel || speech) && typeof AudioContext !== 'undefined') {
    try {
      audioContext = new AudioContext()
      const analyser = audioContext.createAnalyser()
      audioContext.createMediaStreamSource(stream).connect(analyser)
      const samples = new Float32Array(analyser.fftSize)
      void audioContext.resume().catch(() => { if (speech && !finished) fail('microphoneError') })
      monitor = setInterval(() => {
        analyser.getFloatTimeDomainData(samples)
        const rms = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length)
        options.onLevel?.(Math.min(1, rms * 5))
        const decision = speech?.sample(rms, performance.now())
        if (decision === 'utterance') stop()
        if (decision === 'silence') fail('loopSilence')
      }, speech ? 50 : 100)
    } catch {
      if (speech) {
        cancel()
        throw new RecordingError('microphoneError')
      }
      // Manual recording can still work without an analyser.
    }
  }
  const started = performance.now()
  timer = setInterval(() => options.onElapsed(Math.floor((performance.now() - started) / 1000)), 250)
  // Leave room for browser scheduling and codec padding at the server limit.
  limit = setTimeout(stop, (options.maxSeconds - 0.5) * 1000)
  return { stop }
}

export class ReplyAudio {
  private audio?: HTMLAudioElement
  private url?: string
  private key?: string
  private playCount = 0

  get ready() {
    return Boolean(this.audio)
  }

  matches(key: string | undefined) {
    return !!key && key === this.key && this.ready
  }

  load(blob: Blob, key?: string) {
    this.clear()
    this.key = key
    this.url = URL.createObjectURL(blob)
    this.audio = new Audio(this.url)
  }

  loadSource(url: string) {
    this.clear()
    this.audio = new Audio(url)
  }

  play(onEnd: () => void, onError: () => void, onStart?: () => void) {
    const audio = this.audio
    if (!audio) return
    this.stop()
    const generation = this.playCount
    const finish = (callback: () => void) => {
      if (generation !== this.playCount) return
      this.stop()
      callback()
    }
    audio.onended = () => finish(onEnd)
    audio.onerror = () => finish(onError)
    void audio.play().then(() => {
      if (generation === this.playCount) onStart?.()
    }, () => finish(onError))
  }

  stop() {
    this.playCount += 1
    if (!this.audio) return
    this.audio.onended = null
    this.audio.onerror = null
    this.audio.pause()
    this.audio.currentTime = 0
  }

  clear() {
    this.stop()
    this.audio?.removeAttribute('src')
    this.audio?.load()
    if (this.url) URL.revokeObjectURL(this.url)
    this.url = undefined
    this.key = undefined
    this.audio = undefined
  }
}
