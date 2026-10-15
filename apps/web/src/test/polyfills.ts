/**
 * 前置 polyfill —— 必须在任何 store/setup 模块导入之前执行。
 *
 * Node >=22 内置 experimental localStorage，未启用 --localstorage-file 时为 undefined，
 * 且其 getter 覆盖了 jsdom 的 window.localStorage，导致 zustand persist 的
 * createJSONStorage(() => localStorage) 在模块初始化时捕获到 undefined，
 * 报 "Cannot read properties of undefined (reading 'setItem')"。
 *
 * 该文件由 vitest.config.ts 的 setupFiles 数组首位加载，保证注入早于 store 模块求值。
 */
const store = new Map<string, string>();

const memoryStorage: Storage = {
  get length() {
    return store.size;
  },
  clear: () => store.clear(),
  getItem: (key: string) => (store.has(key) ? store.get(key)! : null),
  key: (index: number) => Array.from(store.keys())[index] ?? null,
  removeItem: (key: string) => store.delete(key),
  setItem: (key: string, value: string) => {
    store.set(key, String(value));
  },
};

Object.defineProperty(globalThis, 'localStorage', {
  configurable: true,
  writable: true,
  value: memoryStorage,
});

if (typeof window !== 'undefined') {
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    writable: true,
    value: memoryStorage,
  });
}

export {};
