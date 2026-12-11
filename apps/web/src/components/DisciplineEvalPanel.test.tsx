import { describe, expect, it, vi, beforeEach } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '@/test/renderWithProviders';
import { DisciplineEvalPanel } from './DisciplineEvalPanel';
import { useDisciplinesQuery, useDisciplineEvalQuery } from '@/hooks/useDataQuery';

vi.mock('@/hooks/useDataQuery', () => ({
  useDisciplinesQuery: vi.fn(),
  useDisciplineEvalQuery: vi.fn(),
}));

const mockedDisciplines = vi.mocked(useDisciplinesQuery);
const mockedEval = vi.mocked(useDisciplineEvalQuery);

describe('DisciplineEvalPanel', () => {
  beforeEach(() => {
    mockedDisciplines.mockReturnValue({ data: ['法学', '光学工程'], isLoading: false, isError: false } as unknown as ReturnType<typeof useDisciplinesQuery>);
    mockedEval.mockReturnValue({ data: undefined, isLoading: false, isError: false } as unknown as ReturnType<typeof useDisciplineEvalQuery>);
  });

  it('renders title, disclaimer and discipline options', () => {
    renderWithProviders(<DisciplineEvalPanel />);
    expect(screen.getByText('第五轮学科评估')).toBeInTheDocument();
    // 免责警示必须存在
    expect(screen.getByText(/官方不公开|不作为录取依据/)).toBeInTheDocument();
    expect(screen.getByRole('option', { name: '法学' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: '光学工程' })).toBeInTheDocument();
  });

  it('shows hint before a discipline is selected', () => {
    renderWithProviders(<DisciplineEvalPanel />);
    expect(screen.getByText(/请选择一个学科/)).toBeInTheDocument();
  });

  it('renders evaluation rows after selecting a discipline', async () => {
    mockedEval.mockReturnValue({
      data: {
        discipline: '法学',
        count: 1,
        schools: [
          { school: '某大学', grade_raw: '取得突破', grade_inferred: 'A', time: '2023-01-01', source: '来源', channel: '', url: '', archive: '', note: '' },
        ],
        provenance: null,
      },
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useDisciplineEvalQuery>);

    renderWithProviders(<DisciplineEvalPanel />);
    await userEvent.selectOptions(screen.getByLabelText('选择学科'), '法学');
    expect(await screen.findByText('某大学')).toBeInTheDocument();
  });
});
