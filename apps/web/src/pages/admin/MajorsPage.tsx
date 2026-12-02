import { useState } from 'react';
import { useIntl } from 'react-intl';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Modal } from '@/components/shared/Modal';
import { ProvenanceBadge } from '@/components/shared/ProvenanceBadge';
import { formatRatePercent } from '@/lib/format';
import {
  useMajorsQuery,
  useMajorRankingsQuery,
  useMajorEmploymentQuery,
  type MajorsResponse,
} from '@/hooks/useDataQuery';

type MajorRow = MajorsResponse['majors'][number];

type DirectionItem = { name: string; ratio?: string | null };

function OfficialDirectionList({ labelId, items }: { labelId: string; items: DirectionItem[] }) {
  const intl = useIntl();
  if (!items || items.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="text-xs font-medium text-slate-700 dark:text-slate-200">
        {intl.formatMessage({ id: labelId })}
      </p>
      <ul className="mt-1 space-y-0.5">
        {items.slice(0, 8).map((it) => (
          <li
            key={`${labelId}-${it.name}`}
            className="flex justify-between gap-2 text-xs text-slate-600 dark:text-slate-300"
          >
            <span>{it.name}</span>
            {it.ratio != null && <span className="text-slate-400">{it.ratio}%</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

function MajorDetailPanel({ major }: { major: MajorRow }) {
  const intl = useIntl();
  const rankingsQuery = useMajorRankingsQuery(major.id);
  const employmentQuery = useMajorEmploymentQuery(major.id);

  return (
    <div className="space-y-4">
      <dl className="space-y-3">
        <div className="flex justify-between gap-3">
          <dt className="text-slate-500">{intl.formatMessage({ id: 'admin.majors.columns.id' })}</dt>
          <dd className="font-semibold text-slate-950 dark:text-slate-100">{major.id}</dd>
        </div>
        <div className="flex justify-between gap-3">
          <dt className="text-slate-500">{intl.formatMessage({ id: 'admin.majors.columns.category' })}</dt>
          <dd className="font-semibold text-slate-950 dark:text-slate-100">{major.category}</dd>
        </div>
      </dl>

      <section data-testid="major-detail-rankings" className="rounded-2xl border border-slate-100 p-4 dark:border-slate-800">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100">
            {intl.formatMessage({ id: 'admin.majors.detail.rankings' })}
          </h4>
          <ProvenanceBadge provenance={rankingsQuery.data?.provenance} />
        </div>
        {rankingsQuery.isLoading && <p className="text-xs text-slate-500">{intl.formatMessage({ id: 'admin.majors.detail.loading' })}</p>}
        {rankingsQuery.isError && <p className="text-xs text-slate-500">{intl.formatMessage({ id: 'admin.majors.detail.unavailable' })}</p>}
        {rankingsQuery.data && rankingsQuery.data.rankings.length > 0 && (
          <ol className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
            {rankingsQuery.data.rankings.slice(0, 5).map((item) => (
              <li key={`${item.school}-${item.rank}-${item.track}`} className="flex justify-between gap-2">
                <span>{item.rank}. {item.school}</span>
                <span className="text-slate-400">
                  {item.tier}{item.track ? ` · ${item.track}` : ''}
                </span>
              </li>
            ))}
          </ol>
        )}
        {rankingsQuery.data && rankingsQuery.data.alternate_rankings.length > 0 && (
          <div className="mt-3 border-t border-slate-100 pt-3 dark:border-slate-800">
            <p className="mb-1 text-xs font-medium text-slate-700 dark:text-slate-200">
              {rankingsQuery.data.alternate_source}
            </p>
            <ol className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
              {rankingsQuery.data.alternate_rankings.slice(0, 5).map((item) => (
                <li key={`alt-${item.school}-${item.rank}`} className="flex justify-between gap-2">
                  <span>{item.rank}. {item.school}</span>
                  <span className="text-slate-400">{item.tier}</span>
                </li>
              ))}
            </ol>
          </div>
        )}
      </section>

      <section data-testid="major-detail-employment" className="rounded-2xl border border-slate-100 p-4 dark:border-slate-800">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100">
            {intl.formatMessage({ id: 'admin.majors.detail.employment' })}
          </h4>
          <ProvenanceBadge provenance={employmentQuery.data?.provenance} />
        </div>
        {employmentQuery.isLoading && <p className="text-xs text-slate-500">{intl.formatMessage({ id: 'admin.majors.detail.loading' })}</p>}
        {employmentQuery.isError && <p className="text-xs text-slate-500">{intl.formatMessage({ id: 'admin.majors.detail.unavailable' })}</p>}
        {(employmentQuery.data?.metrics.employment_rate != null ||
          employmentQuery.data?.metrics.avg_salary != null) && (
          <p className="text-xs text-slate-600 dark:text-slate-300">
            {intl.formatMessage(
              { id: 'admin.majors.detail.employmentSummary' },
              {
                rate: formatRatePercent(employmentQuery.data.metrics.employment_rate),
                salary: employmentQuery.data.metrics.avg_salary ?? '-',
              },
            )}
          </p>
        )}
        {(employmentQuery.data?.metrics.salary_p25 != null ||
          employmentQuery.data?.metrics.salary_p50 != null ||
          employmentQuery.data?.metrics.salary_p75 != null ||
          employmentQuery.data?.metrics.salary_p90 != null) && (
          <p data-testid="major-detail-salary-range" className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {intl.formatMessage(
              { id: 'admin.majors.detail.salaryRange' },
              {
                p25: employmentQuery.data.metrics.salary_p25 ?? '-',
                p50: employmentQuery.data.metrics.salary_p50 ?? '-',
                p75: employmentQuery.data.metrics.salary_p75 ?? '-',
                p90: employmentQuery.data.metrics.salary_p90 ?? '-',
              },
            )}
          </p>
        )}
        {employmentQuery.data?.provenance?.evidence_level === 'seed_estimated' && employmentQuery.data.provenance.note && (
          <p className="mt-1 text-xs leading-5 text-amber-600 dark:text-amber-300">{employmentQuery.data.provenance.note}</p>
        )}
      </section>

      {employmentQuery.data?.official && (
        <section
          data-testid="major-detail-employment-official"
          className="rounded-2xl border border-slate-100 p-4 dark:border-slate-800"
        >
          <div className="mb-2 flex items-center justify-between gap-2">
            <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100">
              {intl.formatMessage({ id: 'admin.majors.detail.officialTitle' })}
            </h4>
            <ProvenanceBadge provenance={employmentQuery.data.official.provenance} />
          </div>

          {employmentQuery.data.official.direction_scope && (
            <p className="mb-2 text-xs leading-5 text-slate-500 dark:text-slate-400">
              {intl.formatMessage(
                { id: 'admin.majors.detail.officialFallbackNote' },
                { scope: employmentQuery.data.official.direction_scope },
              )}
            </p>
          )}

          {employmentQuery.data.official.employment_satisfaction?.weighted_avg != null && (
            <>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                <span className="font-medium text-slate-700 dark:text-slate-200">
                  {intl.formatMessage({ id: 'admin.majors.detail.officialEmpSatisfaction' })}：
                </span>
                {intl.formatMessage(
                  { id: 'admin.majors.detail.officialEmpSatisfactionValue' },
                  {
                    score: employmentQuery.data.official.employment_satisfaction.weighted_avg,
                    count: employmentQuery.data.official.employment_satisfaction.sample_count ?? '-',
                  },
                )}
                <span className="ml-2 text-slate-400">
                  {intl.formatMessage(
                    { id: 'admin.majors.detail.officialSchoolCount' },
                    { n: employmentQuery.data.official.school_count },
                  )}
                </span>
              </p>
              {(employmentQuery.data.official.employment_satisfaction.sample_count ?? 0) > 0 &&
                (employmentQuery.data.official.employment_satisfaction.sample_count ?? 0) < 30 && (
                  <p
                    data-testid="major-detail-employment-low-sample"
                    className="mt-1 text-xs leading-5 text-amber-600 dark:text-amber-300"
                  >
                    {intl.formatMessage(
                      { id: 'admin.majors.detail.officialLowSampleNote' },
                      { count: employmentQuery.data.official.employment_satisfaction.sample_count },
                    )}
                  </p>
                )}
            </>
          )}

          {employmentQuery.data.official.rating?.employment?.score != null && (
            <p data-testid="major-detail-employment-rating" className="mt-2 text-xs text-slate-600 dark:text-slate-300">
              {intl.formatMessage(
                { id: 'admin.majors.detail.officialEmploymentRating' },
                {
                  score: employmentQuery.data.official.rating.employment.score,
                  count: employmentQuery.data.official.rating.employment.sample_count ?? '-',
                },
              )}
            </p>
          )}

          <OfficialDirectionList
            labelId="admin.majors.detail.officialOccupation"
            items={employmentQuery.data.official.occupation_directions}
          />
          <OfficialDirectionList
            labelId="admin.majors.detail.officialExpected"
            items={employmentQuery.data.official.expected_directions}
          />

          {employmentQuery.data.official.entrepreneurship_industries.length > 0 && (
            <div className="mt-3">
              <p className="text-xs font-medium text-slate-700 dark:text-slate-200">
                {intl.formatMessage({ id: 'admin.majors.detail.officialEntrepreneurship' })}
              </p>
              <p className="mt-1 text-xs leading-5 text-slate-600 dark:text-slate-300">
                {employmentQuery.data.official.entrepreneurship_industries.join(' · ')}
              </p>
            </div>
          )}

          {employmentQuery.data.official.postgraduate_majors.length > 0 && (
            <div className="mt-3">
              <p className="text-xs font-medium text-slate-700 dark:text-slate-200">
                {intl.formatMessage({ id: 'admin.majors.detail.officialPostgraduate' })}
              </p>
              <p className="mt-1 text-xs leading-5 text-slate-600 dark:text-slate-300">
                {employmentQuery.data.official.postgraduate_majors
                  .map((m) => m.name)
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            </div>
          )}
        </section>
      )}

      <p className="rounded-2xl bg-slate-50 p-4 text-sm leading-6 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
        {intl.formatMessage({ id: 'admin.majors.detailNote' })}
      </p>
    </div>
  );
}

export function AdminMajorsPage() {
  const intl = useIntl();
  const [keyword, setKeyword] = useState('');
  const [selectedMajor, setSelectedMajor] = useState<MajorRow | null>(null);
  const majorsQuery = useMajorsQuery(keyword);
  const majors = majorsQuery.data?.majors ?? [];
  const total = majorsQuery.data?.total ?? majors.length;
  const columns: DataTableColumn<MajorRow>[] = [
    { key: 'name', header: intl.formatMessage({ id: 'admin.majors.columns.name' }), accessor: (row) => row.name, sortable: true },
    { key: 'category', header: intl.formatMessage({ id: 'admin.majors.columns.category' }), accessor: (row) => row.category, sortable: true },
    { key: 'id', header: intl.formatMessage({ id: 'admin.majors.columns.id' }), accessor: (row) => row.id, sortable: true },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-[2rem] border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-sm font-semibold text-blue-600 dark:text-blue-300">T-E-15</p>
            <h2 className="mt-1 text-2xl font-black text-slate-950 dark:text-white">{intl.formatMessage({ id: 'admin.majors.title' })}</h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500 dark:text-slate-400">
              {intl.formatMessage({ id: 'admin.majors.description' })}
            </p>
          </div>
          <label className="flex min-w-full flex-col gap-1 lg:min-w-[22rem]">
            <span className="text-xs text-slate-500 dark:text-slate-400">{intl.formatMessage({ id: 'admin.majors.searchLabel' })}</span>
            <input
              type="search"
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              placeholder={intl.formatMessage({ id: 'admin.majors.searchPlaceholder' })}
              className="min-h-12 rounded-xl border border-slate-200 px-3 text-sm text-slate-800 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </label>
        </div>
      </section>

      {majorsQuery.isLoading && (
        <div role="status" className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
          {intl.formatMessage({ id: 'admin.majors.loading' })}
        </div>
      )}

      {majorsQuery.isError && (
        <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200">
          {intl.formatMessage({ id: 'admin.majors.error' })}
        </div>
      )}

      {!majorsQuery.isLoading && !majorsQuery.isError && (
        <section aria-label={intl.formatMessage({ id: 'admin.majors.tableAriaLabel' })}>
          <div className="mb-3 flex items-center justify-between text-sm">
            <h3 className="font-bold text-slate-950 dark:text-white">{intl.formatMessage({ id: 'admin.majors.resultTitle' })}</h3>
            <span className="text-slate-500 dark:text-slate-400">{intl.formatMessage({ id: 'admin.majors.total' }, { total })}</span>
          </div>
          <DataTable
            data={majors}
            columns={columns}
            getRowKey={(row) => row.id}
            caption={intl.formatMessage({ id: 'admin.majors.tableCaption' }, { total })}
            emptyText={intl.formatMessage({ id: 'admin.majors.empty' })}
          />
          {majors.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {majors.map((major) => (
                <button
                  key={major.id}
                  type="button"
                  onClick={() => setSelectedMajor(major)}
                  className="inline-flex min-h-9 items-center rounded-full border border-blue-200 bg-blue-50 px-3 text-xs font-semibold text-blue-700 transition hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-200"
                >
                  {intl.formatMessage({ id: 'admin.majors.viewDetail' }, { name: major.name })}
                </button>
              ))}
            </div>
          )}
        </section>
      )}

      <Modal
        open={selectedMajor !== null}
        title={selectedMajor?.name ?? intl.formatMessage({ id: 'admin.majors.detailTitleFallback' })}
        description={selectedMajor ? intl.formatMessage({ id: 'admin.majors.detailDescription' }, { category: selectedMajor.category }) : undefined}
        onClose={() => setSelectedMajor(null)}
      >
        {selectedMajor && <MajorDetailPanel major={selectedMajor} />}
      </Modal>
    </div>
  );
}
