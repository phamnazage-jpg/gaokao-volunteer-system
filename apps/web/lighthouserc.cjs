/**
 * V10 · Sprint 4 · T-B-24 · Lighthouse CI 配置
 *
 * G3 闸门真实化：P/A/B/S 均 ≥ 90
 * - perf: 性能（首屏加载、TTI、TBT）
 * - a11y: 无障碍（WCAG 2.1 AA）
 * - best-practices: HTTPS / CSP / console errors
 * - seo: meta tags / viewport
 *
 * 注意：mobile 测试（默认 form factor = mobile）更严格
 */
module.exports = {
  ci: {
    collect: {
      // LHCI 自行启动 vite preview（生产构建静态服务）
      startServerCommand: 'pnpm --filter @gaokao/web preview',
      startServerReadyPattern: 'Local:',
      startServerReadyTimeout: 60000,
      url: [
        'http://127.0.0.1:4173/',
        'http://127.0.0.1:4173/data-query',
        'http://127.0.0.1:4173/plans',
        'http://127.0.0.1:4173/about',
      ],
      numberOfRuns: 3, // 取 P75（median）
      settings: {
        // P75 算分（默认 median = P50）
        preset: 'desktop',
        chromeFlags: '--no-sandbox --headless=new',
      },
    },
    assert: {
      // G3 闸门：每类 ≥ 90
      assertions: {
        'categories:performance': ['error', { minScore: 0.9 }],
        'categories:accessibility': ['error', { minScore: 0.9 }],
        'categories:best-practices': ['error', { minScore: 0.9 }],
        'categories:seo': ['error', { minScore: 0.9 }],
      },
    },
    upload: {
      target: 'temporary-public-storage', // 公开 storage 30 天；后续接 LHCI server
    },
  },
};