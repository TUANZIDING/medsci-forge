"""Minimal MCP stdio handshake and empty tools capability."""
import json
import sys


def main():
    for line in sys.stdin:
        try:
            message = json.loads(line)
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
                raise ValueError("invalid request")
        except (ValueError, TypeError) as exc:
            code = -32700 if isinstance(exc, json.JSONDecodeError) else -32600
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": code, "message": str(exc)}}), flush=True)
            continue
        if "id" not in message:
            continue
        methods = {"initialize": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                                  "serverInfo": {"name": "medsci-forge", "version": "0.1.0"}},
                   "tools/list": {"tools": []}, "ping": {}}
        response = {"jsonrpc": "2.0", "id": message["id"]}
        if message["method"] in methods:
            response["result"] = methods[message["method"]]
        else:
            response["error"] = {"code": -32601, "message": "Method not found"}
        print(json.dumps(response), flush=True)
