import { useState } from 'react'
import { CalendarCheck, ChevronDown, CircleAlert, CircleCheck, CircleHelp, CircleMinus, ExternalLink, FileCheck, Printer } from 'lucide-react'
import type { UiAction, Assessment, Benefit, Criterion, ChatReply, Checklist, Evidence, Language, Portal, SchemeCard, SchemeDetails, Source } from './contracts'
import { assessmentLabel, fieldLabel, locales, type Translate } from './language'

export type ChecklistProgress = Record<string, boolean>

export function documentKey(scheme: string, group: 'required' | 'suggested', name: string, guidance: string) {
  return JSON.stringify([scheme, group, name, guidance])
}

function Expand({ label, children, context }: { label: string; context?: string; children: React.ReactNode }) {
  return (
    <details className="evidence-details">
      <summary aria-label={context ? label + " · " + context : undefined}>{label}<ChevronDown aria-hidden="true" /></summary>
      <div className="details-content">{children}</div>
    </details>
  )
}

export function EvidenceList({ items }: { items: Evidence[] }) {
  if (!items.length) return null
  return <ul className="evidence-list" lang="en">{items.map(({ text }, index) => <li key={index}>{text}</li>)}</ul>
}

function Sources({ sources, t }: { sources: Source[]; t: Translate }) {
  if (!sources.length) return null
  return (
    <Expand label={t('official')}>
      <ul className="link-list" lang="en">
        {sources.map((source) => <li key={source.id}>
          <a href={source.url} target="_blank" rel="noreferrer">{source.title}<ExternalLink aria-hidden="true" /></a>
        </li>)}
      </ul>
    </Expand>
  )
}

export function Portals({ portals, t }: { portals: Portal[]; t: Translate }) {
  if (!portals.length) return null
  return (
    <div className="evidence-group">
      <h4>{t('officialLinks')}</h4>
      <ul className="link-list">
        {portals.map((portal) => <li key={portal.url}>
          <a href={portal.url} target="_blank" rel="noreferrer" lang="en">{portal.text}<ExternalLink aria-hidden="true" /></a>
          {!portal.live_access_verified && <div className="muted">{t('portalUnverified')}</div>}
        </li>)}
      </ul>
    </div>
  )
}

