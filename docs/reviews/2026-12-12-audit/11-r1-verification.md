# R1 聚焦复验：空 token 不放行 null-Origin（t20）

> 复验人：verifier（独立于实现者 t19）
> 日期：2026-12-12
> 方式：只读验证 + 实跑定向测试。未改业务代码，未 commit/stash。
> 结论：**通过**。空 token 时 null-Origin 不再补 `Access-Control-Allow-Origin`；带 Bearer 与合法媒体签名两条链均未受影响；定向测试 27 passed；`gen-api-types --check` 仍绿；工作树改动仅 3 个文件（t19 范围）。残留风险 3 条，均不阻塞。

---

## 1. 判定摘要

| 验收点 | 判定 | 证据 |
| --- | --- | --- |
| token 为空时 null-Origin 无 token 请求不补 ACAO | ✅ | `file_origin._trusted()` `if not token: return False`；测试断言 200 且 header 为 None |
| token 为空时伪造媒体签名也不放行 | ✅ | 测试 `?exp=9999999999&sig=000…` 同样无 ACAO |
| token 存在时正确 Bearer 仍工作 | ✅ | 既有 `test_null_origin_with_token_keeps_working`（:211）保留并通过 |
| token 存在时合法媒体签名仍工作 | ✅ | `test_null_origin_media_signature_still_works`（:263）通过 |
| 篡改签名被拒 | ✅ | `test_null_origin_tampered_media_signature_is_closed`（:270）通过 |
| `gen-api-types --check` 仍绿 | ✅ | `[openapi] OK：类型声明与后端一致（17185 行）` |
| 工作树 diff 只含 t19 范围 | ✅ | 近 14 分钟改动仅 `app/main.py`、`app/shared/middleware/file_origin.py`、`tests/test_privacy_content_gate.py`（另有我自己的 `10-fix-verification.md`） |

---

## 2. 命令与结果

```
# 1) 定向测试
cd apps/backend
./.venv/Scripts/python.exe -m pytest -q tests/test_privacy_content_gate.py \
    tests/test_privacy_vault.py tests/test_http_contract.py
→ 27 passed in 29.35s   (exit 0)

# 2) 前后端契约
node apps/desktop/scripts/gen-api-types.mjs --check
→ [openapi] OK：类型声明与后端一致（17185 行）   (exit 0)

# 3) 改动范围（按 mtime，排除 node_modules/dist/.venv/.worktree 等）
find . -mmin -14 -type f \( -name "*.py" -o -name "*.ts" -o -name "*.vue" -o -name "*.md" -o -name "*.mjs" \) …
→ ./apps/backend/app/main.py
  ./apps/backend/app/shared/middleware/file_origin.py
  ./apps/backend/tests/test_privacy_content_gate.py
  ./docs/reviews/2026-12-12-audit/10-fix-verification.md   ← 本次复验的上一份交付

# 4) 工作树规模与 t18 一致（71 项：53 modified + 未跟踪新增）
git status --porcelain | wc -l → 71
```

---

## 3. 代码核对（静态）

### 3.1 放行判据

`apps/backend/app/shared/middleware/file_origin.py:44-58`

```python
def _trusted(request: Request) -> bool:
    token = settings.token
    if not token:
        # 未启用鉴权：null-Origin 页面无法自证身份，一律不补 CORS 头。
        # 不能退到媒体签名兜底——`verify_media_path` 在无 token 时是「全放行」
        # 语义（没有密钥就不验签名），拿它判可信等于对所有本地网页开门。
        return False
    if _bearer_matches(request, token):
        return True
    return verify_media_path(request.url.path, ...)
```

实现者"不能退到媒体签名兜底"的判断**经我独立核实成立**：

- `app/shared/media_auth.py:49-50`：`if not settings.token or not expires or not signature: return not settings.token` → 无 token 时对任意路径返回 **True**（全放行）
- `media_auth.py:21-22`：`_key()` 的密钥就是 `settings.token`（回退 `"dev-media"`），`sign_media_path()` 在 `not settings.token` 时**直接返回原路径**（不签名）

即：无 token 时既不存在"合法签名"可验，`verify_media_path` 本身也不具备判别能力。t19 拒绝用它兜底是对的；反之若沿用，等于对所有 `Origin: null` 页面开门。

### 3.2 提示语

`apps/backend/app/main.py:180-184`（`if not settings.token:` 分支）文本与我 t18 报告 §7-R1 的建议一致，明确告知"null-Origin 放行已关闭（file:// 渲染页需设置 token）"。

### 3.3 测试是否有效（非空断言）

- `test_null_origin_without_token_is_closed`（`tests/test_privacy_content_gate.py:247-261`）：`settings.token = ""` → 普通 GET 断言 **200**（证明鉴权确实关闭、路由可达，即不是靠 401 蒙过去的）+ **无 ACAO**；再发伪造 `exp/sig` 同样无 ACAO。两条断言合起来才排除"其实是被 401 挡住"的假绿，写法正确。
- 测试隔离：类 `setUp`（:192-194）保存 `settings.token` 并置 `TOKEN`，`tearDown`（:196-197）恢复；用例内临时改成 `""` 也在恢复范围内，未发现跨用例污染。

---

## 4. 残留风险（不阻塞）

| ID | 严重度 | 内容 |
| --- | --- | --- |
| R-1 | 中低（仅 dev/救援态） | **CORS 只挡"读取"，不挡"副作用"**。token 为空时 `shared/middleware/auth.py:39-41` 直接 `call_next`，任意本地页面（`Origin: null` 经沙箱 iframe/data: 页）仍可 `POST/PUT/DELETE /library/**` 修改数据——响应读不到，但请求已执行。且 `_preflight()` 对 null-Origin 无条件回 204 + `ACAO: null`，非简单请求也能通过预检发出。生产态有 token 时被 401 拦，故风险仅限"手动 run_server.py 且未设 token"。建议：token 空时对非幂等方法同样不补 ACAO 之外再加一道（或启动告警补一句"该模式仍可被本地网页改数据"）。 |
| R-2 | 低（文档一致性） | `docs/经验总结/05-CORS跨域配置.md:24、39、90-92` 仍写 `allow_origins=["*"]`、以及"真实 GET 无 token → 401 ACAO=\*"，与当前实现（`cors_origins` 单列 dev 源 + null 逐请求放行、401 也不再靠 \* 放行）相反。t11 与本轮都提到，仍未处理，建议文档线一并收口。 |
| R-3 | 信息 | 启动告警仅有静态文本证据（`main.py:180-184`），未启动 lifespan 验证运行期日志（t19 已自述，理由成立：lifespan 会拉起监视/ollama）。 |

其他已确认无问题：`_preflight` 反射 `access-control-request-headers` 原样回填属常规做法；`vary: Origin` 在补 ACAO 时追加；非 null-Origin 请求完全透传（dev `localhost:5173` 走 CORSMiddleware，不受影响）。

---

## 5. 结论

R1 修复**通过**：空 token 下 null-Origin 的读取面已关闭，且没有用"全放行"的媒体签名兜底（这一点经 `media_auth.py:49-50` 反证成立）；生产态 token 链（`backend.ts:91 → preload:72 → client.ts:44`）未受影响，`gen-api-types --check` 一致，改动面严格限定在 3 个文件内。

建议在汇总里保留 R-1（"门只挡读、不挡写"，dev 态才有意义）与 R-2（CORS 文档漂移）两条，作为下一批清理项。
