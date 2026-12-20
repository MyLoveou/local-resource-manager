# 05 · CORS 跨域配置

## 现象

渲染进程（`http://localhost:5173`）请求后端（`http://127.0.0.1:8000`），浏览器报跨域拦截。

## 背景

渲染进程与后端端口不同源（`localhost` vs `127.0.0.1` 在 CORS 里就是不同 origin），浏览器必须放行。桌面应用有两条路：

| 方案 | 机制 | 打包后 | 结论 |
|------|------|--------|------|
| vite dev proxy | renderer 用 `/api` 相对路径，vite 代理到后端 | ❌ 打包后无 vite dev server | 不选，双路径 |
| **直连 + 后端 CORS** | renderer 直连 `http://127.0.0.1:8000`，后端放行 | ✅ 同样工作 | **选这个，dev/prod 统一** |

## 修复（main.py 根应用）

后端有两条加载路径，来源判定分开写：

1. **开发态**（`pnpm dev`，渲染页来自 vite）：走标准 `CORSMiddleware`，只放行本地开发源。
2. **生产态**（Electron `win.loadFile()`，页面 origin 是 `file://`，请求头 `Origin: null`）：`"null"` 不是可信来源，不能写进来源列表，改由 `shared/middleware/file_origin.py` **逐请求**判定。

`config.py`（当前实现，**不是** `["*"]`）：

```python
# CORS 允许源：只放行本地开发态 vite 渲染源。
# 不使用 "*"；也不放行 "null" —— file:// / 沙箱 iframe / data: 页面都能发出
# "null"，放行它等于对任意本地网页开放。
cors_origins: list[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
```

`main.py`：

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,   # dev 渲染源，无通配
    allow_credentials=False,               # 用 token 头，不用 cookie
    allow_methods=["*"],
    allow_headers=["*"],
)

# 生产态 file://（Origin: "null"）不能进 cors_origins：任何网页的沙箱
# iframe / data: 页面同样发 "null"。改由本中间件逐请求放行。
app.middleware("http")(allow_file_origin)  # 注册在 CORS 之后 = 更外层
```

`file_origin.py` 的判定：

- 只处理 `Origin: null` 的请求；其他来源原样透传（交给 `CORSMiddleware`）。
- `OPTIONS` 预检直接 204 + `Access-Control-Allow-Origin: null`——预检按规范不带凭证，放行本身不泄露数据，真正的请求仍要过 token。
- 非预检请求先拿到响应，只有**请求自带本进程 token**（`Bearer`，`secrets.compare_digest` 比较）或**媒体路径签名合法**（`verify_media_path`）时才补 `Access-Control-Allow-Origin: null`。
- `BACKEND_TOKEN` 为空时一律不补头：`verify_media_path` 在没有 token 时是「全放行」语义（没有密钥就不验签名），拿它判可信等于对所有本地网页开门。

## 安全说明

- 后端只绑定 `127.0.0.1`（不暴露外网）；鉴权用 `Authorization: Bearer <token>`，token 由 Electron 主进程每次启动随机生成并注入（非 cookie）。
- token 比较用 `secrets.compare_digest`，避免逐字节比较的时序侧信道。
- 来源列表里**没有** `"*"`，也没有 `"null"`：`"*"` 等于对任意页面开放响应读取；`"null"` 等于对所有本地网页（沙箱 iframe、`data:`、`srcdoc`）开放。
- 免鉴权端点（health / 静态资源等）即使命中，`null` 来源也读不到响应体——这是 `file_origin.py` 存在的意义。

## 验证

```powershell
# dev 渲染源：应回显该源
Invoke-RestMethod http://127.0.0.1:8000/library/overview -Headers @{Origin='http://localhost:5173'}
# 响应应含 access-control-allow-origin: http://localhost:5173

# 生产 file:// 页面：带 token 才补 "null"
Invoke-RestMethod http://127.0.0.1:8000/library/overview -Headers @{Origin='null'; Authorization="Bearer $env:BACKEND_TOKEN"}
# 响应应含 access-control-allow-origin: null

