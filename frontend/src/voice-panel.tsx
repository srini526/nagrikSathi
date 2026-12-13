import { useEffect, useRef } from 'react'
import { Check, CircleAlert, Headphones, Keyboard, LoaderCircle, Mic, RotateCcw, Send, Square, Volume2 } from 'lucide-react'
import { languageNames, locales, type Translate } from './language'
import type { useConversation } from './use-conversation'

type Chat = ReturnType<typeof useConversation>

export function VoicePanel({ chat, t, onType, onRecord = chat.record, onStartLoop = chat.startLoop, focused = false, refined = false }: {
  chat: Chat; t: Translate; onType: () => void; onRecord?: () => void; onStartLoop?: () => void; focused?: boolean; refined?: boolean
}) {
  const { phase, voice, error } = chat
  const continuous = chat.loopStatus === 'active'
  const loopAvailable = chat.loopSupported && chat.backendReady &&
    voice?.transcription_available && voice.synthesis_available
  const recording = phase === 'recording'
  const ready = ['idle', 'speaking', 'synthesizing'].includes(phase)
  const busy = ['permission', 'transcribing', 'thinking', 'synthesizing'].includes(phase)
  const available = chat.backendReady && chat.recordingSupported && voice?.transcription_available
  const activity = phase === 'idle'
    ? error || !chat.backendReady ? undefined : !chat.recordingSupported ? t('unsupportedMic')
      : voice === undefined ? t('speechChecking')
        : !available ? t(voice && !voice.synthesis_available ? 'speechUnavailable' : 'speechDown')
        : chat.consent ? t('idle') : t('consentFirst')
    : t(refined && phase === 'thinking' ? 'understanding' : refined && phase === 'speaking' ? 'speakingNow' : phase)
  const action = t(recording ? 'finish' : chat.transcriptionFailures >= 2 ? 'recordAgain' : 'start')
  const number = new Intl.NumberFormat(locales[chat.language])

  return (
    <section className="voice-panel" aria-label={t('voiceTitle')} data-phase={phase} data-loop-state={chat.loopEnabled ? chat.loopStatus : undefined}>
      <div className="voice-heading">
        <h2>{t(refined && focused ? 'microphone' : 'voiceTitle')}</h2>
        <button className="quiet-button guide-button" type="button" onClick={chat.toggleGuide}
          disabled={continuous || phase !== 'idle' && !chat.guidePlaying}>
          {chat.guidePlaying ? <Square aria-hidden="true" /> : <Headphones aria-hidden="true" />}
          {t(chat.guidePlaying ? 'stopGuide' : 'listenGuide')}
        </button>
      </div>
      {(!focused || !chat.consent) && <p className="voice-intro">{t('voiceIntro')}</p>}
      <div className="voice-interaction">
        <div className="mic-frame" ref={refined ? chat.audioOrb : undefined}>
          {refined && <span className="voice-aura" aria-hidden="true" />}
          <button className="mic-button" type="button" aria-label={action}
            aria-describedby={chat.backendReady ? 'voice-activity' : 'service-status'}
            disabled={!recording && (continuous || !ready || !available || !chat.consent)}
            onClick={onRecord}>
            {recording ? <Square aria-hidden="true" fill="currentColor" />
              : busy ? <LoaderCircle className="spinner" aria-hidden="true" />
                : refined && phase === 'speaking' ? <Volume2 aria-hidden="true" /> : <Mic aria-hidden="true" />}
          </button>
        </div>
        <div className="voice-feedback">
          {(!refined || phase === 'idle' && chat.consent && !continuous && !error) &&
            <p className="mic-action">{recording || ready ? action : t('voiceTitle')}</p>}
          <p className="voice-activity" id="voice-activity" role="status" aria-atomic="true">
            {recording && <span className="recording-dot" aria-hidden="true" />}
            {activity ?? (refined && error ? t('turnError') : undefined)}
          </p>
          {recording && <p className="timer" aria-label={t('timer')}>
            {number.format(chat.elapsed)} / {number.format(voice?.max_audio_seconds ?? 0)} s
          </p>}
          {recording && (focused || continuous) && <div className="audio-level" aria-hidden="true">
            <span ref={chat.audioBar} style={{ transform: 'scaleX(0)' }} />
          </div>}
          {['permission', 'recording', 'transcribing'].includes(phase) && (
            <button type="button" className="quiet-button" onClick={chat.cancelRecording}>{t('cancelRecording')}</button>
          )}
        </div>
      </div>
      {available && (
        <label className="consent">
          <input type="checkbox" checked={chat.consent} disabled={!ready || continuous}
            onChange={(event) => chat.setConsent(event.currentTarget.checked)} />
          {t('consent')}
        </label>
      )}
      {loopAvailable && <section className="continuous-controls" aria-labelledby="continuous-title">
        <h3 id="continuous-title">{t('continuousVoice')}</h3>
        <div className="actions">
          {continuous ? <>
            {phase === 'speaking' && <button type="button" className="primary-button loop-interrupt" onClick={chat.interruptLoop}>
              {t('interruptContinuous')}
            </button>}
            <button type="button" className="outline-button loop-end" onClick={chat.endLoop}>{t('endContinuous')}</button>
          </> : <button type="button" className="outline-button loop-start" disabled={!chat.consent || phase !== 'idle'}
            aria-describedby={chat.consent ? 'voice-activity' : undefined} onClick={onStartLoop}>
            {t('startContinuous')}
          </button>}
          {chat.loopStatus !== 'idle' && <button type="button" className="quiet-button loop-manual" onClick={chat.manualVoice}>
            {t('manualVoice')}
          </button>}
        </div>
        {['paused', 'stopped'].includes(chat.loopStatus) && <p className="voice-activity" role="status">
          {t(chat.loopStatus === 'paused' ? 'loopPaused' : 'loopStopped')}
        </p>}
      </section>}
      {error && !chat.transcript && <p className="alert" role="alert"><CircleAlert aria-hidden="true" />{t(error)}</p>}
      {phase === 'idle' && chat.transcriptionFailures >= 2 && (
        <p className="voice-activity" role="status">{t('transcriptionFallback')}</p>
      )}
      {chat.canRetryVoice && phase === 'idle' && (
        <button type="button" className="quiet-button" onClick={chat.retryVoiceStatus}>{t('retryVoice')}</button>
      )}
      {(!focused || refined) && <button type="button" className="quiet-button type-link" onClick={onType}>
        <Keyboard aria-hidden="true" />{t(focused ? 'openText' : 'typeInstead')}
      </button>}
    </section>
  )
}

