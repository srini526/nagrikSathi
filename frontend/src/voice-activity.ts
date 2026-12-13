export const continuousVoiceDefaults = {
  calibrationMs: 500,
  minSpeechMs: 300,
  endSilenceMs: 1200,
  noSpeechMs: 15_000,
  sessionMs: 5 * 60_000,
}

type ActivitySettings = Pick<typeof continuousVoiceDefaults, 'calibrationMs' | 'minSpeechMs' | 'endSilenceMs' | 'noSpeechMs'>
type Sample = { rms: number; time: number }

// Use the quieter part of the calibration interval so a quick first word is still usable.
export class VoiceActivity {
  private calibration: Sample[] = []
  private threshold?: number
  private voicedMs = 0
  private strongMs = 0
  private lastVoiced?: number
  private lastSample: number
  private speaking = false

  constructor(private readonly started: number, private readonly settings: ActivitySettings = continuousVoiceDefaults) {
    this.lastSample = started
  }

  get hasSpeech() { return this.speaking }

  get lastSpeechAt() { return this.speaking ? this.lastVoiced : undefined }

  sample(rms: number, time: number): 'utterance' | 'silence' | undefined {
    if (this.threshold === undefined) {
      this.calibration.push({ rms, time })
      if (time - this.started < this.settings.calibrationMs) return
      const levels = this.calibration.map((sample) => sample.rms).sort((left, right) => left - right)
      const floor = levels[Math.floor(levels.length / 5)] ?? 0
      this.threshold = Math.max(0.012, floor * 2.3 + 0.006)
      for (const sample of this.calibration) this.observe(sample.rms, sample.time)
      this.calibration.length = 0
    } else {
      this.observe(rms, time)
    }
    if (this.speaking && this.lastVoiced !== undefined && time - this.lastVoiced >= this.settings.endSilenceMs) return 'utterance'
    if (!this.speaking && time - this.started >= this.settings.noSpeechMs) return 'silence'
  }

  private observe(rms: number, time: number) {
    const interval = Math.min(50, time - this.lastSample)
    this.lastSample = time
    const threshold = this.threshold!
    if (rms >= threshold) {
      this.lastVoiced = time
      this.voicedMs += interval
      if (rms >= Math.max(0.035, threshold * 2)) this.strongMs += interval
      // Accept short, clearly voiced answers while filtering clicks and brief spikes.
      this.speaking ||= this.voicedMs >= this.settings.minSpeechMs || this.strongMs >= this.settings.minSpeechMs / 2
    } else if (!this.speaking && this.lastVoiced !== undefined && time - this.lastVoiced >= 200) {
      this.voicedMs = 0
      this.strongMs = 0
    }
  }
}
