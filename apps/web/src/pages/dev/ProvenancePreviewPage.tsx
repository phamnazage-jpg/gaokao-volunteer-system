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
    </div>
  );
}
