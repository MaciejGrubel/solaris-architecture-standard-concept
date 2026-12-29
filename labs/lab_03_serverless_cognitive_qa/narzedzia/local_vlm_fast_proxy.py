#!/usr/bin/env python3
"""
local_vlm_fast_proxy.py
Lekki, bezstanowy adapter OpenAI-compatible dla lokalnego silnika Ollama (127.0.0.1:18896).

Cel:
  1. Wymusza wyłączenie długiego trybu `thinking` (`think: false` / `reasoning_effort: "none"`
     dla `/api/chat` Ollamy), dzięki czemu modele wizyjne takie jak `qwen3.8:27b` lub `gemma4:31b`
     odpowiadają w kilka sekund czystym tekstem/JSON gotowym dla Midscene.js i Browser-Use.
  2. Oczyszcza ewentualne prefiksy `<think>...</think>` z odpowiedzi `content`.
  3. Zlicza liczbę wywołań, tokenów i czas odpowiedzi przy koszcie $0.00 (wyłącznie lokalny GPU).
  4. Brak zależności zewnętrznych (100% Python 3 stdlib).
"""
from __future__ import annotations

import argparse
import json
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

THINK_TAG_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)


def strip_think_blocks(text: str) -> str:
    if not text:
        return ""
    cleaned = THINK_TAG_RE.sub("", text).strip()
    if "<think>" in cleaned.lower():
        cleaned = re.split(r"<think>", cleaned, flags=re.IGNORECASE)[0].strip()
    return cleaned


def _extract_text_and_images(content: Any) -> Tuple[str, List[str]]:
    """Konwertuje strukturę content OpenAI (str lub lista części z image_url) na (text, base64_images)."""
    if content is None:
        return "", []
    if isinstance(content, str):
        return content, []
    if isinstance(content, list):
        texts: List[str] = []
        images: List[str] = []
        for part in content:
            if not isinstance(part, dict):
                texts.append(str(part))
                continue
            ptype = part.get("type")
            if ptype == "text":
                texts.append(str(part.get("text") or ""))
            elif ptype == "image_url":
                img_obj = part.get("image_url") or {}
                url = img_obj.get("url") if isinstance(img_obj, dict) else str(img_obj)
                if isinstance(url, str) and url.startswith("data:"):
                    if "," in url:
                        images.append(url.split(",", 1)[1].strip())
                elif isinstance(url, str) and url:
                    # Fallback dla surowego base64
                    images.append(url.strip())
        return "\n".join(t for t in texts if t), images
    return str(content), []


def convert_openai_to_ollama_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    converted: List[Dict[str, Any]] = []
    for msg in messages:
        role = str(msg.get("role") or "user")
        if role == "developer":
            role = "system"
        text, images = _extract_text_and_images(msg.get("content"))
        item: Dict[str, Any] = {"role": role, "content": text}
        if images:
            item["images"] = images
        if role == "tool" and msg.get("name"):
            item["tool_name"] = str(msg["name"])
        raw_tcs = msg.get("tool_calls")
        if isinstance(raw_tcs, list) and raw_tcs:
            ollama_tcs: List[Dict[str, Any]] = []
            for tc in raw_tcs:
                fn = (tc.get("function") if isinstance(tc, dict) else None) or {}
                fn_name = str(fn.get("name") or "")
                fn_args = fn.get("arguments")
                if isinstance(fn_args, str):
                    try:
                        parsed_args = json.loads(fn_args)
                    except json.JSONDecodeError:
                        parsed_args = {"raw": fn_args}
                elif isinstance(fn_args, dict):
                    parsed_args = fn_args
                else:
                    parsed_args = {}
                if fn_name:
                    ollama_tcs.append({"function": {"name": fn_name, "arguments": parsed_args}})
            if ollama_tcs:
                item["tool_calls"] = ollama_tcs
        converted.append(item)
    return converted


