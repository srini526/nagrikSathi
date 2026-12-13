import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import {
  ArrowRight, BookOpen, ChevronDown, CircleAlert, ClipboardCheck, Compass, Globe2, Info, ListChecks, LoaderCircle,
  MessageCircle, Mic, Plus, ShieldCheck, Square, Volume2, X,
} from 'lucide-react'
import '@fontsource-variable/noto-sans'
import '@fontsource-variable/noto-sans-devanagari'
import { SchemeInformation, type ChecklistProgress } from './scheme-information'
import { languageNames, readPreference, savePreference, translator, type CopyKey, type Translate } from './language'
import type { Language } from './contracts'
import { useConversation } from './use-conversation'
import { useBackendHealth } from './use-backend-health'
import { TextComposer, TranscriptReview, VoicePanel } from './voice-panel'
import { ReportPreview } from './citizen-report'
import { VoiceOverview } from './voice-overview'
import './style.css'

const suggestions = [
  { label: 'find', message: 'findText', Icon: Compass },
  { label: 'check', message: 'checkText', Icon: ClipboardCheck },
  { label: 'docs', message: 'docsText', Icon: ListChecks },
  { label: 'apply', message: 'applyText', Icon: BookOpen },
] satisfies { label: CopyKey; message: CopyKey; Icon: typeof Compass }[]

function BrandMark() {
  return <span className="brand-mark"><MessageCircle aria-hidden="true" /><span /></span>
}

const languages = ['mr', 'hi', 'en'] as const

function LanguageMenu({ language, locked, onChange, t }: {
  language: Language; locked: boolean; onChange: (language: Language) => void; t: Translate
}) {
  const [open, setOpen] = useState(false)
  const container = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const options = useRef<Array<HTMLButtonElement | null>>([])
  const visible = open && !locked

  useEffect(() => {
    if (!visible) return
    options.current[languages.indexOf(language)]?.focus()
    function dismiss(event: PointerEvent) {
      if (event.target instanceof Node && !container.current?.contains(event.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', dismiss)
    return () => document.removeEventListener('pointerdown', dismiss)
  }, [visible, language])

  function close() {
    setOpen(false)
    trigger.current?.focus()
  }

  return <div className="language-control" ref={container}
    onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false) }}>
    <button className="language-trigger" type="button" ref={trigger} disabled={locked}
      aria-label={t('language') + ': ' + languageNames[language]}
      aria-haspopup="menu" aria-expanded={visible} aria-controls={visible ? 'language-options' : undefined}
      onClick={() => setOpen(!visible)}
      onKeyDown={(event) => {
        if (['ArrowDown', 'ArrowUp'].includes(event.key)) { event.preventDefault(); setOpen(true) }
      }}>
      <Globe2 aria-hidden="true" /><span lang={language}>{languageNames[language]}</span><ChevronDown aria-hidden="true" />
    </button>
    {visible && <div id="language-options" className="language-options" role="menu" aria-label={t('language')}>
      {languages.map((lang, index) => <button type="button" key={lang} role="menuitemradio"
        tabIndex={-1} aria-checked={lang === language} lang={lang} ref={(node) => { options.current[index] = node }}
        onClick={() => { onChange(lang); close() }}
        onKeyDown={(event) => {
          if (event.key === 'Escape') { event.preventDefault(); close(); return }
          const last = languages.length - 1
          const next = { ArrowDown: (index + 1) % languages.length, ArrowUp: (index + last) % languages.length,
            Home: 0, End: last }[event.key]
          if (next !== undefined) { event.preventDefault(); options.current[next]?.focus() }
        }}>{languageNames[lang]}</button>)}
    </div>}
  </div>
}

