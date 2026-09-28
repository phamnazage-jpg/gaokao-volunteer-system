import { describe, expect, it } from 'vitest';
import { getLocalizedApiErrorMessage } from './error-messages';
import { useUIStore } from '@/stores/ui';

describe('getLocalizedApiErrorMessage', () => {
  it('defaults to zh-CN copy', () => {
    useUIStore.setState({ locale: 'zh-CN' });
    expect(getLocalizedApiErrorMessage('E01101')?.message).toBe('用户名或密码不正确');
  });

  it('returns English copy when UI locale is en-US', () => {
    useUIStore.setState({ locale: 'en-US' });
    expect(getLocalizedApiErrorMessage('E01101')?.message).toMatch(/Incorrect username/i);
  });

  it('accepts an explicit locale override', () => {
    expect(getLocalizedApiErrorMessage('E02001', 'en-US')?.message).toMatch(/not found/i);
    expect(getLocalizedApiErrorMessage('E02001', 'zh-CN')?.message).toBe('未找到该订单');
    expect(getLocalizedApiErrorMessage('E02001', 'en')?.message).toMatch(/not found/i);
    expect(getLocalizedApiErrorMessage('E02001', 'zh')?.message).toBe('未找到该订单');
  });

  it('returns undefined for unknown or missing codes', () => {
    expect(getLocalizedApiErrorMessage('NOPE')).toBeUndefined();
    expect(getLocalizedApiErrorMessage(undefined)).toBeUndefined();
  });
});