export function TranscriptReview({ chat, t }: { chat: Chat; t: Translate }) {
  const heading = useRef<HTMLHeadingElement>(null)
  const { transcript, phase, error } = chat
  const reviewing = phase === 'confirming'
  useEffect(() => { heading.current?.focus() }, [])
  if (!transcript) return null

  return (
    <form className="review" aria-labelledby="review-heading"
      onSubmit={(event) => { event.preventDefault(); void chat.submit() }}>
      <h2 id="review-heading" tabIndex={-1} ref={heading}>{t('review')}</h2>
      <p id="review-note">
        {t(chat.loopStatus === 'active' ? 'loopReview' : 'reviewNote')}{' '}
        {transcript.language && <>{t('detected')} <span lang={transcript.language}>{languageNames[transcript.language]}</span>.</>}
      </p>
      <label htmlFor="transcript" className="sr-only">{t('review')}</label>
      <textarea id="transcript" rows={3} aria-describedby="review-note" maxLength={1200}
        value={transcript.transcript} readOnly={!reviewing} lang={transcript.language}
        onChange={(event) => chat.editTranscript(event.currentTarget.value)} />
      {chat.countdown !== undefined && <p className="review-countdown" role="timer">
        {t('sendingSoon')} {new Intl.NumberFormat(locales[chat.language]).format(chat.countdown)} {t('seconds')}
      </p>}
      {error && <p className="alert" role="alert"><CircleAlert aria-hidden="true" />{t(error)}</p>}
      <div className="actions">
        <button className="primary-button" type="submit" disabled={!chat.backendReady || !reviewing || !transcript.transcript.trim()}>
          <Check aria-hidden="true" />{t('confirm')}
        </button>
        <button className="outline-button" type="button" disabled={!reviewing} onClick={() => void chat.record()}>
          <RotateCcw aria-hidden="true" />{t('recordAgain')}
        </button>
        {chat.countdown !== undefined && <button className="outline-button" type="button" onClick={chat.stopAutoSend}>
          {t('keepReviewing')}
        </button>}
        <button className="quiet-button" type="button" disabled={!reviewing} onClick={chat.discardTranscript}>{t('cancel')}</button>
      </div>
    </form>
  )
}

export function TextComposer({ chat, t, input, onSubmit = chat.submit }: {
  chat: Chat; t: Translate; input: React.RefObject<HTMLTextAreaElement | null>; onSubmit?: () => void
}) {
  const canSend = chat.backendReady && ['idle', 'speaking', 'synthesizing'].includes(chat.phase)
  return (
    <form className="text-form" onSubmit={(event) => { event.preventDefault(); void onSubmit() }}>
      <label htmlFor="message">{t('typeInstead')}</label>
      <div className="text-row">
        <textarea ref={input} id="message" rows={2} maxLength={1200} value={chat.draft}
          placeholder={t('typePlaceholder')} onChange={(event) => chat.setDraft(event.currentTarget.value)} />
        <button className="primary-button send-button" type="submit" disabled={!canSend || !chat.draft.trim()}>
          <Send aria-hidden="true" /><span>{t('send')}</span>
        </button>
      </div>
    </form>
  )
}
