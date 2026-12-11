import { useState } from 'react';
import { Award } from 'lucide-react';
import { FormattedMessage, useIntl } from 'react-intl';
import { useDisciplinesQuery, useDisciplineEvalQuery } from '@/hooks/useDataQuery';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';

type EvalRow = {
  school: string;
  grade_raw: string;
  grade_inferred: string;
  time: string;
  source: string;
  url: string;
};

/**
 * 第五轮学科评估查询面板。
 * 数据性质：教育部官方不公开第五轮结果，本数据为各校官方渠道自宣汇总（带逐条出处），
 * 仅供参考，不作为录取依据。evidence_level=seed_estimated。
 */
export function DisciplineEvalPanel() {
  const intl = useIntl();
  const [selected, setSelected] = useState<string>('');
  const disciplines = useDisciplinesQuery();
  const evalQuery = useDisciplineEvalQuery(selected || null);

  const rows: EvalRow[] = (evalQuery.data?.schools ?? []).map((s) => ({
    school: s.school,
    grade_raw: s.grade_raw,
    grade_inferred: s.grade_inferred,
    time: s.time,
    source: s.source,
    url: s.url,
  }));

  const columns: DataTableColumn<EvalRow>[] = [
    { key: 'school', header: intl.formatMessage({ id: 'disciplineEval.col.school' }), accessor: (r) => r.school, sortable: true },
    { key: 'grade', header: intl.formatMessage({ id: 'disciplineEval.col.grade' }), accessor: (r) => r.grade_inferred || r.grade_raw },
    { key: 'gradeRaw', header: intl.formatMessage({ id: 'disciplineEval.col.gradeRaw' }), accessor: (r) => r.grade_raw },
    { key: 'time', header: intl.formatMessage({ id: 'disciplineEval.col.time' }), accessor: (r) => r.time },
    { key: 'source', header: intl.formatMessage({ id: 'disciplineEval.col.source' }), accessor: (r) => r.source || (r.url ? intl.formatMessage({ id: 'disciplineEval.sourceLink' }) : '') },
  ];

  return (
    <section className="rounded-2xl border border-gray-200 bg-white p-5 shadow-sm dark:border-gray-800 dark:bg-gray-900">
      <div className="flex items-center gap-2">
        <Award className="h-5 w-5 text-blue-600 dark:text-blue-400" aria-hidden="true" />
        <h2 className="text-lg font-semibold text-gray-800 dark:text-gray-100">
          <FormattedMessage id="disciplineEval.title" />
        </h2>
      </div>
      <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
        <FormattedMessage id="disciplineEval.description" />
      </p>

      {/* 强免责警示：非官方完整榜单 */}
      <div
        role="note"
        className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200"
      >
        <FormattedMessage id="disciplineEval.disclaimer" />
      </div>

      <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center">
        <label htmlFor="discipline-select" className="text-sm font-medium text-gray-700 dark:text-gray-300">
          <FormattedMessage id="disciplineEval.selectLabel" />
        </label>
        <select
          id="discipline-select"
          className="min-h-[40px] rounded-lg border border-gray-300 bg-white px-3 text-sm text-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100"
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
          disabled={disciplines.isLoading}
        >
          <option value="">
            {disciplines.isLoading
              ? intl.formatMessage({ id: 'disciplineEval.loading' })
              : intl.formatMessage({ id: 'disciplineEval.placeholder' })}
          </option>
          {(disciplines.data ?? []).map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      </div>

      <div className="mt-4">
        {!selected && (
          <p className="text-sm text-gray-400 dark:text-gray-500">
            <FormattedMessage id="disciplineEval.hint" />
          </p>
        )}
        {selected && evalQuery.isLoading && (
          <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
            <FormattedMessage id="dataQuery.result.status.loading" values={{ label: selected }} />
          </p>
        )}
        {selected && evalQuery.isError && (
          <p role="alert" className="text-sm text-red-600 dark:text-red-400">
            <FormattedMessage id="dataQuery.result.status.error" values={{ label: selected }} />
          </p>
        )}
        {selected && evalQuery.data && (
          <>
            <div className="mb-2 text-sm text-gray-600 dark:text-gray-300">
              <FormattedMessage id="disciplineEval.resultCount" values={{ discipline: selected, count: evalQuery.data.count }} />
            </div>
            <DataTable<EvalRow>
              data={rows}
              columns={columns}
              getRowKey={(r) => r.school}
              caption={intl.formatMessage({ id: 'disciplineEval.title' })}
              emptyText={intl.formatMessage({ id: 'dataQuery.result.status.empty' }, { label: selected })}
            />
          </>
        )}
      </div>
    </section>
  );
}
