import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { ArrowLeft, Printer, X } from 'lucide-react'
import type { ApplicantField, CitizenReport, Language } from './contracts'
import { assessmentLabel, fieldLabel, locales, translator, type Translate } from './language'
import { documentKey, EvidenceList, Portals, Steps, type ChecklistProgress } from './scheme-information'

type ReportResult = CitizenReport | 'select' | 'unavailable' | undefined
type FetchReport = (signal: AbortSignal) => Promise<ReportResult>
const outcomes = [
  ['satisfied', 'matched'], ['not_satisfied', 'unmet'],
  ['information_required', 'missing'], ['manual_verification_required', 'verifyAtOffice'],
] as const

function sameReport(before: CitizenReport, after: CitizenReport) {
  return JSON.stringify({ ...before, generated_at: '' }) === JSON.stringify({ ...after, generated_at: '' })
}

function ReportDocument({ report, progress, language, t }: {
  report: CitizenReport; progress: ChecklistProgress; language: Language; t: Translate
}) {
  const { assessment, checklist, applicant_progress: applicant } = report
  const date = new Intl.DateTimeFormat(locales[language], { dateStyle: 'long', timeZone: 'Asia/Kolkata' })
  const numbers = new Intl.NumberFormat(locales[language])
  const values: Partial<Record<ApplicantField, number | boolean | null>> = {
    age: report.age, maharashtra_residency_years: report.maharashtra_residency_years,
    is_bpl: report.is_bpl, has_other_monthly_government_benefit: report.has_other_monthly_government_benefit,
  }

  return <>
    <p className="report-date">{t('reportDate')} <time dateTime={report.generated_at}>{date.format(new Date(report.generated_at))}</time></p>
    <section className="report-status" aria-label={t('selectedScheme')}>
      <h2>{applicant.scheme?.name}</h2>
      <strong>{assessmentLabel(assessment.status, language)}</strong>
    </section>
    <p className="report-disclaimer">{t('reportDisclaimer')}</p>
    <section>
      <h2>{t('reportConfirmed')}</h2>
      {applicant.confirmed_fields.length ? <dl className="report-facts">
        {applicant.confirmed_fields.map((field) => {
          const value = values[field]
          return <div key={field}><dt>{fieldLabel(field, language)}</dt><dd>
            {typeof value === 'number' ? numbers.format(value) :
              typeof value === 'boolean' ? t(value ? 'reportYes' : 'reportNo') : t('reportConfirmedValue')}
          </dd></div>
        })}
      </dl> : <p>{t('reportNoFacts')}</p>}
    </section>
    {outcomes.map(([status, title]) => {
      const rules = assessment.criteria?.filter((rule) => rule.status === status) ?? []
      if (!rules.length && (status !== 'information_required' || !applicant.missing_fields.length)) return null
      return <section key={status}>
        <h2>{t(title)}</h2>
        {status === 'information_required' && <ul className="evidence-list">
          {applicant.missing_fields.map((field) => <li key={field}>{fieldLabel(field, language)}</li>)}
        </ul>}
        {rules.length > 0 && <ul className="evidence-list report-rules">{rules.map((rule) => <li key={rule.id}>
          {rule.explanation[language]} <span lang="en">{rule.text}</span>
        </li>)}</ul>}
      </section>
    })}
    {(['required', 'suggested'] as const).map((group) => {
      const documents = group === 'required' ? checklist.required_documents : checklist.suggested_documents
      if (!documents.length) return null
      return <section key={group}>
        <h2>{t(group === 'required' ? 'reportRequired' : 'suggested')}</h2>
        <ul className="evidence-list">{documents.map(({ name, guidance }) => {
          const key = documentKey(checklist.scheme_id, group, name, guidance)
          return <li key={key}><strong lang="en">{name}</strong>{progress[key] && <> · {t('reportDocumentReady')}</>}
            <div lang="en">{guidance}</div>
          </li>
        })}</ul>
      </section>
    })}
    <section className="report-application">
      <Steps steps={checklist.application_steps} t={t} />
      <Portals portals={checklist.portals} t={t} />
    </section>
    <section>
      <h2>{t('notes')}</h2>
      <EvidenceList items={[...checklist.limitations, ...assessment.related_schemes]} />
      <p lang="en">{checklist.disclaimer}</p>
    </section>
    <section>
      <h2>{t('official')}</h2>
      <p>{t('verification')} <time dateTime={report.verified_on}>{date.format(new Date(report.verified_on))}</time></p>
      <ul className="evidence-list report-sources" lang="en">{report.sources.map((source) =>
        <li key={source.id}><a href={source.url} target="_blank" rel="noreferrer">{source.title}</a></li>)}</ul>
    </section>
  </>
}

