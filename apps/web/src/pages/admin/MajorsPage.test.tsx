import { describe, expect, it } from 'vitest';
import { screen, within } from '@testing-library/react';
import { AdminMajorsPage } from './MajorsPage';
import { renderWithProviders } from '@/test/renderWithProviders';

describe('AdminMajorsPage', () => {
  it('loads majors and opens the detail dialog', async () => {
    const { user } = renderWithProviders(<AdminMajorsPage />);

    expect(screen.getByRole('status')).toHaveTextContent('正在加载专业库');
    expect(await screen.findByText('计算机科学与技术')).toBeInTheDocument();
    expect(screen.getByText('临床医学')).toBeInTheDocument();

    const table = screen.getByRole('region', { name: '专业库表格' });
    expect(within(table).getByText('工学')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '查看 计算机科学与技术 详情' }));

    const dialog = screen.getByRole('dialog', { name: '计算机科学与技术' });
    expect(dialog).toHaveTextContent('专业类别：工学');
    expect(within(dialog).getByText('major-cs')).toBeInTheDocument();
  });

  it('renders provenance badges for rankings (official_release) and employment (seed_estimated)', async () => {
    const { user } = renderWithProviders(<AdminMajorsPage />);
    await user.click(await screen.findByRole('button', { name: '查看 计算机科学与技术 详情' }));

    const rankings = await screen.findByTestId('major-detail-rankings');
    const rankingsBadge = within(rankings).getByTestId('provenance-badge');
    expect(rankingsBadge).toHaveAttribute('data-evidence-level', 'official_release');
    expect(rankingsBadge).toHaveTextContent('官方发布');
    expect(within(rankings).getByText(/清华大学/)).toBeInTheDocument();

    const employment = await screen.findByTestId('major-detail-employment');
    const employmentBadge = within(employment).getByTestId('provenance-badge');
    expect(employmentBadge).toHaveAttribute('data-evidence-level', 'seed_estimated');
    expect(employmentBadge).toHaveTextContent('估算数据');
    // seed_estimated 免责 note 必须在详情面板可见（反虚假完成铁律）
    expect(within(employment).getAllByText(/待官方来源核验/).length).toBeGreaterThan(0);
  });

  it('renders official employment dimensions with an official_release badge, separated from estimates', async () => {
    const { user } = renderWithProviders(<AdminMajorsPage />);
    await user.click(await screen.findByRole('button', { name: '查看 计算机科学与技术 详情' }));

    const official = await screen.findByTestId('major-detail-employment-official');
    const officialBadge = within(official).getByTestId('provenance-badge');
    // 官方维度必须是 official_release，且与估算区独立，不得同色同权重
    expect(officialBadge).toHaveAttribute('data-evidence-level', 'official_release');
    expect(officialBadge).toHaveTextContent('官方发布');

    // 官方就业满意度与样本量可见
    expect(within(official).getByText(/3\.95/)).toBeInTheDocument();
    expect(within(official).getAllByText(/软件工程师/).length).toBeGreaterThan(0);
    expect(within(official).getByText(/信息传输、软件和信息技术服务业/)).toBeInTheDocument();
    // 官方学生评价维度与估算指标严格分离，且明确标注"非就业率"
    expect(within(official).getByTestId('major-detail-employment-rating')).toHaveTextContent(/就业情况评价：4 \/ 5 · 137056 条评价（学生评价，非就业率）/);
    // 大样本不得出现低样本警示
    expect(within(official).queryByTestId('major-detail-employment-low-sample')).not.toBeInTheDocument();
  });

  it('shows salary quartiles as estimates alongside the official rating', async () => {
    const { user } = renderWithProviders(<AdminMajorsPage />);
    await user.click(await screen.findByRole('button', { name: '查看 计算机科学与技术 详情' }));

    const employment = await screen.findByTestId('major-detail-employment');
    expect(within(employment).getByTestId('major-detail-salary-range')).toHaveTextContent(/P25 ¥8500/);
    expect(within(employment).getByTestId('major-detail-salary-range')).toHaveTextContent(/P90 ¥25000/);
    // 薪资分位属估算区，必须与估算警示同时可见
    expect(within(employment).getAllByText(/待官方来源核验/).length).toBeGreaterThan(0);
  });

  it('warns when official satisfaction has fewer than 30 samples', async () => {
    const { user } = renderWithProviders(<AdminMajorsPage />);
    await user.click(await screen.findByRole('button', { name: '查看 临床医学 详情' }));

    const official = await screen.findByTestId('major-detail-employment-official');
    expect(within(official).getByTestId('major-detail-employment-low-sample')).toHaveTextContent(/样本量仅 12 份/);
  });

  it('filters majors by keyword', async () => {
    const { user } = renderWithProviders(<AdminMajorsPage />);

    expect(await screen.findByText('计算机科学与技术')).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText('搜索专业、类别或培养方向…'), '医学');

    expect(await screen.findByText('临床医学')).toBeInTheDocument();
    expect(screen.queryByText('计算机科学与技术')).not.toBeInTheDocument();
  });
});
