import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ReplyAudio, startRecording } from './media'

class FakeRecorder {
  static current: FakeRecorder
  static isTypeSupported = vi.fn((format: string) => format.includes('webm'))
  state = 'inactive'
  mimeType = 'audio/webm;codecs=opus'
  ondataavailable?: (event: { data: Blob }) => void
  onstop?: () => void
  onerror?: () => void

  constructor() {
    FakeRecorder.current = this
  }

  start() {
    this.state = 'recording'
  }

  stop() {
    this.state = 'inactive'
    setTimeout(() => this.onstop?.(), 0)
  }
}

function recordingFixture() {
  const stopTrack = vi.fn()
  const stream = { getTracks: () => [{ stop: stopTrack }] }
  const getUserMedia = vi.fn(async () => stream)
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia } })
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  const controller = new AbortController()
  const options = { audioTypes: ['audio/webm'], maxSeconds: 3, maxBytes: 12, signal: controller.signal,
    onElapsed: vi.fn(), onComplete: vi.fn(), onError: vi.fn() }
  return { controller, options, stopTrack, getUserMedia, stream }
}

beforeEach(() => vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'performance'] }))
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('recording', () => {
  it('records a supported format, updates the timer, and releases tracks at the limit', async () => {
    const { options, stopTrack } = recordingFixture()
    await startRecording(options)
    FakeRecorder.current.ondataavailable?.({ data: new Blob(['speech']) })
    await vi.advanceTimersByTimeAsync(2600)
    expect(options.onElapsed).toHaveBeenCalledWith(2)
    expect(stopTrack).toHaveBeenCalled()
    expect(options.onComplete).toHaveBeenCalledTimes(1)
    expect(options.onComplete.mock.calls[0][0].type).toBe('audio/webm;codecs=opus')
    expect(options.onError).not.toHaveBeenCalled()
  })

  it('releases a stream granted after canceling its permission request', async () => {
    const { controller, options, stopTrack, getUserMedia, stream } = recordingFixture()
    let grant!: (value: typeof stream) => void
    getUserMedia.mockReturnValueOnce(new Promise((resolve) => { grant = resolve }))
    const pending = startRecording(options)
    controller.abort()
    grant(stream)
    await expect(pending).rejects.toThrow()
    expect(stopTrack).toHaveBeenCalled()
    expect(options.onComplete).not.toHaveBeenCalled()
  })

  it('reports denied microphone permission', async () => {
    const { options, getUserMedia } = recordingFixture()
    getUserMedia.mockRejectedValueOnce(new DOMException('denied', 'NotAllowedError'))
    await expect(startRecording(options)).rejects.toMatchObject({ name: 'NotAllowedError' })
    expect(options.onComplete).not.toHaveBeenCalled()
  })

  it('drops a canceled or oversized clip without completing it', async () => {
    const { controller, options, stopTrack } = recordingFixture()
    await startRecording(options)
    controller.abort()
    await vi.runAllTimersAsync()
    expect(stopTrack).toHaveBeenCalled()
    expect(options.onComplete).not.toHaveBeenCalled()
    expect(options.onError).not.toHaveBeenCalled()

    const next = recordingFixture()
    await startRecording(next.options)
    FakeRecorder.current.ondataavailable?.({ data: new Blob(['x'.repeat(13)]) })
    await vi.runAllTimersAsync()
    expect(next.stopTrack).toHaveBeenCalled()
    expect(next.options.onComplete).not.toHaveBeenCalled()
    expect(next.options.onError).toHaveBeenCalledWith('tooLong')
  })
})

describe('reply playback', () => {
  it('replays the same audio, stops playback, and revokes old URLs', async () => {
    const element = { play: vi.fn().mockResolvedValue(undefined), pause: vi.fn(),
      removeAttribute: vi.fn(), load: vi.fn(), currentTime: 0, onended: null, onerror: null }
    vi.stubGlobal('Audio', class { constructor() { return element } })
    const create = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:reply')
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const player = new ReplyAudio()
    const finished = vi.fn()
    const failed = vi.fn()
    player.load(new Blob(['sample'], { type: 'audio/wav' }))
    player.play(finished, failed)
    const staleEnded = element.onended as unknown as () => void
    player.stop()
    staleEnded()
    expect(finished).not.toHaveBeenCalled()
    player.play(finished, failed)
    element.play.mockRejectedValueOnce(new DOMException('blocked', 'NotAllowedError'))
    player.play(finished, failed)
    await Promise.resolve()
    expect(failed).toHaveBeenCalledTimes(1)
    expect(player.ready).toBe(true)
    expect(create).toHaveBeenCalledTimes(1)
    player.clear()
    expect(revoke).toHaveBeenCalledWith('blob:reply')
    expect(player.ready).toBe(false)
  })
})
