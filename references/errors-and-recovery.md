# 错误码与自愈流程

| 退出码/错误 | 含义 | 编排器处理 |
|---|---|---|
| `0` | 成功 | 变更动作 frameId 为空属正常，重新 observe |
| `1` | 通用错误（含 409/422/5xx、审计链校验失败） | 先看 stderr；含「执行器返回 409」按下方 409 流程；其余停止重试并告警 |
| `2` | 参数/用法错误 | 修正参数；生命周期命令先 --dry-run |
| `3` | 认证失败（401 控制面） | 重新 `hivescale login` 或更新 HIVESCALE_API_TOKEN |
| `4` | 资源不存在（404） | 检查 agsCode/apaCode 或会话已终止（可提示用户删除票据） |
| `5` | 权限不足（403） | 检查网络角色或 hitl 审批状态，勿盲目重试 |
| `FRAME_MISMATCH` | 帧过期/页面已变化 | 重新 observe，基于最新帧/`@eN` 重新规划 |
| `UNSUPPORTED_PLATFORM_CONSTRAINT` | 平台硬约束 | 换运行面/动作，或请求人工接管 |

## 会话 409（看门狗暂停 / epoch 过期）

```bash
hivescale agent session get <agsCode>                       # 确认状态
hivescale agent session resume --ticket-file /tmp/t.json --save /tmp/t.json <agsCode>
hivescale agent session provision --ticket-file /tmp/t.json  # 轮换后重新下发
```

`resume` 会使 epoch 递增；票据文件原地更新，后续命令继续用同一 `--ticket-file`。

## provision 数据面 401

先核对 `--executor-addr` 与网络连通性（是否打到其他服务），再考虑
`session renew/handover --save` 的 token 轮换。

## hitl 审批（R2 外部副作用）

```bash
hivescale agent approval request --epoch <n> --action '<json>' --summary '<说明>' <agsCode>
# 由独立的网络 Owner/Manager 人类账号：hivescale agent approval decide --approve <apa编号>
hivescale agent session do --ticket-file /tmp/t.json --action '<json>' --approval <apa编号>
```

审批单 `apa_` 有效期 120 秒，绑定动作哈希，单次消费。AI 不得持有 Owner/Manager 凭证。
