"""The helper process: the only code that loads cua-driver. Run by the trial's own Python, never by Swift's.

One JSON request per line on stdin, one reply per line on stdout. Only five operations, background delivery always:
nothing here can bring a window forward, move the mouse, press real keys, start a program or use the clipboard.
It ends when stdin closes, so it never outlives Swift. Only the standard library and ``cua_driver``: Swift isn't importable.
"""

import asyncio
import json
import os
import sys

MAX_ELEMENTS = 400
READ_MS = 4000


def _row(e, holders=frozenset()):
    """One element (``holds``: it has something inside it), a password field's value left out here, before it leaves this process. A text field the driver
    can't classify (``is_password`` missing) counts as one."""
    role = e.get("role") or ""
    secret = bool(e.get("is_password")) or ("edit" in role.lower() and e.get("is_password") is None)
    return {"token": e.get("element_token"), "role": role, "label": e.get("label") or "",
            "value": None if secret else e.get("value"), "secret": secret, "enabled": e.get("enabled") is not False,
            "selected": e.get("selected"), "web": bool(e.get("in_web_content")),
            "holds": e.get("element_index") in holders}


async def _handle(driver, op, a):
    async def call(tool, **args):
        r = await driver.call_tool(tool, json.dumps(args))
        data = json.loads(r.structured_json or "{}")
        return r, data if isinstance(data, dict) else {}

    if op == "windows":
        r, data = await call("list_windows", on_screen_only=True)
        rows = [{"hwnd": w["window_id"], "pid": w["pid"], "exe": w["app_name"], "title": w["title"],
                 "z": w.get("z_index") or 0} for w in data.get("windows", [])]
        return {"ok": not r.is_error, "code": r.error_code, "windows": rows}
    where = {"pid": a["pid"], "window_id": a["hwnd"]}
    if op == "read":
        r, data = await call("get_window_state", **where, include_screenshot=False, tree_format="elements",
                             max_elements=MAX_ELEMENTS, timeout_ms=READ_MS)
        # The driver gives "empty" and "I can't say" alike, as no value: a draft's own text is in the rows under it.
        rows = data.get("elements", [])
        holders = {e.get("parent_index") for e in (*rows, *(data.get("observations") or ()))} - {None}
        return {"ok": not r.is_error, "code": r.error_code, "title": data.get("window_title"),
                "elements": [_row(e, holders) for e in rows], "truncated": bool(data.get("truncated"))}
    if op == "click":
        r, data = await call("click", **where, element_token=a["token"], delivery_mode="background")
    elif op == "type":
        r, data = await call("type_text", **where, element_token=a["token"], text=a["text"], literal=True,
                             delivery_mode="background")
    elif op == "fill":  # replaces the whole value: Swift sends it only for a field it has just read as empty
        r, data = await call("set_value", **where, element_token=a["token"], value=a["text"], delivery_mode="background")
    else:
        return {"ok": False, "code": "unknown_operation"}
    return {"ok": not r.is_error, "code": r.error_code, "effect": data.get("effect")}


async def main():
    # The library has no reporting code (report §1); off anyway, so a later version can't start quietly.
    os.environ.update(CUA_DRIVER_RS_TELEMETRY_ENABLED="0", DO_NOT_TRACK="1")
    import cua_driver

    driver = cua_driver.CuaDriver.create()
    loop = asyncio.get_running_loop()
    while line := await loop.run_in_executor(None, sys.stdin.buffer.readline):
        request = json.loads(line)
        try:
            reply = await _handle(driver, request["op"], request)
        except (cua_driver.DriverError, KeyError, ValueError) as exc:  # the class only: a message can hold screen content
            reply = {"ok": False, "code": type(exc).__name__}
        sys.stdout.buffer.write(json.dumps(reply).encode() + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    asyncio.run(main())
