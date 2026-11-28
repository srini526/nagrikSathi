import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import {
  ArrowRight, BookOpen, CircleAlert, ClipboardCheck, Compass, Globe2, Info, ListChecks, LoaderCircle,
  MessageCircle, Plus, ShieldCheck, Square, Volume2, X,
} from 'lucide-react'
import '@fontsource-variable/noto-sans'
import '@fontsource-variable/noto-sans-devanagari'
import { SchemeInformation, type ChecklistProgress } from './scheme-information'
import { languageNames, translator, type CopyKey, type Translate } from './language'
import type { Language } from './contracts'
import { useConversation } from './use-conversation'
import { TextComposer, TranscriptReview, VoicePanel } from './voice-panel'
import './style.css'

const apiUrl = import.meta.env.VITE_API_URL?.trim().replace(/\/+$/, '')
const suggestions = [
  { label: 'find', message: 'findText', Icon: Compass },
  { label: 'check', message: 'checkText', Icon: ClipboardCheck },
  { label: 'docs', message: 'docsText', Icon: ListChecks },
  { label: 'apply', message: 'applyText', Icon: BookOpen },
] satisfies { label: CopyKey; message: CopyKey; Icon: typeof Compass }[]

function BrandMark() {
  return <span className="brand-mark"><MessageCircle aria-hidden="true" /><span /></span>
}

function Header({ chat, t, large, onTextSize }: {
  chat: ReturnType<typeof useConversation>; t: Translate; large: boolean; onTextSize: (large: boolean) => void
}) {
  const settings = useRef<HTMLDialogElement>(null)
  const languageLocked = !['idle', 'confirming', 'speaking'].includes(chat.phase)
  return (
    <header className="site-header">
      <div className="header-inner">
        <div className="brand">
          <BrandMark />
          <span className="brand-copy"><strong>NagrikSaathi</strong><span>{t('tagline')}</span></span>
        </div>
        <div className="header-actions">
          <label className="language-control">
            <Globe2 aria-hidden="true" /><span className="sr-only">{t('language')}</span>
            <select value={chat.language} disabled={languageLocked}
              onChange={(event) => chat.changeLanguage(event.currentTarget.value as Language)}>
              {Object.entries(languageNames).map(([lang, name]) => <option key={lang} value={lang} lang={lang}>{name}</option>)}
            </select>
          </label>
          <button className="outline-button new-button" type="button" onClick={chat.reset}>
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
        <p>{t('privacy')}</p>
        <p>{t('preliminary')}</p>
      </dialog>
    </header>
  )
}

function useHealth() {
  const [health, setHealth] = useState<'offline' | 'online'>()
  useEffect(() => {
    if (!apiUrl) return
    const controller = new AbortController()
    const timeout = window.setTimeout(() => controller.abort(), 5000)
    fetch(apiUrl + '/api/health', { cache: 'no-store', signal: controller.signal })
      .then(async (response) => {
        if (!response.ok || (await response.json()).status !== 'ok') throw new Error('Health failure')
        setHealth('online')
      })
      .catch(() => setHealth('offline'))
      .finally(() => window.clearTimeout(timeout))
    return () => { controller.abort(); window.clearTimeout(timeout) }
  }, [])
  return health
}

