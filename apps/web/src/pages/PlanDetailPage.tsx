import { useParams } from 'react-router-dom';
import { FormattedMessage, useIntl } from 'react-intl';
import { usePlanQuery } from '@/hooks/usePlanQueries';
import type { PlanChoice } from '@/lib/api-schemas';

const GROUP_META: ReadonlyArray<{ key: 'rush' | 'stable' | 'safe'; icon: string; labelKey: string }> = [
  { key: 'rush', icon: '🚀', labelKey: 'planGroups.rush' },
  { key: 'stable', icon: '🎯', labelKey: 'planGroups.stable' },
  { key: 'safe', icon: '🛡️', labelKey: 'planGroups.safe' },
];

export function PlanDetailPage() {
  const intl = useIntl();
  const { planId } = useParams<{ planId: string }>();
  const { data, isLoading, error } = usePlanQuery(planId ?? null);

  if (isLoading) {
    return (
      <div className="p-4 text-sm text-gray-500 dark:text-gray-400">
        <FormattedMessage id="common.loading" />
      </div>
    );
  }
  if (error) {
    return (
      <div className="m-4 rounded-xl border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300" role="alert">
        <FormattedMessage id="planDetail.error" />
      </div>
    );
  }
  if (!data) {
    return (
      <div className="p-4 text-sm text-gray-500 dark:text-gray-400">
        <FormattedMessage id="planDetail.notFound" />
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 dark:text-gray-100">
      <h1 className="text-lg font-bold mb-4">{data.name}</h1>
      <div className="space-y-4">
        {GROUP_META.map(({ key, icon, labelKey }) => {
          const choices = data[key];
          return (
            <section key={key}>
              <h2 className="text-sm font-semibold mb-2">
                <FormattedMessage
                  id="planDetail.groupTitle"
                  values={{ icon, label: intl.formatMessage({ id: labelKey }), count: choices.length }}
                />
              </h2>
              {choices.length === 0 ? (
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  <FormattedMessage id="planDetail.emptyGroup" />
                </p>
              ) : (
                <ul className="space-y-2">
                  {choices.map((choice) => (
                    <PlanChoiceCard key={`${choice.university}-${choice.major}`} choice={choice} />
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}

function PlanChoiceCard({ choice }: { choice: PlanChoice }) {
  return (
    <li className="rounded-xl border border-gray-100 bg-white p-3 shadow-sm dark:border-gray-800 dark:bg-gray-900">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-sm font-medium text-gray-800 dark:text-gray-100">{choice.university}</p>
        <span className="text-xs text-gray-500 dark:text-gray-400">
          <FormattedMessage id="planDetail.item.estScore" values={{ score: choice.estScore }} />
        </span>
      </div>
      <p className="mt-1 text-xs text-gray-600 dark:text-gray-300">{choice.major}</p>
      <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
        <FormattedMessage id="planDetail.item.probability" values={{ probability: choice.probability }} />
      </p>
      {choice.reason ? (
        <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
          <FormattedMessage id="planDetail.item.reason" values={{ reason: choice.reason }} />
        </p>
      ) : null}
    </li>
  );
}
