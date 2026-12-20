/**
 * 启动加载页（纯 HTML 字符串，不依赖 electron / 渲染进程 bundle，方便单测）。
 *
 * 主进程在 app ready 后立刻把这张页面装进主窗口：后端启动（含首次升级迁移）
 * 期间窗口不再空白；后端就绪后同一窗口再导航到正式 UI；失败则显示可读错误
 * 与重试按钮（IPC app:startup-retry）。
 */

export interface SplashCopy {
  appName: string
  loadingTitle: string
  loadingHint: string
  errorTitle: string
  errorHint: string
  retryLabel: string
}

export type SplashView =
  | {
      phase: 'loading'
      copy: SplashCopy
    }
  | {
      phase: 'error'
      copy: SplashCopy
      /** 后端启动失败的原因（来自 main 的 Error.message），会被转义后展示 */
      message: string
    }

/** 页面里所有动态文案都必须先转义：错误信息可能带 `<`、`&` 等字符 */
export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

const STYLE = `
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
html, body { height: 100%; }
body {
  margin: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at 50% 36%, #eef2ff 0%, #f8fafc 48%, #eef2f6 100%);
  color: #0f172a;
  font-family: "Segoe UI", "Microsoft YaHei UI", "PingFang SC", system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.splash { width: min(520px, calc(100vw - 64px)); padding: 32px; text-align: center; }
.brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 30px;
  color: #64748b;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}
.brand::before {
  content: "";
  width: 10px;
  height: 10px;
  border-radius: 3px;
  background: linear-gradient(135deg, #6366f1, #a855f7);
}
h1 { margin: 0 0 10px; font-size: 20px; font-weight: 600; }
.spinner {
  width: 34px;
  height: 34px;
  margin: 0 auto 22px;
  border: 3px solid rgba(99, 102, 241, 0.18);
  border-top-color: #6366f1;
  border-radius: 50%;
  animation: splash-spin 0.9s linear infinite;
}
@keyframes splash-spin { to { transform: rotate(360deg); } }
.hint { margin: 0; color: #64748b; font-size: 13px; line-height: 1.7; }
.mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  margin: 0 auto 20px;
  border-radius: 50%;
  background: rgba(220, 38, 38, 0.1);
  color: #dc2626;
  font-size: 22px;
  font-weight: 700;
}
.message {
  margin: 18px 0 14px;
  padding: 12px 14px;
  border: 1px solid rgba(220, 38, 38, 0.2);
  border-radius: 10px;
  background: rgba(220, 38, 38, 0.06);
  color: #b91c1c;
  font: 12px/1.65 ui-monospace, "Cascadia Mono", Consolas, monospace;
  text-align: left;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
button {
  margin-top: 22px;
  padding: 9px 26px;
  border: 0;
  border-radius: 8px;
  background: #4f46e5;
  color: #fff;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}
button:hover { background: #4338ca; }
button:focus-visible { outline: 2px solid #818cf8; outline-offset: 2px; }
button:disabled { opacity: 0.55; cursor: default; }
@media (prefers-color-scheme: dark) {
  body { background: radial-gradient(circle at 50% 36%, #1e1b4b 0%, #0f172a 52%, #0b1120 100%); color: #e2e8f0; }
  .hint, .brand { color: #94a3b8; }
  .message { border-color: rgba(248, 113, 113, 0.28); background: rgba(248, 113, 113, 0.08); color: #fca5a5; }
  .mark { background: rgba(248, 113, 113, 0.14); color: #f87171; }
}
@media (prefers-reduced-motion: reduce) {
  .spinner { animation: none; }
}
`

const RETRY_SCRIPT = `
(function () {
  var button = document.getElementById('retry');
  if (!button) return;
  button.addEventListener('click', function () {
    button.disabled = true;
    try {
      Promise.resolve(window.electron.startup.retry()).then(
        function (accepted) { if (!accepted) button.disabled = false; },
        function () { button.disabled = false; }
      );
    } catch (error) {
      button.disabled = false;
    }
  });
})();
`

export function renderSplashHtml(view: SplashView): string {
  const { copy } = view
  const loading = view.phase === 'loading'
  const title = loading ? copy.loadingTitle : copy.errorTitle
  const content = loading
    ? `<div class="spinner" aria-hidden="true"></div>
    <h1>${escapeHtml(copy.loadingTitle)}</h1>
    <p class="hint">${escapeHtml(copy.loadingHint)}</p>`
    : `<div class="mark" aria-hidden="true">!</div>
    <h1>${escapeHtml(copy.errorTitle)}</h1>
    <pre class="message">${escapeHtml(view.message)}</pre>
    <p class="hint">${escapeHtml(copy.errorHint)}</p>
    <button id="retry" type="button">${escapeHtml(copy.retryLabel)}</button>
    <script>${RETRY_SCRIPT}</script>`
  const role = loading ? 'status' : 'alert'
  return `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <meta
      http-equiv="Content-Security-Policy"
      content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    />
    <title>${escapeHtml(title)} · ${escapeHtml(copy.appName)}</title>
    <style>${STYLE}</style>
  </head>
  <body>
    <main class="splash" role="${role}" aria-live="${loading ? 'polite' : 'assertive'}">
      <div class="brand">${escapeHtml(copy.appName)}</div>
      ${content}
    </main>
  </body>
</html>
`
}
