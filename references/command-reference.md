# 命令参考与 Action IR

## 会话生命周期

```bash
hivescale agent session create --agent <agt编号> --kind <kind> --holder <id> \
  --save /tmp/hs-ticket-<设备名>.json --json     # 控制面分配执行器并签发 AGT1
hivescale agent session provision --ticket-file /tmp/t.json --json  # 注册到执行器
hivescale agent session heartbeat --ticket-file /tmp/t.json --watch --interval 3s --holder <id> &  # 保活
hivescale agent session renew --ticket-file /tmp/t.json --save /tmp/t.json   # 同会话续租
hivescale agent session pause|resume|terminate --ticket-file /tmp/t.json [--yes]
```

- 生命周期与管理命令先加 `--dry-run` 校验；flags 写在位置参数之前。
- `provision` 幂等：续租/移交/恢复后重复执行可原地轮换票据。

## 纯命令速查（推荐，免手写 JSON）

| 命令 | 关键参数 | 说明 |
|---|---|---|
| `session observe` | `--frame-out obs.jpg` | 返回新 frameId 与语义元素 @eN；R0 |
| `session navigate` | `--url <url>` | 浏览器需过域名白名单 |
| `session click` | `--frame <id> --x 0.5 --y 0.8` 或 `--ref @e3` | `--double` 双击；浏览器优先语义 @eN |
| `session type` | `--frame <id> --text "..."` | Unicode ≤4096 runes；敏感框硬阻断 |
| `session key` | `--keys control+a` | 桌面组合键 |
| `session scroll` | `--frame <id> --delta-y 0.3` | 归一化滚动量，滚动后 @eN 可能失效 |
| `session back` | — | 浏览器后退 / 桌面 Alt+Left |
| `session exec` | `--cmd 'ls -la'` | 隔离工作目录、超时回收、stdout 走 --json |
| `session wait` | `--timeout-ms 800` | R0 等待，>5000ms 自动回退 500ms |

所有纯命令均支持 `--ticket-file /tmp/t.json`、`--json`、`--dry-run`（部分）。

## Action IR（进阶：`--action` JSON / 厂商 SDK 适配）

GUI 坐标 `x`/`y` 为 `[0,1]` 归一化逻辑点（相对 `surface.logicalWidth/Height`）。
变更类动作必须携带最近一次 `session_observe` 返回的 `frameId`。

| `kind` | 必填 | 可选 | 约束 |
|---|---|---|---|
| `session_observe` | — | — | 返回截图、`surface`、新 `frameId` 与 `@eN` |
| `navigate` | `url` | — | 过域名白名单；iOS WDA 不支持 |
| `click` | `frameId`, `x`, `y` | `button`, `double` | 优先语义 @eN |
| `element_act` | `frameId`, `elementRef`, `op` | `value` | op: click/fill/select/hover |
| `scroll` | `frameId`, `x`, `y` | `deltaX`, `deltaY` | 滚动后重新观测 |
| `key_chord` | `frameId`, `keys` | — | 浏览器中无修饰键可打印序列按文本原子插入 |
| `text_input` | `frameId`, `text` | — | CJK/emoji 经临时 keycode 重映射 |
| `go_back` | `frameId` | — | 浏览器后退 / 桌面 Alt+Left |
| `wait` | — | `timeoutMs` | R0，>5000ms 回退 500ms |
| `exec` | `argv` | `shell`, `cwd`, `timeoutMs`, `dryRun` | CLONE_NEWNET 断网沙箱；timeout 上限 300000 |

提交：`hivescale agent session do --ticket-file /tmp/t.json --action '<json>'`。
