/**
 * D3-P3 · ProvenanceBadge 组件测试。
 *
 * 反虚假完成铁律：seed_estimated 必须与 official_release 视觉可区分（不同 data 属性 +
 * 不同色系 class），否则前端等于给未核验数据套官方背书。
 */
import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { IntlProvider } from 'react-intl';
import { ProvenanceBadge } from './ProvenanceBadge';
import zhCN from '@/i18n/messages/zh-CN.json';
import enUS from '@/i18n/messages/en-US.json';

function renderBadge(props: Parameters<typeof ProvenanceBadge>[0], locale: 'zh' | 'en' = 'zh') {
  const messages = locale === 'zh' ? zhCN : enUS;
  return render(
    <IntlProvider locale={locale === 'zh' ? 'zh-CN' : 'en-US'} messages={messages}>
      <ProvenanceBadge {...props} />
    </IntlProvider>,
  );
}

const official = {
  evidence_level: 'official_release' as const,
  publisher: '软科',
  source_url: 'https://www.shanghairanking.cn/institution/chinese-university-rankings',
  fetched_at: '2026-10-15T10:00:00+08:00',
  verified_by: 'fetch_bcsr_rankings.py',
  note: '',
};

const derived = { ...official, evidence_level: 'official_derived' as const };

const estimated = {
  evidence_level: 'seed_estimated' as const,
  publisher: null,
  source_url: null,
  fetched_at: null,
  verified_by: null,
  note: '未对外公开发布，网络整理版本，仅供参考，不作为录取依据',
};

describe('ProvenanceBadge', () => {
  it('renders official_release label with emerald styling', () => {
    renderBadge({ provenance: official });
    const badge = screen.getByTestId('provenance-badge');
    expect(badge).toHaveAttribute('data-evidence-level', 'official_release');
    expect(badge.textContent).toBe('官方发布');
    expect(badge.className).toContain('emerald');
  });

  it('renders official_derived with blue styling (visually distinct from official_release)', () => {
    renderBadge({ provenance: derived });
    const badge = screen.getByTestId('provenance-badge');
    expect(badge).toHaveAttribute('data-evidence-level', 'official_derived');
    expect(badge.textContent).toBe('官方推导');
    expect(badge.className).toContain('blue');
  });

  it('renders seed_estimated with amber warning styling', () => {
    renderBadge({ provenance: estimated });
    const badge = screen.getByTestId('provenance-badge');
    expect(badge).toHaveAttribute('data-evidence-level', 'seed_estimated');
    expect(badge.textContent).toBe('估算数据');
    expect(badge.className).toContain('amber');
  });

  it('shows note inline when showNote is set', () => {
    renderBadge({ provenance: estimated, showNote: true });
    expect(screen.getByText(estimated.note)).toBeInTheDocument();
  });

  it('hides note by default', () => {
    renderBadge({ provenance: estimated });
    expect(screen.queryByText(estimated.note)).not.toBeInTheDocument();
  });

  it('shows tooltip detail with publisher and fetched date on hover', async () => {
    const user = userEvent.setup();
    renderBadge({ provenance: official });
    await user.hover(screen.getByTestId('provenance-badge'));
    expect(await screen.findByText(/发布方：软科/)).toBeInTheDocument();
    expect(screen.getByText(/采集日期：2026-10-15/)).toBeInTheDocument();
  });

  it('renders unknown-source fallback when provenance is null', () => {
    renderBadge({ provenance: null });
    expect(screen.getByText('来源未知')).toBeInTheDocument();
    expect(screen.queryByTestId('provenance-badge')).not.toBeInTheDocument();
  });

  it('renders English labels under en-US locale', () => {
    renderBadge({ provenance: estimated }, 'en');
    expect(screen.getByTestId('provenance-badge').textContent).toBe('Estimated');
  });
});