class ProxyStats:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests = 0
        self.errors = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_latency_ms = 0.0
        self.last_model: Optional[str] = None

    def record(self, model: str, latency_ms: float, p_tok: int, c_tok: int, is_error: bool = False) -> None:
        with self._lock:
            self.requests += 1
            if is_error:
                self.errors += 1
            self.prompt_tokens += p_tok
            self.completion_tokens += c_tok
            self.total_latency_ms += latency_ms
            self.last_model = model

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "requests": self.requests,
                "errors": self.errors,
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
                "total_latency_ms": round(self.total_latency_ms, 1),
                "avg_latency_ms": round(self.total_latency_ms / self.requests, 1) if self.requests else 0.0,
                "last_model": self.last_model,
                "estimated_cost_usd": 0.0,
            }


def create_handler(
    ollama_base: str,
    default_model: str,
    timeout_sec: int,
    stats: ProxyStats,
    disable_think: bool = True,
):
    ollama_chat_url = ollama_base.rstrip("/") + "/api/chat"
    ollama_tags_url = ollama_base.rstrip("/") + "/api/tags"

    class LocalVlmProxyHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A002
            # Cichy serwer bez zaśmiecania stdout
            return

        def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/health") or self.path.startswith("/stats"):
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "ollama_base": ollama_base,
                        "default_model": default_model,
                        "disable_think": disable_think,
                        "stats": stats.snapshot(),
                    },
                )
                return

            if self.path.startswith("/v1/models") or self.path.startswith("/models"):
                try:
                    with urllib.request.urlopen(ollama_tags_url, timeout=5) as resp:
                        tags = json.loads(resp.read().decode("utf-8"))
                    models = [
                        {
                            "id": m.get("name"),
                            "object": "model",
                            "created": int(time.time()),
                            "owned_by": "local-ollama",
                        }
                        for m in (tags.get("models") or [])
                    ]
                    self._send_json(200, {"object": "list", "data": models})
                except Exception as exc:
                    self._send_json(502, {"error": {"message": str(exc)}})
                return

            self._send_json(404, {"error": {"message": f"Unknown path: {self.path}"}})

        def do_POST(self) -> None:  # noqa: N802
            if not self.path.startswith("/v1/chat/completions") and not self.path.startswith("/chat/completions"):
                self._send_json(404, {"error": {"message": f"Unknown POST path: {self.path}"}})
                return

            length = int(self.headers.get("Content-Length") or "0")
            body_raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(body_raw.decode("utf-8"))
            except json.JSONDecodeError as exc:
                self._send_json(400, {"error": {"message": f"Invalid JSON: {exc}"}})
                return

            req_model = str(body.get("model") or default_model).strip() or default_model
            messages = body.get("messages") or []
            ollama_msgs = convert_openai_to_ollama_messages(messages)

            options: Dict[str, Any] = {}
            if body.get("temperature") is not None:
                options["temperature"] = float(body["temperature"])
            if body.get("top_p") is not None:
                options["top_p"] = float(body["top_p"])
            max_tok = body.get("max_tokens") or body.get("max_completion_tokens")
            if max_tok is not None:
                options["num_predict"] = int(max_tok)
            else:
                options["num_predict"] = 1024
            options.setdefault("num_ctx", 16384)

            ollama_payload: Dict[str, Any] = {
                "model": req_model,
                "messages": ollama_msgs,
                "stream": False,
                "options": options,
                "keep_alive": "10m",
            }
            if disable_think:
                ollama_payload["think"] = False

            # Obsługa wymuszenia JSON (response_format)
            resp_fmt = body.get("response_format")
            if isinstance(resp_fmt, dict):
                rf_type = resp_fmt.get("type")
                if rf_type == "json_object":
                    ollama_payload["format"] = "json"
                elif rf_type == "json_schema" and isinstance(resp_fmt.get("json_schema"), dict):
                    schema = resp_fmt["json_schema"].get("schema")
                    if isinstance(schema, dict):
                        ollama_payload["format"] = schema
                    else:
                        ollama_payload["format"] = "json"

            # Forward native tools tylko jeśli istnieją
            tools = body.get("tools")
            if isinstance(tools, list) and tools:
                ollama_payload["tools"] = tools

            started = time.monotonic()
            req_bytes = json.dumps(ollama_payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                ollama_chat_url,
                data=req_bytes,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                    ollama_resp = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                err_txt = exc.read().decode("utf-8", errors="replace")[:500]
                latency_ms = (time.monotonic() - started) * 1000.0
                stats.record(req_model, latency_ms, 0, 0, is_error=True)
                self._send_json(exc.code, {"error": {"message": f"Ollama HTTP {exc.code}: {err_txt}"}})
                return
            except Exception as exc:
                latency_ms = (time.monotonic() - started) * 1000.0
                stats.record(req_model, latency_ms, 0, 0, is_error=True)
                self._send_json(502, {"error": {"message": f"Ollama error: {exc}"}})
                return

            latency_ms = (time.monotonic() - started) * 1000.0
            msg_out = ollama_resp.get("message") or {}
            content_out = strip_think_blocks(str(msg_out.get("content") or ""))
            p_tok = int(ollama_resp.get("prompt_eval_count") or 0)
            c_tok = int(ollama_resp.get("eval_count") or 0)
            stats.record(req_model, latency_ms, p_tok, c_tok, is_error=False)

            openai_msg: Dict[str, Any] = {
                "role": "assistant",
                "content": content_out,
            }
            raw_tool_calls = msg_out.get("tool_calls")
            finish_reason = "stop"
            if isinstance(raw_tool_calls, list) and raw_tool_calls:
                norm_calls = []
                for idx, tc in enumerate(raw_tool_calls):
                    fn = tc.get("function") or {}
                    args = fn.get("arguments")
                    if not isinstance(args, str):
                        args = json.dumps(args if args is not None else {}, ensure_ascii=False)
                    norm_calls.append(
                        {
                            "id": f"call_{int(time.time() * 1000)}_{idx}",
                            "type": "function",
                            "function": {
                                "name": str(fn.get("name") or ""),
                                "arguments": args,
                            },
                        }
                    )
                openai_msg["tool_calls"] = norm_calls
                finish_reason = "tool_calls"

            completion_id = f"chatcmpl-local-{int(time.time() * 1000)}"
            created_ts = int(time.time())

            if body.get("stream"):
                # Minimalny streaming SSE zgodny z klientami OpenAI
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                delta_payload = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created_ts,
                    "model": req_model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": openai_msg,
                            "finish_reason": None,
                        }
                    ],
                }
                end_payload = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created_ts,
                    "model": req_model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {},
                            "finish_reason": finish_reason,
                        }
                    ],
                }
                self.wfile.write(f"data: {json.dumps(delta_payload, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.write(f"data: {json.dumps(end_payload, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                return

            resp_payload = {
                "id": completion_id,
                "object": "chat.completion",
                "created": created_ts,
                "model": req_model,
                "choices": [
                    {
                        "index": 0,
                        "message": openai_msg,
                        "finish_reason": finish_reason,
                    }
                ],
                "usage": {
                    "prompt_tokens": p_tok,
                    "completion_tokens": c_tok,
                    "total_tokens": p_tok + c_tok,
                },
            }
            self._send_json(200, resp_payload)

    return LocalVlmProxyHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Lokalny adapter VLM OpenAI-compatible -> Ollama (think=false)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18896)
    parser.add_argument("--ollama-base", default="http://127.0.0.1:11434")
    parser.add_argument("--default-model", default="qwen3.8:27b")
    parser.add_argument("--timeout-sec", type=int, default=120)
    parser.add_argument("--allow-think", action="store_true", help="Nie wyłączaj trybu think w Ollamie")
    args = parser.parse_args()

    stats = ProxyStats()
    handler = create_handler(
        ollama_base=args.ollama_base,
        default_model=args.default_model,
        timeout_sec=args.timeout_sec,
        stats=stats,
        disable_think=not args.allow_think,
    )
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(
        f"[local_vlm_fast_proxy] listening on http://{args.host}:{args.port} "
        f"-> {args.ollama_base} (model={args.default_model}, think={not args.allow_think})",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
