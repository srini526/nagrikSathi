const prefix = 'nagriksaathi.voice.'

export type VoiceTurnTiming = { started: number; confirmation: number }

export function clearVoiceTiming(...stages: string[]) {
  for (const stage of stages) performance.clearMeasures(prefix + stage)
}

export function measureVoice(stage: string, start: number, duration = performance.now() - start) {
  clearVoiceTiming(stage)
  performance.measure(prefix + stage, { start, duration: Math.max(0, duration) })
}

export function readServerTiming(header: string | null, stage: string) {
  const value = header?.split(',').map((entry) => entry.trim()).find((entry) => entry.startsWith(stage + ';dur='))
  const ms = Number(value?.split('=')[1])
  return Number.isFinite(ms) && ms >= 0 ? ms : undefined
}

export function recordPlayback(started: number, turn?: VoiceTurnTiming) {
  const playedAt = performance.now()
  measureVoice('playback-start', started, playedAt - started)
  if (turn) {
    const elapsed = playedAt - turn.started
    measureVoice('turn', turn.started, elapsed)
    measureVoice('system', turn.started, elapsed - turn.confirmation)
  }
}
