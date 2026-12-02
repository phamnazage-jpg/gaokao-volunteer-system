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

/**
 * Node >=24 + jsdom：undici v7 的 fetch 对 RequestInit.signal 做严格的
 * `instanceof AbortSignal` 检查，而 vitest 的 jsdom 环境把 window.AbortController /
 * window.AbortSignal 覆盖成 jsdom realm 的实现，二者跨 realm 不匹配，任何带
 * signal 的请求都会抛：
 *   TypeError: RequestInit: Expected signal ("AbortSignal {}") to be an instance of AbortSignal
 * （见 vitest#8374 / undici v7 更严格的 fetch 规范一致性）。
 * 影响面：所有 `apiClient` 带 signal 的 queryFn（usePlansQuery 等）全部失败 →
 * 依赖其数据的页面（如 PosterPreviewPage 的生成按钮）状态永远不就绪。
 *
 * 修法：从 Node 原生 realm 取 AbortController/AbortSignal（node:util 暴露的
 * transferable* 派生自原生实现），覆盖 globalThis 与 window 上的 jsdom 版本，
 * 使 undici 的 instanceof 检查通过。
 */
import { transferableAbortController } from 'node:util';

const controllerInstance = transferableAbortController();
const controllerProto = Object.getPrototypeOf(controllerInstance) as { constructor: typeof AbortController };
const NativeAbortController = controllerProto.constructor;
const signalInstance = controllerInstance.signal;
const signalProto = Object.getPrototypeOf(signalInstance) as { constructor: typeof AbortSignal };
const NativeAbortSignal = signalProto.constructor;

for (const target of [globalThis, typeof window !== 'undefined' ? window : undefined]) {
  if (!target) continue;
  Object.defineProperty(target, 'AbortController', {
    configurable: true,
    writable: true,
    value: NativeAbortController,
  });
  Object.defineProperty(target, 'AbortSignal', {
    configurable: true,
    writable: true,
    value: NativeAbortSignal,
  });
}

export {};
