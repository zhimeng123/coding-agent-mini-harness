# Harness执行轨迹追踪
import json
import datetime


def log_trace(node: str, event: str, details: dict[str, object]) -> None:
    timestamp = datetime.datetime.now(datetime.UTC).isoformat()

    trace_log = {
        "timestamp": timestamp,
        "node": node,
        "event": event,
        "details": details,
    }
    print(json.dumps(trace_log, ensure_ascii=False))