function Benefits({ benefits, language, t }: { benefits: Benefit[]; language: Language; t: Translate }) {
  if (!benefits.length) return null
  const currency = new Intl.NumberFormat(locales[language], { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
  return (
    <div className="evidence-group">
      <h4>{t('benefits')}</h4>
      <ul className="benefits-list">
        {benefits.map((item, index) => <li key={index}>
          <strong>{currency.format(item.monthly_inr)}</strong><span lang="en">{item.text}</span>
        </li>)}
      </ul>
    </div>
  )
}

export function Steps({ steps, t }: { steps: Evidence[]; t: Translate }) {
  if (!steps.length) return null
  return (
    <div className="evidence-group">
      <h4>{t('applySteps')}</h4>
      <ol className="evidence-list" lang="en">{steps.map(({ text }, index) => <li key={index}>{text}</li>)}</ol>
    </div>
  )
}

const statusIcon = {
  potentially_eligible: CircleCheck,
  criteria_not_met: CircleMinus,
  insufficient_information: CircleHelp,
  requires_manual_verification: CircleAlert,
  outside_supported_scope: CircleMinus,
}

const outcomeGroups = [
  ['manual_verification_required', 'verifyAtOffice'],
  ['not_satisfied', 'unmet'],
  ['information_required', 'missing'],
  ['satisfied', 'matched'],
  ['not_applicable', 'unusedRoutes'],
] as const

function RuleList({ items, sources, language, t }: {
  items: Criterion[]; sources: Source[]; language: Language; t: Translate
}) {
  // Several alternatives can need the same answer. Ask once and keep all evidence accessible.
  const groups = new Map<string, Criterion[]>()
  for (const item of items) {
    const label = item.status === 'information_required' || item.status === 'not_applicable'
      ? fieldLabel(item.field, language) : item.explanation[language]
    groups.set(label, [...(groups.get(label) ?? []), item])
  }
  return <ul className="rule-list">{[...groups].map(([label, rules]) =>
    <li key={label}>
      <details>
        <summary><span>{label}</span><ChevronDown aria-hidden="true" /></summary>
        {rules.some((rule) => rule.route) && <p className="muted">{t('routeNote')}</p>}
        {rules.map((rule) => <div className="rule-evidence" key={rule.id}>
          <p lang="en">{rule.text}</p>
          <ul className="link-list" aria-label={t('ruleSources')}>
            {sources.filter((source) => rule.source_ids.includes(source.id)).map((source) =>
              <li key={source.id}><a lang="en" href={source.url} target="_blank" rel="noreferrer">
                {source.title}<ExternalLink aria-hidden="true" />
              </a></li>)}
          </ul>
        </div>)}
      </details>
    </li>)}</ul>
}

function ExplainedResult({ assessment, t, language, compact = false }: { compact?: boolean; assessment: Assessment; t: Translate; language: Language }) {
  const next = {
    potentially_eligible: t('nextDocuments'), requires_manual_verification: t('nextReview'),
    criteria_not_met: t('nextCorrect'), outside_supported_scope: t('nextState'),
    insufficient_information: [t('nextFact'), assessment.missing_information[0] &&
      fieldLabel(assessment.missing_information[0], language)].filter(Boolean).join(' — '),
  }
  const groups = <>
      {outcomeGroups.map(([status, heading]) => {
        const items = assessment.criteria?.filter((item) => item.status === status)
        if (!items?.length) return null
        const list = <RuleList items={items} sources={assessment.sources ?? []} language={language} t={t} />
        return status === 'not_applicable'
          ? <Expand label={t(heading)} key={status}>{list}</Expand>
          : <section className="rule-group" key={status} data-outcome={status}><h4>{t(heading)}</h4>{list}</section>
      })}
      {!!assessment.related_schemes.length && <><h4>{t('coordination')}</h4><EvidenceList items={assessment.related_schemes} /></>}
      <p className="muted" lang="en">{assessment.disclaimer}</p>
  </>
  return <>
    <div className="next-action"><strong>{t('nextAction')}</strong><p>{next[assessment.status]}</p></div>
    <p className="muted decision-note">{t('officialDecision')}</p>
    {compact ? groups : <Expand label={t('whyResult')}>{groups}</Expand>}
  </>
}

function Eligibility({ assessment, t, language, expanded, refined }: {
  assessment: Assessment; t: Translate; language: Language; expanded?: boolean; refined?: boolean
}) {
  const Icon = statusIcon[assessment.status]
  return (
    <div className="assessment">
      <h4>{t('assessment')}</h4>
      <p className="eligibility-status" data-status={assessment.status}><Icon aria-hidden="true" />{assessmentLabel(assessment.status, language)}</p>
      {assessment.criteria?.length ? <ExplainedResult compact={expanded} {...{ assessment, t, language }} /> : <>
        {refined && <p className="muted decision-note">{t('officialDecision')}</p>}
        {assessment.missing_information.length > 0 && <>
          <h4>{t('missing')}</h4>
          <ul className="evidence-list">{assessment.missing_information.map((field) => <li key={field}>{fieldLabel(field, language)}</li>)}</ul>
        </>}
        <Expand label={t('criteria')}>
          <ul className="evidence-list" lang="en">{assessment.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
          {assessment.matched_criteria.length > 0 && <><h4>{t('matched')}</h4><EvidenceList items={assessment.matched_criteria} /></>}
          {assessment.unmet_criteria.length > 0 && <><h4>{t('unmet')}</h4><EvidenceList items={assessment.unmet_criteria} /></>}
          {assessment.related_schemes.length > 0 && <><h4>{t('coordination')}</h4><EvidenceList items={assessment.related_schemes} /></>}
          <p className="muted" lang="en">{assessment.disclaimer}</p>
        </Expand>
      </>}
    </div>
  )
}

function Scheme({ card, reply, t, language, apiUrl, onChoose, action, refined }: {
  onChoose?: (message: string) => void
  card: SchemeCard; reply: ChatReply; t: Translate; language: Language; apiUrl?: string; action?: UiAction; refined?: boolean
}) {
  const [details, setDetails] = useState<SchemeDetails | 'loading' | 'failed'>()
  const multiple = reply.scheme_cards.length > 1
  const assessment = reply.eligibility?.scheme_id === card.id ? reply.eligibility
    : reply.candidate_assessments?.find((result) => result.scheme_id === card.id)
  const StatusIcon = assessment && statusIcon[assessment.status]
  const count = new Intl.DateTimeFormat(locales[language], { dateStyle: 'medium', timeZone: 'UTC' })
  const fetched = details && typeof details !== 'string' ? details : undefined

  async function loadDetails() {
    if (!apiUrl || fetched || details === 'loading') return
    setDetails('loading')
    try {
      const response = await fetch(apiUrl + '/api/schemes/' + encodeURIComponent(card.id), {
        cache: 'no-store', signal: AbortSignal.timeout?.(10000),
      })
      if (!response.ok) throw new Error('Scheme details unavailable')
      setDetails(await response.json() as SchemeDetails)
    } catch {
      setDetails('failed')
    }
  }

  const benefits = !multiple && reply.benefits.length ? reply.benefits : fetched?.benefits ?? []
  const steps = !multiple && reply.application_steps.length ? reply.application_steps : fetched?.application_steps ?? []
  return (
    <article className="scheme-card" data-selected={refined && reply.active_scheme_id === card.id ? true : undefined}>
      <h3 lang={reply.language}>{card.name}</h3>
      {refined && reply.active_scheme_id === card.id && <p className="scheme-selection">{t('selectedScheme')}</p>}
      {assessment && !multiple && <Eligibility assessment={assessment} language={language} t={t} refined={refined} expanded={!refined && action?.type === 'open_assessment'} />}
      {assessment && multiple && <p className="eligibility-status" data-status={assessment.status}>
        {refined && StatusIcon && <StatusIcon aria-hidden="true" />}
        {assessmentLabel(assessment.status, language)}
      </p>}
      {assessment?.criteria?.length && multiple ? <Expand label={t('whyResult')} context={card.name}>
        <ExplainedResult compact {...{ assessment, t, language }} />
      </Expand> : null}
      {multiple && assessment && onChoose && <button type="button" className="quiet-button"
        aria-label={t('chooseCandidate') + ' ' + card.name}
        onClick={() => onChoose(t('chooseCandidate') + ' ' + card.name)}>{t('chooseCandidate')}</button>}
      {benefits.length > 0 && !multiple && reply.benefits.length > 0 && <Benefits benefits={benefits} language={language} t={t} />}
      {steps.length > 0 && !multiple && reply.application_steps.length > 0 && <Steps steps={steps} t={t} />}
      <details className="evidence-details" onToggle={(event) => { if (event.currentTarget.open && !details) void loadDetails() }}>
        <summary>{t('details')}<ChevronDown aria-hidden="true" /></summary>
        <div className="details-content">
          <p lang="en">{card.description}</p>
          {assessment && multiple && !assessment.criteria?.length && <Eligibility assessment={assessment} language={language} t={t} />}
          <h4>{t('criteria')}</h4>
          <EvidenceList items={card.eligibility_criteria} />
          {(multiple || !reply.benefits.length) && <Benefits benefits={benefits} language={language} t={t} />}
          {(multiple || !reply.application_steps.length) && <Steps steps={steps} t={t} />}
          {card.limitations.length > 0 && <><h4>{t('notes')}</h4><EvidenceList items={card.limitations} /></>}
          {!assessment?.related_schemes.length && !!fetched?.related_schemes.length &&
            <><h4>{t('coordination')}</h4><EvidenceList items={fetched.related_schemes} /></>}
          <Portals portals={fetched?.portals ?? []} t={t} />
          <Sources sources={fetched?.sources ?? []} t={t} />
          {details === 'loading' && <p role="status">{t('loadingDetails')}</p>}
          {details === 'failed' && <p role="status">{t('detailsError')}{' '}
            <button className="quiet-button" type="button" onClick={() => void loadDetails()}>{t('retry')}</button>
          </p>}
          <p className="verification"><CalendarCheck aria-hidden="true" />{t('verification')} <time dateTime={card.verified_on}>
            {count.format(new Date(card.verified_on))}
          </time></p>
        </div>
      </details>
    </article>
  )
}

function DocumentChecklist({ checklist, name, nameLanguage, progress, onToggle, onPrint, printActive, t, language }: {
  checklist: Checklist; name: string; nameLanguage: Language; progress: ChecklistProgress;
  onToggle: (key: string) => void; onPrint: () => void; printActive: boolean; t: Translate; language: Language
}) {
  const required = checklist.required_documents
  const completed = required.filter((item) => progress[documentKey(checklist.scheme_id, 'required', item.name, item.guidance)]).length
  const number = new Intl.NumberFormat(locales[language])
  return (
    <details className="checklist" data-print-active={printActive ? '' : undefined} open>
      <summary>
        <h3><FileCheck aria-hidden="true" />{t('checklist')}</h3>
        <ChevronDown aria-hidden="true" className="checklist-arrow" />
      </summary>
      <div className="checklist-header">
        <p lang={nameLanguage}>{name}</p>
        <button type="button" className="outline-button print-button" onClick={onPrint}><Printer aria-hidden="true" />{t('print')}</button>
      </div>
      {required.length > 0 && (
        <div className="checklist-progress">
          <p role="status">{t('ready')} <strong>{number.format(completed)} / {number.format(required.length)}</strong></p>
          <progress max={required.length} value={completed} aria-label={t('ready')} />
        </div>
      )}
      {(['required', 'suggested'] as const).map((group) => {
        const documents = checklist[group === 'required' ? 'required_documents' : 'suggested_documents']
        return documents.length > 0 && (
          <div className="evidence-group" key={group}>
            <h4>{t(group)}</h4>
            <ul className="document-list">
              {documents.map((item) => {
                const key = documentKey(checklist.scheme_id, group, item.name, item.guidance)
                return (
                  <li key={key}>
                    <label>
                      <input type="checkbox" checked={Boolean(progress[key])} onChange={() => onToggle(key)} />
                      <span className="print-checkbox" aria-hidden="true">{progress[key] ? '☑' : '☐'}</span>
                      <span lang="en"><strong>{item.name}</strong><span>{item.guidance}</span></span>
                    </label>
                  </li>
                )
              })}
            </ul>
          </div>
        )
      })}
      <Steps steps={checklist.application_steps} t={t} />
      <Portals portals={checklist.portals} t={t} />
      {checklist.limitations.length > 0 && <><h4>{t('notes')}</h4><EvidenceList items={checklist.limitations} /></>}
      <p className="muted" lang="en">{checklist.disclaimer}</p>
      <Sources sources={checklist.sources} t={t} />
    </details>
  )
}

export function SchemeInformation({ reply, t, language, apiUrl, progress, onToggle, onPrint, printActive, onChoose, action, compact = false, refined }: {
  onChoose?: (message: string) => void
  reply: ChatReply; t: Translate; language: Language; apiUrl?: string; progress: ChecklistProgress;
  onToggle: (key: string) => void; onPrint: () => void; printActive: boolean; compact?: boolean; action?: UiAction; refined?: boolean
}) {
  if (action?.type === 'open_applicant_summary') return <section className="scheme-information"
    data-action-target tabIndex={-1} aria-label={t('applicantSummary')}>
    <h3>{t('applicantSummary')}</h3>
    <ul className="evidence-list">{action.confirmed_fields.map((field) => <li key={field}>{fieldLabel(field, language)}</li>)}</ul>
  </section>
  const { checklist } = reply
  if (!reply.scheme_cards.length && !reply.sources.length) return null
  const schemeName = reply.scheme_cards.find((card) => card.id === checklist?.scheme_id)?.name ?? ''
  const content = (
    <div className="scheme-information" data-action-target={action ? true : undefined} tabIndex={action ? -1 : undefined}>
      {language !== 'en' && <p className="evidence-note">{t('evidenceEnglish')}</p>}
      <Sources sources={reply.sources} t={t} />
      {checklist && <DocumentChecklist checklist={checklist} name={schemeName} nameLanguage={reply.language}
        {...{ t, language, progress, onToggle, onPrint, printActive }} />}
      {reply.scheme_cards.length > 0 && (
        <section className="scheme-list" aria-label={t('schemes')}>
          {reply.scheme_cards.map((card) => <Scheme key={card.id} {...{ card, reply, t, language, apiUrl, onChoose, action, refined }} />)}
        </section>
      )}
    </div>
  )
  return compact ? <details className="evidence-details older-evidence">
    <summary>{t('showEvidence')}<ChevronDown aria-hidden="true" /></summary>
    {content}
  </details> : content
}
