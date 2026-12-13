import { BookOpen, Check, ChevronDown, ClipboardCheck, Compass, ListChecks, UserRoundCheck } from 'lucide-react'
import type { ApplicantProgress, Language } from './contracts'
import { fieldLabel, type CopyKey, type Translate } from './language'

const actions = [
  { label: 'recommendationAction', command: 'recommendationCommand', Icon: Compass },
  { label: 'assessment', command: 'eligibilityCommand', Icon: ClipboardCheck },
  { label: 'docs', command: 'documentsCommand', Icon: ListChecks },
  { label: 'apply', command: 'applyCommand', Icon: BookOpen },
  { label: 'applicantSummary', command: 'applicantCommand', Icon: UserRoundCheck },
] satisfies { label: CopyKey; command: CopyKey; Icon: typeof Compass }[]

export function VoiceOverview({ progress, language, t, disabled, onAction }: {
  progress: ApplicantProgress; language: Language; t: Translate; disabled: boolean; onAction: (message: string) => void
}) {
  return <div className="voice-overview">
    {(progress.confirmed_fields.length > 0 || progress.missing_fields.length > 0) && (
      <details className="evidence-details applicant-progress">
        <summary><span>{t('progressTitle')}</span><ChevronDown aria-hidden="true" /></summary>
        <div className="details-content">
          {progress.confirmed_fields.length > 0 && <section>
            <h3>{t('progressConfirmed')}</h3>
            <ul>{progress.confirmed_fields.map((field) => <li key={field}><Check aria-hidden="true" />{fieldLabel(field, language)}</li>)}</ul>
          </section>}
          {progress.missing_fields.length > 0 && <section>
            <h3>{t('progressNeeded')}</h3>
            <ul>{progress.missing_fields.map((field) => <li key={field}>{fieldLabel(field, language)}</li>)}</ul>
          </section>}
        </div>
      </details>
    )}
    <section className="quick-actions" aria-labelledby="quick-actions-title">
      <h2 id="quick-actions-title">{t('quickActions')}</h2>
      <div className="quick-action-grid">
        {actions.map(({ label, command, Icon }) => <button key={command} type="button" disabled={disabled}
          onClick={() => onAction(t(command))}><Icon aria-hidden="true" /><span>{t(label)}</span></button>)}
      </div>
    </section>
  </div>
}
