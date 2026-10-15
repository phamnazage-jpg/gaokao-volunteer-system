/**
 * D3-P3 · 数据来源徽标（三级证据分级）。
 *
 * evidence_level → 视觉分级：
 * - official_release  官方发布（软科/教育部等）→ 绿色实心徽标
 * - official_derived  官方数据推导            → 蓝色徽标
 * - seed_estimated    未核验估算              → 琥珀色警示徽标 + 免责 note 必显
 *
 * 反虚假完成铁律：seed_estimated 必须视觉可区分，不能与官方数据同色同权重，
 * 否则前端展示等于给未核验数据套上官方背书。
 */
import { FormattedMessage, useIntl } from 'react-intl';
import { Tooltip } from './Tooltip';
import type { DataProvenance } from '@/hooks/useDataQuery';

type EvidenceLevel = DataProvenance['evidence_level'];

const LEVEL_STYLES: Record<EvidenceLevel, { chip: string; dot: string; text: string }> = {
  official_release: {
    chip: 'border-emerald-200 bg-emerald-50 dark:border-emerald-500/30 dark:bg-emerald-500/10',
    dot: 'bg-emerald-500',
    text: 'text-emerald-700 dark:text-emerald-300',
  },
  official_derived: {
    chip: 'border-blue-200 bg-blue-50 dark:border-blue-500/30 dark:bg-blue-500/10',
    dot: 'bg-blue-500',
    text: 'text-blue-700 dark:text-blue-300',
  },
  seed_estimated: {
    chip: 'border-amber-200 bg-amber-50 dark:border-amber-500/30 dark:bg-amber-500/10',
    dot: 'bg-amber-500',
    text: 'text-amber-700 dark:text-amber-300',
  },
};

const LEVEL_LABEL_KEYS: Record<EvidenceLevel, string> = {
  official_release: 'provenance.level.officialRelease',
  official_derived: 'provenance.level.officialDerived',
  seed_estimated: 'provenance.level.seedEstimated',
};

export interface ProvenanceBadgeProps {
  provenance: DataProvenance | null | undefined;
  /** 是否在徽标下方展开完整 note（seed_estimated 默认展开） */
  showNote?: boolean;
  className?: string;
}

export function ProvenanceBadge({ provenance, showNote = false, className = '' }: ProvenanceBadgeProps) {
  const intl = useIntl();

  if (!provenance?.evidence_level) {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400 ${className}`}
      >
        <span className="h-1.5 w-1.5 rounded-full bg-slate-400" aria-hidden="true" />
        <FormattedMessage id="provenance.level.unknown" />
      </span>
    );
  }

  const level = provenance.evidence_level;
  const style = LEVEL_STYLES[level];
  const detail = [
    provenance.publisher ? intl.formatMessage({ id: 'provenance.detail.publisher' }, { value: provenance.publisher }) : null,
    provenance.fetched_at ? intl.formatMessage({ id: 'provenance.detail.fetchedAt' }, { value: provenance.fetched_at.slice(0, 10) }) : null,
    provenance.note ? intl.formatMessage({ id: 'provenance.detail.note' }, { value: provenance.note }) : null,
  ]
    .filter(Boolean)
    .join('\n');

  const badge = (
    <span
      data-testid="provenance-badge"
      data-evidence-level={level}
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.chip} ${style.text} ${className}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} aria-hidden="true" />
      <FormattedMessage id={LEVEL_LABEL_KEYS[level]} />
    </span>
  );

  return (
    <span className="inline-flex flex-col gap-1">
      {detail ? (
        <Tooltip label={detail}>
          {badge}
        </Tooltip>
      ) : (
        badge
      )}
      {showNote && provenance.note && (
        <span className="text-xs leading-5 text-slate-500 dark:text-slate-400">{provenance.note}</span>
      )}
    </span>
  );
}