function Header({ chat, t, large, onTextSize, onHome, onReset }: {
  chat: ReturnType<typeof useConversation>; t: Translate; large: boolean; onTextSize: (large: boolean) => void
  onHome: () => void; onReset: () => void
}) {
  const settings = useRef<HTMLDialogElement>(null)
  const languageLocked = !['idle', 'confirming', 'speaking'].includes(chat.phase)
  return (
    <header className="site-header">
      <div className="header-inner">
        <div className="brand-stack">
          <button className="brand" type="button" aria-label={t('home')} onClick={onHome}>
            <BrandMark />
            <strong>NagrikSaathi</strong>
          </button>
          <span className="brand-tagline">{t('tagline')}</span>
        </div>
        <div className="header-actions">
          <LanguageMenu language={chat.language} onChange={chat.changeLanguage} locked={languageLocked} t={t} />
          <button className="outline-button new-button" type="button" onClick={onReset}>
            <Plus aria-hidden="true" /><span>{t('newChat')}</span>
          </button>
          <button className="icon-button" type="button" aria-label={t('settings')}
            onClick={() => settings.current?.showModal()}>
            <Info aria-hidden="true" />
          </button>
        </div>
      </div>
      <dialog ref={settings} aria-labelledby="settings-heading">
        <div className="dialog-title">
          <h2 id="settings-heading">{t('settings')}</h2>
          <form method="dialog"><button className="icon-button" aria-label={t('close')} autoFocus><X aria-hidden="true" /></button></form>
        </div>
        <label className="consent text-size">
          <input type="checkbox" checked={large} onChange={(event) => onTextSize(event.currentTarget.checked)} />
          {t('largerText')}
        </label>
        <label className="consent text-size">
          <input type="checkbox" checked={chat.autoReview} onChange={(event) => chat.setAutoReview(event.currentTarget.checked)} />
          {t('fasterVoice')}
        </label>
        <p>{t('privacy')}</p>
        <p>{t('preliminary')}</p>
      </dialog>
    </header>
  )
}

function AudioControls({ chat, t }: { chat: ReturnType<typeof useConversation>; t: Translate }) {
  const { phase, turns } = chat
  if (chat.loopStatus === 'active' || !turns.at(-1)?.reply.voiceId || !chat.voice?.synthesis_available) return null
  const active = phase === 'speaking' || phase === 'synthesizing'
  return <div className="audio-controls">
    {active
      ? <button type="button" className="outline-button" onClick={chat.stop}><Square aria-hidden="true" />{t('stop')}</button>
      : <button type="button" className="outline-button" disabled={phase !== 'idle'} onClick={chat.play}>
        <Volume2 aria-hidden="true" />{t(chat.audioReady ? 'replay' : 'play')}
      </button>}
  </div>
}