export function ReportPreview({ language, reportLanguage, t, progress, fetchReport, checkExpiry, onClose }: {
  language: Language; reportLanguage: Language; t: Translate; progress: ChecklistProgress; fetchReport: FetchReport
  checkExpiry: () => boolean; onClose: () => void
}) {
  const [load] = useState(() => fetchReport)
  const [report, setReport] = useState<ReportResult>()
  const [confirming, setConfirming] = useState(false)
  const [changed, setChanged] = useState(false)
  const [busy, setBusy] = useState(false)
  const [printing, setPrinting] = useState(false)
  const heading = useRef<HTMLHeadingElement>(null)
  const printButton = useRef<HTMLButtonElement>(null)
  const confirmButton = useRef<HTMLButtonElement>(null)
  const printRequest = useRef<AbortController>(null)

  useEffect(() => {
    const preview = new AbortController()
    heading.current?.focus()
    window.scrollTo(0, 0)
    void load(preview.signal).then((result) => {
      if (!preview.signal.aborted) setReport(result)
    })
    const afterPrint = () => setPrinting(false)
    window.addEventListener('afterprint', afterPrint)
    return () => {
      preview.abort()
      printRequest.current?.abort()
      window.removeEventListener('afterprint', afterPrint)
    }
  }, [load])

  useEffect(() => {
    if (confirming) confirmButton.current?.focus()
  }, [confirming])

  function cancelPrint() {
    setConfirming(false)
    requestAnimationFrame(() => printButton.current?.focus())
  }

  async function print() {
    if (!report || typeof report === 'string' || printRequest.current || checkExpiry()) return
    const request = new AbortController()
    printRequest.current = request
    setBusy(true)
    const current = await fetchReport(request.signal)
    if (request.signal.aborted || !current || checkExpiry()) return
    printRequest.current = null
    setBusy(false)
    cancelPrint()
    if (typeof current === 'string' || !sameReport(report, current)) {
      setChanged(typeof current !== 'string')
      setReport(current)
      return
    }
    flushSync(() => setPrinting(true))
    window.print()
  }

  const documentLanguage = typeof report === 'object' ? report.language ?? reportLanguage : reportLanguage
  const reportText = translator(documentLanguage)

  return <main className="report-page" data-print-authorized={printing ? '' : undefined} lang={language}>
    <div className="report-toolbar">
      <button type="button" className="outline-button" onClick={onClose}><ArrowLeft aria-hidden="true" />{t('reportReturn')}</button>
      <button type="button" className="outline-button report-close" aria-label={t('reportClose')} onClick={onClose}><X aria-hidden="true" /></button>
    </div>
    <article className="report-sheet" aria-labelledby="report-heading" lang={documentLanguage}>
      <header className="report-header">
        <p lang="en">NagrikSaathi</p>
        <h1 id="report-heading" ref={heading} tabIndex={-1}>{reportText('reportTitle')}</h1>
      </header>
      {typeof report === 'object' ? <ReportDocument report={report} progress={progress} language={documentLanguage} t={reportText} /> :
        <p role="status">{reportText(report === 'select' ? 'reportSelect' : report === 'unavailable' ? 'reportUnavailable' : 'connecting')}</p>}
    </article>
    {typeof report === 'object' && <div className="report-toolbar report-export">
      {changed && <p role="status">{t('reportChanged')}</p>}
      {confirming ? <div>
        <p id="report-confirm-prompt">{t('reportPrintPrompt')}</p>
        <div className="report-buttons">
          <button type="button" className="primary-button" ref={confirmButton} disabled={busy}
            aria-describedby="report-confirm-prompt" onClick={() => void print()}>{t('reportConfirmPrint')}</button>
          <button type="button" className="outline-button" disabled={busy} onClick={cancelPrint}>{t('cancel')}</button>
        </div>
      </div> : <button type="button" className="primary-button" ref={printButton}
        onClick={() => setConfirming(true)}><Printer aria-hidden="true" />{t('reportPrint')}</button>}
    </div>}
  </main>
}
