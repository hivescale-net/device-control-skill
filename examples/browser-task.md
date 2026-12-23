# 示例：在目标设备上完成一次浏览器任务

任务：「在设备上打开 example.com，搜索 hivescale，截图给我」。

```bash
T=/tmp/hs-ticket-web.json
hivescale agent session create --agent agt_01hx --kind browser --holder claude-01 --save $T --json
hivescale agent session provision --ticket-file $T --json
hivescale agent session heartbeat --ticket-file $T --watch --interval 3s --holder claude-01 &
hivescale agent session observe --ticket-file $T --frame-out obs-1.jpg --json
hivescale agent session navigate --ticket-file $T --url https://example.com
hivescale agent session observe --ticket-file $T --frame-out obs-2.jpg --json     # 新 frameId
hivescale agent session type --ticket-file $T --frame frm_2 --ref @e4 --text "hivescale"
hivescale agent session click --ticket-file $T --frame frm_2 --ref @e5           # 搜索按钮
hivescale agent session observe --ticket-file $T --frame-out obs-3.jpg --json    # 搜索结果页
hivescale agent session terminate --ticket-file $T --yes
```

要点：
- 每次变更动作后重新 observe 获取新 frameId 与 @eN。
- @eN 引用自最近一次 observe 的语义树；页面变化后引用会过期（FRAME_MISMATCH → 重新观测）。
- 结束务必 terminate 释放浏览器上下文与资源。