export function App({ apiUrl }: { apiUrl?: string }) {
  const configuredApiUrl = import.meta.env.VITE_API_URL?.trim()
  apiUrl ??= configuredApiUrl === '/' ? window.location.origin : configuredApiUrl?.replace(/\/+$/, '')
  const { health, retry } = useBackendHealth(apiUrl)
  const chat = useConversation(apiUrl, health === 'ready', home)
  const refined = import.meta.env.VITE_FINALE_VOICE_UI === 'true'
  const reportEnabled = import.meta.env.VITE_FINALE_REPORT === 'true'
  const [reportFor, setReportFor] = useState<{ key: string; language: Language }>()
  const handledReport = useRef(0)
  const { language, turns, phase, sessionVersion } = chat
  const t = translator(language)
  const input = useRef<HTMLTextAreaElement>(null)
  const main = useRef<HTMLElement>(null)
  const resetDialog = useRef<HTMLDialogElement>(null)
  const latestTurn = useRef<HTMLElement>(null)
  const focusEvidence = useRef(false)
  const follow = useRef(true)
  const composerRequested = useRef(false)
  const [large, setLarge] = useState(() => readPreference('largerText') === 'true')
  const [showText, setShowText] = useState(false)
  const [view, setView] = useState<'welcome' | 'voice' | 'text'>('welcome')
  const resumeView = useRef<'voice' | 'text'>('text')
  const [lastClear, setLastClear] = useState(chat.clearVersion)
  const [checklistState, setChecklistState] = useState<{ session: number; progress: ChecklistProgress }>({
    session: sessionVersion, progress: {},
  })
  const [printId, setPrintId] = useState<number>()
  const active = view === 'text'
  const latest = turns.at(-1)
  const replyLanguage = latest?.reply.message.language ?? language
  const newestId = latest?.id
  const latestAction = latest?.action
  const reportKey = sessionVersion + ':' + (newestId ?? 0)
  const applicantProgress = refined ? latest?.reply.message.applicant_progress : undefined
  const voiceEvidence = latestAction?.type.startsWith('open_')
  const idleForInput = chat.backendReady && ['idle', 'speaking', 'synthesizing'].includes(phase)
  if (checklistState.session !== sessionVersion) {
    setChecklistState({ session: sessionVersion, progress: {} })
    setPrintId(undefined)
  }
  if (lastClear !== chat.clearVersion) {
    setLastClear(chat.clearVersion)
    setView('welcome')
    setShowText(false)
  }

  useEffect(() => {
    document.documentElement.lang = language
    document.documentElement.dataset.large = String(large)
  }, [language, large])

  useEffect(() => {
    const dialog = resetDialog.current
    if (chat.resetPrompt && dialog && !dialog.open) dialog.showModal()
    if (!chat.resetPrompt && dialog?.open) dialog.close()
  }, [chat.resetPrompt])

  useEffect(() => {
    if (showText && composerRequested.current) {
      composerRequested.current = false
      input.current?.focus()
    }
  }, [showText, view])

  useEffect(() => {
    function trackScroll() {
      follow.current = document.documentElement.scrollHeight - window.scrollY - window.innerHeight < 220
    }
    window.addEventListener('scroll', trackScroll, { passive: true })
    return () => window.removeEventListener('scroll', trackScroll)
  }, [])

  useEffect(() => {
    if (newestId && follow.current) latestTurn.current?.scrollIntoView?.({ block: 'nearest' })
  }, [newestId])

  useEffect(() => {
    if (!chat.reportRequest || chat.reportRequest.count === handledReport.current) return
    handledReport.current = chat.reportRequest.count
    if (reportEnabled) setReportFor({ key: reportKey, language: chat.reportRequest.language })
  }, [chat.reportRequest, reportEnabled, reportKey])

  useEffect(() => {
    if (!latestAction?.type.startsWith('open_')) return
    const evidence = latestTurn.current?.querySelector<HTMLElement>('[data-action-target]')
    evidence?.focus({ preventScroll: true })
    evidence?.scrollIntoView?.({ block: 'nearest' })
  }, [latestAction])

  useEffect(() => {
    if (view !== 'text' || !focusEvidence.current) return
    focusEvidence.current = false
    latestTurn.current?.focus({ preventScroll: true })
    latestTurn.current?.scrollIntoView?.({ block: 'start' })
  }, [view])

  useEffect(() => {
    const clearPrint = () => setPrintId(undefined)
    window.addEventListener('afterprint', clearPrint)
    return () => window.removeEventListener('afterprint', clearPrint)
  }, [])

  function focusComposer() {
    if (view === 'voice') {
      chat.pauseForNavigation()
      setView('text')
    }
    if (input.current) input.current.focus()
    else {
      composerRequested.current = true
      setShowText(true)
    }
  }

  function toggleDocument(key: string) {
    setChecklistState(({ session, progress }) => ({ session, progress: { ...progress, [key]: !progress[key] } }))
  }

  function reset() {
    chat.reset()
    setView('welcome')
    resumeView.current = 'text'
    setShowText(false)
    follow.current = true
    window.scrollTo(0, 0)
  }

  function home() {
    if (view !== 'welcome') resumeView.current = view
    chat.pauseForNavigation()
    setView('welcome')
    setShowText(false)
    follow.current = true
    window.scrollTo(0, 0)
    main.current?.focus()
  }

  function open(next: 'voice' | 'text') {
    if (view !== next) chat.pauseForNavigation()
    setView(next)
    window.scrollTo(0, 0)
    main.current?.focus()
  }

  function record() {
    if (view === 'welcome') setView('voice')
    void chat.record()
  }

  function startLoop() {
    setView('voice')
    void chat.startLoop()
  }

  function submit(message?: string) {
    if (view === 'welcome' && idleForInput && (message ?? chat.draft).trim()) setView('text')
    void chat.submit(message)
  }

  function print(id: number) {
    flushSync(() => setPrintId(id))
    window.print()
  }

  function previewReport() {
    chat.pauseForNavigation()
    setReportFor({ key: reportKey, language: replyLanguage })
  }

  if (reportEnabled && reportFor?.key === reportKey) {
    return <ReportPreview {...{ language, t }} reportLanguage={reportFor.language} progress={checklistState.progress}
      fetchReport={(signal) => chat.fetchReport(signal, reportFor.language)}
      checkExpiry={chat.checkExpiry} onClose={() => {
        setReportFor(undefined)
        requestAnimationFrame(() => document.getElementById('preview-report')?.focus())
      }} />
  }

  return (
    <>
      <a className="skip-link" href="#main">{t('skip')}</a>
      <Header chat={chat} t={t} large={large} onTextSize={(enabled) => {
        setLarge(enabled)
        savePreference('largerText', String(enabled))
      }} onHome={home} onReset={reset} />
      <dialog ref={resetDialog} aria-labelledby="reset-heading" onClose={chat.dismissReset}>
        <h2 id="reset-heading">{t('confirmNew')}</h2>
        <p>{t('resetNote')}</p>
        <div className="actions">
          <form method="dialog"><button className="outline-button" autoFocus>{t('cancel')}</button></form>
          <button className="primary-button" type="button" onClick={reset}>{t('newChat')}</button>
        </div>
      </dialog>
      <main id="main" ref={main} className={`app-main ${refined ? 'voice-ui' : ''} ${active ? 'has-conversation' : ''} ${view === 'voice' ? 'voice-mode' : ''}`} tabIndex={-1}>
        <div className="sr-only" role="status" aria-atomic="true" lang={turns.at(-1)?.reply.message.language}>
          {view !== 'welcome' && latest?.reply.message.display_text}
        </div>
        {health !== 'ready' && <div className="alert service-alert">
          <p id="service-status" role="status" aria-atomic="true">
            {health === 'connecting' ? <LoaderCircle className="spinner" aria-hidden="true" /> : <CircleAlert aria-hidden="true" />}
            {t(health === 'connecting' ? 'connecting' : health === 'unavailable' ? 'serviceDown' : 'serviceSetup')}
          </p>
          {health === 'unavailable' && <button className="outline-button" type="button" onClick={retry}>{t('retry')}</button>}
        </div>}
        {chat.expired && <p className="alert" role="status"><Info aria-hidden="true" />{t(chat.expired)}</p>}
        <div className="workspace">
          {view === 'welcome' && <div className="welcome">
            <h1>{t('greeting')}</h1>
            <p>{t('introduction')}</p>
            <div className="welcome-rule" aria-hidden="true" />
            <p className="welcome-privacy"><ShieldCheck aria-hidden="true" />{t('privacyShort')}</p>
            {(latest || phase === 'thinking') && <button className="primary-button resume-button" type="button"
              onClick={() => open(resumeView.current)}><ArrowRight aria-hidden="true" />{t('resume')}</button>}
          </div>}
          {view === 'voice' && <div className="voice-mode-header">
            <div>
              <h1>{t('voiceMode')}</h1>
              {refined && <div className="voice-context">
                <span className="voice-language"><Globe2 aria-hidden="true" /><span lang={replyLanguage}>{languageNames[replyLanguage]}</span></span>
                {applicantProgress?.scheme && <span className="selected-scheme">
                  <span>{t('selectedScheme')}</span><strong lang={latest?.reply.message.language}>{applicantProgress.scheme.name}</strong>
                </span>}
              </div>}
            </div>
            <button className="quiet-button" type="button" onClick={home}>{t('backHome')}</button>
          </div>}
          <VoicePanel chat={chat} t={t} onType={focusComposer} onRecord={record} onStartLoop={startLoop} focused={view === 'voice'} refined={refined} />
          <div className="conversation-column">
            {view === 'voice' && <>
              {chat.transcript && <TranscriptReview chat={chat} t={t} />}
              {latest && <section className="focused-reply" aria-label={t('reply')} ref={latestTurn}>
                <div className="reply-label"><BrandMark /><span>{t('reply')}</span></div>
                <p lang={latest.reply.message.language}>{latest.reply.message.display_text}</p>
                {latest.reply.message.status === 'degraded' &&
                  <div className="degraded"><Info aria-hidden="true" />{t('degraded')}</div>}
                <AudioControls chat={chat} t={t} />
                {voiceEvidence && <SchemeInformation reply={latest.reply.message} action={latestAction} refined={refined}
                  {...{ t, language, apiUrl }} progress={checklistState.progress} onToggle={toggleDocument}
                  onPrint={() => print(latest.id)} printActive={printId === latest.id}
                  onChoose={idleForInput && chat.loopStatus !== 'active' ? submit : undefined} />}
              </section>}
              {applicantProgress && <VoiceOverview progress={applicantProgress} {...{ language, t }}
                disabled={!idleForInput || chat.loopStatus === 'active'} onAction={submit} />}
              <div className="voice-mode-actions">
                {latest?.reply.message.scheme_cards.length ? <button className="outline-button" type="button"
                  onClick={() => { focusEvidence.current = true; open('text') }}>
                  <BookOpen aria-hidden="true" />{t('showEvidence')}
                </button> : null}
                {!refined && <button className="quiet-button" type="button" onClick={() => open('text')}>{t('openText')}</button>}
              </div>
            </>}
            {reportEnabled && latest && view !== 'welcome' && <button id="preview-report" className="outline-button report-preview-button"
              type="button" onClick={previewReport} disabled={!idleForInput || chat.resetPrompt}>
              <ClipboardCheck aria-hidden="true" />{t('previewReport')}
            </button>}
            {view !== 'voice' && <>
            {active && (
              <section className="conversation" aria-labelledby="conversation-title">
                <h1 id="conversation-title">{t('history')}</h1>
                {turns.map((turn) => {
                  const latest = turn.id === newestId
                  const { message } = turn.reply
                  return (
                    <article className="turn" key={turn.id} ref={latest ? latestTurn : undefined} tabIndex={latest ? -1 : undefined}>
                      <div className="user-message">
                        <span>{t('you')}</span>
                        <p lang={turn.input ? turn.inputLanguage : language}>{turn.input ?? t('privateMessage')}</p>
                      </div>
                      <div className="assistant-message">
                        <div className="reply-label"><BrandMark /><span>{t('reply')}</span></div>
                        <p className="reply-text" lang={message.language}>{message.display_text}</p>
                        {message.status === 'degraded' && <div className="degraded"><Info aria-hidden="true" />{t('degraded')}</div>}
                        {latest && <AudioControls chat={chat} t={t} />}
                      </div>
                      {!turn.superseded && <SchemeInformation reply={message} t={t} language={language} apiUrl={apiUrl} compact={!latest}
                        refined={refined} action={latest ? turn.action : undefined} onChoose={latest && idleForInput ? submit : undefined}
                        progress={checklistState.progress} onToggle={toggleDocument}
                        onPrint={() => print(turn.id)} printActive={printId === turn.id} />}
                    </article>
                  )
                })}
              </section>
            )}
            {chat.transcript && <TranscriptReview chat={chat} t={t} />}
            {(showText || active) && <TextComposer chat={chat} t={t} input={input} onSubmit={() => submit()} />}
            {active && <button className="outline-button open-voice" type="button" onClick={() => open('voice')}>
              <Mic aria-hidden="true" />{t('voiceMode')}
            </button>}
            {active && applicantProgress && <VoiceOverview progress={applicantProgress} {...{ language, t }}
              disabled={!idleForInput} onAction={submit} />}
            {(!active || !applicantProgress) && <section className="suggestions" aria-labelledby="suggestions-heading">
              <h2 id="suggestions-heading">{t('suggestions')}</h2>
              <div className="suggestion-grid">
                {suggestions.map(({ label, message, Icon }) => (
                  <button className="suggestion" type="button" key={label} disabled={!idleForInput}
                    onClick={() => submit(t(message))}>
                    <span className="suggestion-icon"><Icon aria-hidden="true" /></span>
                    <span>{t(label)}</span><ArrowRight aria-hidden="true" className="suggestion-arrow" />
                  </button>
                ))}
              </div>
            </section>}
            </>}
          </div>
        </div>
      </main>
      <footer className="site-footer">
        <ShieldCheck aria-hidden="true" /><p>{t('preliminary')}</p>
      </footer>
    </>
  )
}

const root = document.getElementById('root')
if (root) createRoot(root).render(<App />)
