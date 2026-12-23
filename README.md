# device-control-skill

HiveScale 设备操作技能（Agent Skill）：让 AI Agent（Claude Code 等支持技能包的编排器）
通过 `hivescale` CLI 安全地操作 HiveScale 网络中的设备——网页浏览自动化（browser）、
隔离沙箱命令行脚本（exec）、桌面键鼠控制（desktop）。所有动作记入审计链。

## 安装

### Claude Code（技能包）

仓库根目录即为标准 skill 目录（`SKILL.md` 直接位于根下），一条命令装到 Claude Code：

```bash
git clone https://github.com/hivescale-net/device-control-skill.git ~/.claude/skills/hivescale-agent
```

- 项目级安装：把仓库内容放到 `<项目>/.claude/skills/hivescale-agent/`。
- 其他支持 SKILL.md 约定的编排器同理（放到其 skills 目录下的 `hivescale-agent/` 文件夹）。
- 不装 git 的用户也可直接下载仓库 ZIP 解压到上述目录。

### 前置

- 管理员账号：agent 首次运行 `hivescale login` 时需要用户提供账号密码（AI 不得代填）。
- 目标设备：已安装 HiveScale 客户端并开启「设置 → AI 操作」中需要的开关（客户端自动管理 CLI 与执行器，无需另装）。

## 使用

装好技能后对 agent 说「在设备 X 上打开 example.com 并搜索 hivescale」即可；agent 会按
SKILL.md 的接入流程找到设备、开会话、下发并执行任务。多台设备各有一份设备客户端生成的
接入提示词，各自建独立会话。

### 多设备编队（fleet）

设备接入验证通过后用 `scripts/fleet.py add` 记入清单（`~/.hive-agent/fleet.json`），
新设备增量加入、同名更新、互不覆盖；之后按名称取票据即可操作对应设备：

```bash
# 1. 接入 dev-a（登录/建会话/provision/heartbeat 见 SKILL.md），然后记入清单
scripts/fleet.py add --name dev-a --net jgy --ags ags_x --ticket /tmp/hs-ticket-dev-a.json --kinds browser,exec
# 2. 接入 dev-b（新会话、新票据，增量加入）
scripts/fleet.py add --name dev-b --net jgy --ags ags_y --ticket /tmp/hs-ticket-dev-b.json --kinds exec
scripts/fleet.py list
# 3. 在 dev-a 上执行任务
T=$(scripts/fleet.py ticket dev-a); hivescale agent session observe --ticket-file "$T" --json
# 4. 在 dev-b 上执行任务
T=$(scripts/fleet.py ticket dev-b); hivescale agent session exec --ticket-file "$T" --cmd 'ls -la'
```

## 目录结构

```
device-control-skill/            # = skills/hivescale-agent/ 目录
├── SKILL.md                     # 主技能：心智模型 / 接入 / 设备清单 / 操作循环 / 边界
├── scripts/
│   └── fleet.py                 # 设备清单管理 CLI
├── references/
│   ├── command-reference.md     # 生命周期与纯命令速查 + Action IR
│   ├── errors-and-recovery.md   # 退出码、409 自愈、hitl 审批
│   └── capabilities.md          # 运行面能力矩阵 + System Prompt 片段
└── examples/
    └── browser-task.md          # 端到端示例
```

## 在线版本

- 技能主文件（原始 Markdown）：https://raw.githubusercontent.com/hivescale-net/device-control-skill/main/SKILL.md
- 仓库地址：https://github.com/hivescale-net/device-control-skill
- 全量文档（LLM 优化纯文本）：https://www.hivescale.cn/llms-full.txt

## 安全边界

- 支付/转账/MFA/系统安全变更为执行器本地硬拒绝，任何模式不可用。
- 破坏性命令（rm -rf /、mkfs、读 ~/.ssh 与 /etc/shadow 等）本地硬拒绝。
- hitl 网络的 R2 动作需独立人类 Owner/Manager 审批；AI 不得持有其凭证。