# 未带 token 的 "null" 来源：不应出现该响应头
(Invoke-WebRequest http://127.0.0.1:8000/library/overview -Headers @{Origin='null'}).Headers['access-control-allow-origin']
```

对应单测：`apps/backend/tests/test_privacy_content_gate.py`（null 来源 + 无 token / 合法签名 / 篡改签名）。

## 与 CSP 的区别（易混）

| | CSP | CORS |
|--|-----|------|
| 谁发起的 | 浏览器自己，发请求**前**拦截 | 浏览器对跨源响应，**收到后**校验 |
| 请求到没到后端 | **没到** | **到了**（预检 OPTIONS 会到） |
| 症状 | 后端日志无请求 | 后端日志有 OPTIONS/GET 但浏览器报错 |

## 踩坑：鉴权中间件排在了 CORS 外面（2026-09-27）

加了 Bearer 鉴权之后，应用一启动就全黑：后端日志出现

```text
WARNING - 拒绝未授权请求 OPTIONS /library/overview
[renderer] - WARN - [http] GET /library/overview -> network
[renderer] - DEBUG - [notify] Network Error
```

### 根因（两层）

1. **CORS 预检请求按规范不携带凭证** —— 浏览器发 `OPTIONS` 时不会带上 `Authorization`。鉴权中间件把这个预检 401 掉，浏览器随后**拒绝发出真正的 GET**，前端只能看到 `Network Error`。
2. **中间件顺序错了**。Starlette 里 `add_middleware` 是**插到最前面**，而 `build_middleware_stack` 从后往前包，所以 **最后注册的中间件在最外层**。原代码先注册 CORS、后注册鉴权 → 鉴权在外 → 预检先撞鉴权。附带后果：401 响应不带 CORS 头，浏览器连错误原因都读不到。

### 修复（两条都要做）

```python
# 1) 鉴权中间件主动放行预检（不依赖注册顺序，防御性）
if request.method == "OPTIONS":
    return await call_next(request)

# 2) CORS 挪到**最后**注册 = 最外层：先应答预检，并给所有响应（含 401）加 CORS 头
app.middleware("http")(log_requests)
app.middleware("http")(require_token)
app.middleware("http")(wrap_json_envelope)
app.add_middleware(CORSMiddleware, ...)   # ← 最后
app.middleware("http")(allow_file_origin) # ← 比 CORS 更外：先拿响应，再按需补 null 头
```

### 验证（真实进程，不是 TestClient）

```text
预检 OPTIONS(Origin=localhost:5173)   -> 200  ACAO=http://localhost:5173  ACAH=authorization
真实 GET(带 token)                    -> 200  ACAO=http://localhost:5173
真实 GET(无 token)                    -> 401  ACAO=http://localhost:5173   ← 401 也必须带 CORS 头
预检 OPTIONS(Origin=null)             -> 204  ACAO=null                    ← 预检不带凭证，先应答
真实 GET(Origin=null, 带 token)       -> 200  ACAO=null
真实 GET(Origin=null, 无 token)       -> 200/401 但**无** ACAO             ← 浏览器读不到响应体
```

### 教训

1. 任何「给所有请求加一道关卡」的中间件（鉴权、限流、审计），都要先问一句：**预检请求能不能过**。
2. **CORS 必须是最外层**。放在里面的后果不只是预检失败，还有「错误响应没有 CORS 头 → 前端只看到 Network Error」，把真实原因藏起来。
3. 顺序问题在 TestClient 上也复现（`TestClient.options(...)` 带 `Origin` + `Access-Control-Request-Headers` 即可），所以能写成单测，别只靠手点。
4. **不要为了「少一次配置」把 `"null"` 塞进来源列表**：它看起来只是打包版渲染页的 origin，实际是所有不可信本地页面的 origin。判定必须落到「请求有没有本进程的凭证」上。

## 扩展阅读

### 站内（本仓）

- [04-CSP拦截渲染进程请求](04-CSP拦截渲染进程请求.md)
- [42-图解-一次请求的完整旅程](42-图解-一次请求的完整旅程.md)

### 站外知识

- [MDN · CORS](https://developer.mozilla.org/zh-CN/docs/Web/HTTP/CORS)
- [MDN · HTTP 概述](https://developer.mozilla.org/zh-CN/docs/Web/HTTP)
