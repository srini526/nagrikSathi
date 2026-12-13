import { expect, it } from 'vitest'
import { continuousVoiceDefaults, VoiceActivity } from './voice-activity'

it.each([[800, 800], [1000, 1000], [1200, 2600]])(
  'evaluates %d ms of silence with a slower speaker and steady background noise',
  (threshold, expected) => {
    const activity = new VoiceActivity(0, { ...continuousVoiceDefaults, endSilenceMs: threshold })
    let ended: number | undefined
    for (let ms = 50; ms <= 3600; ms += 50) {
      const talking = ms >= 550 && ms <= 900 || ms >= 2000 && ms <= 2300
      if (activity.sample(talking ? 0.12 : 0.02, ms) === 'utterance') {
        ended = ms - 900
        break
      }
    }
    expect(ended).toBe(expected)
  },
)
