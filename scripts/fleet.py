#!/usr/bin/env python3
"""HiveScale 设备清单（fleet）管理工具。

维护多设备编队清单文件 ``~/.hive-agent/fleet.json``（可用环境变量 ``HIVE_FLEET_FILE``
覆盖路径），支持"新设备增量加入"的产品语义：

- 新设备走一遍接入流程（新会话、新票据）后 ``add`` 追加条目；
- 同名设备重复接入 = 更新该条目（保留原 ``addedAt``）；
- 每次只读写目标设备条目，绝不删除/覆盖其他设备条目；
- 每台设备一个活跃会话，heartbeat 各自运行。

清单 schema::

    {"version": 1, "devices": [
      {"name": "dev-a", "netCode": "jgy", "machineId": 42, "hostname": "DEV-A",
       "agsCode": "ags_x", "ticket": "/tmp/hs-ticket-dev-a.json",
       "kinds": ["browser", "exec"], "addedAt": "2026-12-22T12:00:00+08:00"}
    ]}

用法示例::

    scripts/fleet.py add --name dev-a --net jgy --ags ags_x --ticket /tmp/hs-ticket-dev-a.json --kinds browser,exec
    scripts/fleet.py list
    T=$(scripts/fleet.py ticket dev-a); hivescale agent session observe --ticket-file "$T" --json

子命令::

    add --name <名称> --net <netCode> --ags <agsCode> --ticket <路径> --kinds browser,exec
        [--machine-id <n>] [--hostname <h>]
        同名则更新（保留 addedAt），否则追加。
    list            表格输出全部设备（NAME/NET/AGS/KINDS/TICKET/ADDED）
    show <名称>     单台 JSON
    ticket <名称>   仅输出票据路径（供 $(fleet.py ticket dev-a) 取用）
    remove <名称>   删除条目

仅依赖 Python 3 标准库（json/argparse/pathlib/datetime/os）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

FLEET_VERSION = 1
DEFAULT_FLEET_FILE = Path("~/.hive-agent/fleet.json")
ALLOWED_KINDS = ("browser", "exec", "desktop")


class FleetError(Exception):
    """可预期的用户/数据错误；以退出码 1 结束并把消息写到 stderr。"""


def fleet_file() -> Path:
    """清单文件路径：HIVE_FLEET_FILE 优先，默认 ~/.hive-agent/fleet.json，展开 ~。"""
    raw = os.environ.get("HIVE_FLEET_FILE")
    if raw:
        return Path(raw).expanduser()
    return DEFAULT_FLEET_FILE.expanduser()


def load_fleet() -> dict:
    """读取清单；文件不存在返回空清单，损坏则报明确错误（绝不静默清空重写）。"""
    path = fleet_file()
    if not path.exists():
        return {"version": FLEET_VERSION, "devices": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FleetError(
            f"清单文件损坏或不可读：{path}（{exc}）。"
            "请手工检查修复该文件后再试；不要直接删除覆盖，以免丢失其他设备条目。"
        ) from exc
    if not isinstance(data, dict) or not isinstance(data.get("devices"), list):
        raise FleetError(
            f"清单文件格式不正确（应为 {{\"version\": .., \"devices\": [..]}}）：{path}"
        )
    return data


def save_fleet(data: dict) -> None:
    """原子写入清单（临时文件 + rename），目录不存在则创建。"""
    path = fleet_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".fleet-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def find_device(data: dict, name: str):
    for dev in data["devices"]:
        if isinstance(dev, dict) and dev.get("name") == name:
            return dev
    return None


def require_device(data: dict, name: str) -> dict:
    dev = find_device(data, name)
    if dev is None:
        raise FleetError(f"设备不存在：{name}（用 fleet.py list 查看全部设备）")
    return dev


def parse_kinds(raw: str) -> list:
    """--kinds 逗号分隔解析为列表，逐项校验。"""
    parts = [p.strip().lower() for p in raw.split(",")]
    if not parts or any(p == "" for p in parts):
        raise FleetError(f"--kinds 格式不正确：{raw!r}（应为逗号分隔，如 browser,exec）")
    seen = []
    for kind in parts:
        if kind not in ALLOWED_KINDS:
            raise FleetError(
                f"--kinds 含不支持的类型 {kind!r}；可选：{','.join(ALLOWED_KINDS)}"
            )
        if kind not in seen:
            seen.append(kind)
    return seen


def require_text(value, flag: str) -> str:
    if value is None or not str(value).strip():
        raise FleetError(f"{flag} 不能为空")
    return str(value).strip()


def cmd_add(args) -> None:
    name = require_text(args.name, "--name")
    net = require_text(args.net, "--net")
    ags = require_text(args.ags, "--ags")
    hostname = require_text(args.hostname, "--hostname") if args.hostname else None
    ticket = str(Path(require_text(args.ticket, "--ticket")).expanduser())
    kinds = parse_kinds(args.kinds)

    data = load_fleet()
    existing = find_device(data, name)
    if existing is None:
        device = {"name": name, "netCode": net}
        if args.machine_id is not None:
            device["machineId"] = args.machine_id
        if hostname:
            device["hostname"] = hostname
        device.update(
            {
                "agsCode": ags,
                "ticket": ticket,
                "kinds": kinds,
                "addedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
        )
        data["devices"].append(device)
        print(f"added: {name}")
    else:
        # 同名重复接入 = 更新条目；保留原 addedAt 与未提供的可选字段，绝不影响其他条目。
        existing["netCode"] = net
        existing["agsCode"] = ags
        existing["ticket"] = ticket
        existing["kinds"] = kinds
        if args.machine_id is not None:
            existing["machineId"] = args.machine_id
        if hostname:
            existing["hostname"] = hostname
        print(f"updated: {name}")
    save_fleet(data)


def cmd_list(args) -> None:
    devices = load_fleet()["devices"]
    if not devices:
        print("（清单为空：暂无设备，用 fleet.py add 接入第一台）")
        return
    headers = ["NAME", "NET", "AGS", "KINDS", "TICKET", "ADDED"]
    rows = []
    for dev in devices:
        if not isinstance(dev, dict):
            raise FleetError(f"清单中存在非法条目：{dev!r}")
        rows.append(
            [
                str(dev.get("name", "")),
                str(dev.get("netCode", "")),
                str(dev.get("agsCode", "")),
                ",".join(str(k) for k in dev.get("kinds", [])),
                str(dev.get("ticket", "")),
                str(dev.get("addedAt", "")),
            ]
        )
    widths = [max(len(h), max(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(w) for h, w in zip(headers, widths))
    print(line)
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)))


def cmd_show(args) -> None:
    dev = require_device(load_fleet(), args.name)
    print(json.dumps(dev, ensure_ascii=False, indent=2))


def cmd_ticket(args) -> None:
    dev = require_device(load_fleet(), args.name)
    ticket = dev.get("ticket")
    if not ticket:
        raise FleetError(f"设备 {args.name} 的条目缺少票据路径（ticket 字段）")
    print(ticket)


def cmd_remove(args) -> None:
    name = require_text(args.name, "name")
    data = load_fleet()
    before = len(data["devices"])
    data["devices"] = [
        d for d in data["devices"] if not (isinstance(d, dict) and d.get("name") == name)
    ]
    if len(data["devices"]) == before:
        raise FleetError(f"设备不存在：{name}（未删除任何条目）")
    save_fleet(data)
    print(f"removed: {name}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fleet.py",
        description="HiveScale 设备清单（fleet）管理：多设备编队、新设备增量加入。",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="新增或更新一台设备（同名更新，保留 addedAt）")
    p_add.add_argument("--name", required=True, help="设备别名，清单内唯一，如 dev-a")
    p_add.add_argument("--net", required=True, help="网络 netCode，如 jgy")
    p_add.add_argument("--ags", required=True, help="agent 身份 agsCode，如 ags_x")
    p_add.add_argument("--ticket", required=True, help="会话票据文件路径（支持 ~）")
    p_add.add_argument(
        "--kinds",
        required=True,
        help="会话类型，逗号分隔：browser,exec,desktop",
    )
    p_add.add_argument("--machine-id", type=int, default=None, help="机器 ID（可选）")
    p_add.add_argument("--hostname", default=None, help="主机名（可选）")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="表格输出全部设备")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="单台设备 JSON")
    p_show.add_argument("name", help="设备名称")
    p_show.set_defaults(func=cmd_show)

    p_ticket = sub.add_parser("ticket", help="仅输出设备票据路径（供 $(...) 取用）")
    p_ticket.add_argument("name", help="设备名称")
    p_ticket.set_defaults(func=cmd_ticket)

    p_remove = sub.add_parser("remove", help="删除设备条目")
    p_remove.add_argument("name", help="设备名称")
    p_remove.set_defaults(func=cmd_remove)

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except FleetError as exc:
        print(f"fleet: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