function App() {
  const chat = useConversation(apiUrl)
  const { language, turns, phase, sessionVersion } = chat
  const t = translator(language)
  const health = useHealth()
  const input = useRef<HTMLTextAreaElement>(null)
  const latestTurn = useRef<HTMLElement>(null)
  const follow = useRef(true)
  const composerRequested = useRef(false)
  const [large, setLarge] = useState(false)
  const [showText, setShowText] = useState(false)
  const [checklistState, setChecklistState] = useState<{ session: number; progress: ChecklistProgress }>({
    session: sessionVersion, progress: {},
  })
  const [printId, setPrintId] = useState<number>()
  const active = turns.length > 0
  const newestId = turns.at(-1)?.id
  const idleForInput = ['idle', 'speaking', 'synthesizing'].includes(phase)
  const networkProblem = !apiUrl ? t('serviceSetup')
    : health === 'offline' && !chat.voice && !active ? t('serviceDown') : undefined
  if (checklistState.session !== sessionVersion) {
    setChecklistState({ session: sessionVersion, progress: {} })
    setPrintId(undefined)
  }

  useEffect(() => {
    document.documentElement.lang = language
    document.documentElement.dataset.large = String(large)
  }, [language, large])

  useEffect(() => {
    if (showText && composerRequested.current) {
      composerRequested.current = false
      input.current?.focus()
    }
  }, [showText, active])

  useEffect(() => {
    function trackScroll() {
      follow.current = document.documentElement.scrollHeight - window.scrollY - window.innerHeight < 220
    }
    window.addEventListener('scroll', trackScroll, { passive: true })
    return () => window.removeEventListener('scroll', trackScroll)
  }, [])

  useEffect(() => {
    if (newestId && follow.current) latestTurn.current?.scrollIntoView({ block: 'nearest' })
  }, [newestId])

  useEffect(() => {
    const clearPrint = () => setPrintId(undefined)
    window.addEventListener('afterprint', clearPrint)
    return () => window.removeEventListener('afterprint', clearPrint)
  }, [])

  function focusComposer() {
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
    setShowText(false)
    follow.current = true
    window.scrollTo(0, 0)
  }

  function print(id: number) {
    flushSync(() => setPrintId(id))
    window.print()
  }

  return (
    <>
      <a className="skip-link" href="#main">{t('skip')}</a>
      <Header chat={{ ...chat, reset }} t={t} large={large} onTextSize={setLarge} />
      <main id="main" className={active ? 'app-main has-conversation' : 'app-main'} tabIndex={-1}>
        <div className="sr-only" role="status" aria-atomic="true" lang={turns.at(-1)?.reply.message.language}>
          {turns.at(-1)?.reply.message.display_text}
        </div>
        {networkProblem && <p className="alert service-alert" role="status"><CircleAlert aria-hidden="true" />{networkProblem}</p>}
        <div className="workspace">
          {!active && <div className="welcome">
            <h1>{t('greeting')}</h1>
            <p>{t('introduction')}</p>
            <div className="welcome-rule" aria-hidden="true" />
            <p className="welcome-privacy"><ShieldCheck aria-hidden="true" />{t('privacyShort')}</p>
          </div>}
          <VoicePanel chat={chat} t={t} onType={focusComposer} />
          <div className="conversation-column">
            {active && (
              <section className="conversation" aria-labelledby="conversation-title">
                <h1 id="conversation-title">{t('history')}</h1>
                {chat.expired && <p className="alert" role="status"><Info aria-hidden="true" />{t('expired')}</p>}
                {turns.map((turn) => {
                  const latest = turn.id === newestId
                  const { message, voiceId } = turn.reply
                  const playing = phase === 'speaking'
                  const preparing = phase === 'synthesizing'
                  return (
                    <article className="turn" key={turn.id} ref={latest ? latestTurn : undefined}>
                      <div className="user-message">
                        <span>{t('you')}</span>
                        <p lang={turn.input ? turn.language : language}>{turn.input ?? t('privateMessage')}</p>
                      </div>
                      <div className="assistant-message">
                        <div className="reply-label"><BrandMark /><span>{t('reply')}</span></div>
                        <p className="reply-text" lang={message.language}>{message.display_text}</p>
                        {message.status === 'degraded' && <div className="degraded"><Info aria-hidden="true" />{t('degraded')}</div>}
                        {latest && voiceId && chat.voice?.synthesis_available && (
                          <div className="audio-controls">
                            {playing || preparing
                              ? <button type="button" className="outline-button" onClick={chat.stop}>
                                <Square aria-hidden="true" />{t('stop')}
                              </button>
                              : <button type="button" className="outline-button" disabled={phase !== 'idle'} onClick={chat.play}>
                                <Volume2 aria-hidden="true" />{t(chat.audioReady ? 'replay' : 'play')}
                              </button>}
                            {(playing || preparing) && <span role="status">
                              {preparing ? <LoaderCircle className="spinner" aria-hidden="true" /> : <Volume2 aria-hidden="true" />}
                              {t(phase)}
                            </span>}
                          </div>
                        )}
                      </div>
                      <SchemeInformation reply={message} t={t} language={language} apiUrl={apiUrl}
                        progress={checklistState.progress} onToggle={toggleDocument}
                        onPrint={() => print(turn.id)} printActive={printId === turn.id} />
                    </article>
                  )
                })}
              </section>
            )}
            {chat.transcript && <TranscriptReview chat={chat} t={t} />}
            {(showText || active) && <TextComposer chat={chat} t={t} input={input} />}
            <section className="suggestions" aria-labelledby="suggestions-heading">
              <h2 id="suggestions-heading">{t('suggestions')}</h2>
              <div className="suggestion-grid">
                {suggestions.map(({ label, message, Icon }) => (
                  <button className="suggestion" type="button" key={label} disabled={!idleForInput}
                    onClick={() => void chat.submit(t(message))}>
                    <span className="suggestion-icon"><Icon aria-hidden="true" /></span>
                    <span>{t(label)}</span><ArrowRight aria-hidden="true" className="suggestion-arrow" />
                  </button>
                ))}
              </div>
            </section>
          </div>
        </div>
      </main>
      <footer className="site-footer">
        <ShieldCheck aria-hidden="true" /><p>{t('preliminary')}</p>
      </footer>
    </>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
