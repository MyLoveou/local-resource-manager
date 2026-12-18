import { BackendInstance } from './backend'
import { startBackend } from './backend'
import { loadBackendConfig } from './config'
let backend: BackendInstance | null = null
/** 启动中的 AbortController：应用在健康检查期间退出时用它取消，避免遗留后端子进程 */
let starting: AbortController | null = null

export async function startServices(): Promise<BackendInstance> {
  const controller = new AbortController()
  starting = controller
  try {
    backend = await startBackend(loadBackendConfig(), { signal: controller.signal })
  } finally {
    if (starting === controller) starting = null
  }
  process.env.BACKEND_URL = backend.baseURL // ← 唯一赋值点
  process.env.BACKEND_TOKEN = backend.token
  return backend
}

export async function restartServices(): Promise<BackendInstance> {
  const previous = backend
  await stopServices()
  // 先尝试沿用原端口与 token：这样渲染进程手里的地址继续有效，不必重开窗口
  try {
    backend = await startBackend(loadBackendConfig(), {
      port: previous?.port,
      token: previous?.token,
    })
  } catch {
    backend = await startBackend(loadBackendConfig())
  }
  process.env.BACKEND_URL = backend.baseURL
  process.env.BACKEND_TOKEN = backend.token
  return backend
}

export async function stopServices(): Promise<void> {
  // 还在等健康检查（未拿到 backend 实例）：先中止，startBackend 的 catch 会杀掉子进程
  starting?.abort()
  starting = null
  if (backend) {
    await backend.stop()
    backend = null
  }
}
