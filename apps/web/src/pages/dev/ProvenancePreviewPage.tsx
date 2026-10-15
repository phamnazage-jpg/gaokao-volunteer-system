/**
 * Dev-only 证据徽标隔离预览页（/__preview/provenance）。
 *
 * 用途：在真实浏览器中渲染 ProvenanceBadge 的三级证据分级，产出视觉验收证据，
 * 绕过 admin 鉴权（不进入任何生产路由）。
 *
 * 安全：仅在 import.meta.env.DEV 时挂载路由（见 router.tsx），生产构建不包含。
 */
import { useEffect, useState } from 'react';
import { ProvenanceBadge } from '@/components/shared/ProvenanceBadge';
import { formatRatePercent } from '@/lib/format';

interface DataProvenance {
  evidence_level: 'official_release' | 'official_derived' | 'seed_estimated' | string;
  publisher?: string | null;
  source_url?: string | null;
  fetched_at?: string | null;
  verified_by?: string | null;
  note?: string | null;
}

const FIXTURES: Array<{ title: string; provenance: DataProvenance }> = [
  {
    title: 'official_release · 软科 BCSR 学科排名',
    provenance: {
      evidence_level: 'official_release',
      publisher: '上海软科教育信息咨询有限公司（软科）',
      source_url: 'https://www.shanghairanking.cn/rankings/bcsr/2024/0805',
      fetched_at: '2026-10-15T10:00:00+08:00',
      verified_by: 'agent:fetch_bcsr_rankings',
      note: '',
    },
  },
  {
    title: 'official_derived · 官方派生（分数线/位次）',
    provenance: {
      evidence_level: 'official_derived',
      publisher: '各省教育考试院',
      source_url: 'https://www.gaokao.cn/',
      fetched_at: '2026-10-14T10:00:00+08:00',
      verified_by: 'agent:import_scores',
      note: '由官方公布的一分一段表派生。',
    },
  },
  {
    title: 'seed_estimated · 麦可思就业估算',
    provenance: {
      evidence_level: 'seed_estimated',
      publisher: '麦可思',
      source_url: null,
      fetched_at: null,
      verified_by: null,
      note: '估算数据：基于公开报道与行业信息整理，非官方发布；仅供参考，不作为录取或就业决策依据。',
    },
  },
];

export function ProvenancePreviewPage() {
  const [live, setLive] = useState<DataProvenance | null>(null);
  const [liveState, setLiveState] = useState<string>('loading');
  const [emp, setEmp] = useState<{
    metrics: { employment_rate: number | null; avg_salary: number | null };
    provenance: DataProvenance | null;
    official: {
      employment_satisfaction: { weighted_avg?: number | null; sample_count?: number | null } | null;
      occupation_directions: Array<{ name: string; ratio?: string | null }>;
      entrepreneurship_industries: string[];
      postgraduate_majors: Array<{ name?: string | null }>;
      school_count: number;
      provenance: DataProvenance | null;
    } | null;
  } | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch('/api/data-query/majors/080901/rankings?year=2024')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((d) => {
        if (!cancelled) {
          setLive((d.provenance as DataProvenance) ?? null);
          setLiveState('ok');
        }
      })
      .catch(() => {
        if (!cancelled) setLiveState('error');
      });
    fetch('/api/data-query/majors/080901/employment?year=2024')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((d) => {
        if (!cancelled) setEmp(d);
      })
      .catch(() => {
        if (!cancelled) setEmp(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div style={{ maxWidth: 720, margin: '40px auto', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <h1 style={{ fontSize: 20, fontWeight: 700 }}>证据分级徽标预览（dev-only）</h1>
      {FIXTURES.map((f) => (
        <section
          key={f.provenance.evidence_level}
          data-testid={`preview-${f.provenance.evidence_level}`}
          style={{ border: '1px solid #e2e8f0', borderRadius: 12, padding: 16, marginTop: 16 }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
            <span style={{ fontSize: 14, fontWeight: 600 }}>{f.title}</span>
            <ProvenanceBadge provenance={f.provenance as never} />
          </div>
        </section>
      ))}

      <section data-testid="preview-live" style={{ border: '2px dashed #94a3b8', borderRadius: 12, padding: 16, marginTop: 24 }}>
        <div style={{ fontSize: 13, marginBottom: 8 }}>真实后端数据（GET /api/data-query/majors/080901/rankings）</div>
        {liveState === 'loading' && <span>加载中…</span>}
        {liveState === 'error' && <span>请求失败</span>}
        {liveState === 'ok' && live && <ProvenanceBadge provenance={live as never} />}
      </section>

      <section data-testid="preview-employment-live" style={{ border: '2px solid #0ea5e9', borderRadius: 12, padding: 16, marginTop: 24 }}>
        <div style={{ fontSize: 13, marginBottom: 8 }}>
          真实后端双证据（GET /api/data-query/majors/080901/employment）
        </div>
        {!emp && <span>加载中或请求失败…</span>}
        {emp && (
          <div style={{ display: 'grid', gap: 16 }}>
            {/* 估算区 */}
            <div data-testid="preview-employment-estimated" style={{ border: '1px solid #fecaca', background: '#fff7ed', borderRadius: 10, padding: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: 13, fontWeight: 600 }}>就业数据（估算）</span>
                <ProvenanceBadge provenance={emp.provenance as never} />
              </div>
              <p style={{ fontSize: 12, marginTop: 6 }}>
                就业率 {formatRatePercent(emp.metrics.employment_rate)}% · 平均起薪 ¥{emp.metrics.avg_salary ?? '-'}
              </p>
              {emp.provenance?.note && (
                <p style={{ fontSize: 11, color: '#b45309', marginTop: 6, lineHeight: 1.6 }}>{emp.provenance.note}</p>
              )}
            </div>
            {/* 官方区 */}
            {emp.official && (
              <div data-testid="preview-employment-official-live" style={{ border: '1px solid #bfdbfe', background: '#f0f9ff', borderRadius: 10, padding: 12 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: 13, fontWeight: 600 }}>官方就业维度（学职平台）</span>
                  <ProvenanceBadge provenance={emp.official.provenance as never} />
                </div>
                {emp.official.employment_satisfaction?.weighted_avg != null && (
                  <p style={{ fontSize: 12, marginTop: 6 }}>
                    就业满意度（各校加权平均）：{emp.official.employment_satisfaction.weighted_avg} / 5 · 样本{' '}
                    {emp.official.employment_satisfaction.sample_count} · 覆盖 {emp.official.school_count} 所院校
                  </p>
                )}
                <div style={{ marginTop: 8 }}>
                  <p style={{ fontSize: 12, fontWeight: 600 }}>已毕业从业方向</p>
                  <ul style={{ fontSize: 12, marginTop: 4 }}>
                    {emp.official.occupation_directions.slice(0, 6).map((d) => (
                      <li key={d.name} style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span>{d.name}</span>
                        <span style={{ color: '#64748b' }}>{d.ratio}%</span>
                      </li>
                    ))}
                  </ul>
                </div>
                {emp.official.entrepreneurship_industries.length > 0 && (
                  <p style={{ fontSize: 12, marginTop: 8 }}>
                    创业方向：{emp.official.entrepreneurship_industries.join(' · ')}
                  </p>
                )}
                {emp.official.postgraduate_majors.length > 0 && (
                  <p style={{ fontSize: 12, marginTop: 4 }}>
                    考研方向：{emp.official.postgraduate_majors.map((m) => m.name).filter(Boolean).join(' · ')}
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
