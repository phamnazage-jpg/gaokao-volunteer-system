import zhCNErrorMessages from '../../../../packages/i18n/zh-CN/errors.json';
import enUSErrorMessages from '../../../../packages/i18n/en-US/errors.json';
import type { AppLocale } from '@/i18n/messages';
import { useUIStore } from '@/stores/ui';

export type ApiErrorSeverity = 'info' | 'warn' | 'error';

export interface LocalizedApiErrorMessage {
  code: string;
  message: string;
  suggestion: string;
  severity: ApiErrorSeverity;
  retryable: boolean;
}

type ErrorMessageTable = Record<string, LocalizedApiErrorMessage>;

const errorMessagesByLocale: Record<AppLocale, ErrorMessageTable> = {
  'zh-CN': zhCNErrorMessages as ErrorMessageTable,
  'en-US': enUSErrorMessages as ErrorMessageTable,
};

function resolveLocale(locale?: string): AppLocale {
  if (locale === 'en-US' || locale === 'en') {
    return 'en-US';
  }
  if (locale === 'zh-CN' || locale === 'zh') {
    return 'zh-CN';
  }
  // 未显式传入时，读取当前 UI locale；未知一律回退 zh-CN。
  const current = useUIStore.getState().locale;
  return current === 'en-US' ? 'en-US' : 'zh-CN';
}

export function getLocalizedApiErrorMessage(
  code: string | undefined,
  locale?: string,
): LocalizedApiErrorMessage | undefined {
  if (code === undefined) {
    return undefined;
  }
  return errorMessagesByLocale[resolveLocale(locale)][code];
}
