import asyncio
import json
import sys
from time import perf_counter
from uuid import uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent.memory import focus, recent, remember
from agent.mock import simulate
from db.database import ROOT, folder


async def turn(text, mid=None, online=False, action=None, on_tool=None):
    env = {
        "MEET_DATA": str(folder().resolve()),
        "PYTHONUTF8": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MEET_TURN": uuid4().hex,
    }
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "mcp_server.server"], cwd=str(ROOT), env=env
    )
    trace = []
    history = recent(mid) if mid else []
    last = focus(history)
    allowed = (
        {"preview_meeting"}
        if not mid
        else {
            "update_task",
            "list_tasks",
            "check_conflicts",
            "get_statistics",
            "export_report",
        }
    )
    if action:
        allowed = {name for name, args in action}
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        tools = (await session.list_tools()).tools
        schemas = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.inputSchema,
                },
            }
            for t in tools
            if t.name in allowed
        ]

        async def call(name, args=None):
            nonlocal mid
            args = dict(args or {})
            if len(trace) >= 8 or name not in allowed:
                raise ValueError("工具未授权或已达8次上限")
            if name == "preview_meeting":
                if mid:
                    raise ValueError("已有草稿")
            else:
                args["meeting_id"] = mid
            record = {
                "name": name,
                "args": {
                    k: v for k, v in args.items() if k not in ("raw_text", "tasks")
                },
                "ok": False,
            }
            trace.append(record)
            if on_tool:
                on_tool(name, len(trace))
            start = perf_counter()
            try:
                response = await asyncio.wait_for(
                    session.call_tool(name, args), timeout=30
                )
            finally:
                record["ms"] = round((perf_counter() - start) * 1000)
            if response.isError:
                record["result"] = response.content[0].text
                raise ValueError(record["result"])
            result = response.structuredContent or json.loads(response.content[0].text)
            record.update(ok=True, result=result)
            if name == "preview_meeting":
                mid = result["meeting_id"]
                allowed.add("check_conflicts")
            return result

        error = False
        try:
            if action:
                for name, args in action:
                    await call(name, args)
                answer = "已执行 · " + text
            elif online:
                from agent.llm import converse

                answer = await converse(call, schemas, text, mid, history, last)
            else:
                answer = await simulate(call, text, mid, last)
        except Exception as exc:  # noqa: BLE001 - delimit one agent turn and retain its partial tool log
            error = True
            reason = (
                str(exc)
                if isinstance(exc, ValueError)
                else type(exc).__name__ + "，请检查网络、模型名和密钥"
            )
            answer = f"执行中断 · {reason}。请核对已完成的操作后再重试。"
    if mid:
        remember(mid, text, answer, trace)
    return mid, answer, trace, error


def run(*args, **kwargs):
    return asyncio.run(turn(*args, **kwargs))
