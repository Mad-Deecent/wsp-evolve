"""Offline unit & concurrency tests for the decoupled cartridge routing proxy (`wsp proxy`)."""
from __future__ import annotations

import http.server
import json
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
import torch
import yaml
from safetensors.torch import save_file

from wsp_evolve.proxy import (
    BackendConfig,
    CartridgeProxyServer,
    CartridgeResolver,
    CartridgeSecurityError,
    ProxyConfig,
    RouteSpec,
    load_proxy_config,
    validate_cartridge_dir,
)


def _make_dummy_cartridge(directory: Path, marker: str = "v1") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    save_file({"base_model.model.layer.0.lora_A.weight": torch.zeros((4, 8), dtype=torch.float16)}, str(directory / "adapter_model.safetensors"))
    (directory / "adapter_config.json").write_text(
        json.dumps({"r": 4, "lora_alpha": 4, "marker": marker}), encoding="utf-8"
    )
    return directory


class _MockVLLM:
    """Thread-safe mock multi-LoRA vLLM server supporting load/unload/models/chat/SSE."""

    def __init__(
        self,
        *,
        base_model: str = "mock-base-1.5b",
        load_delay_s: float = 0.0,
        stream_gate: threading.Event | None = None,
        stream_started: threading.Event | None = None,
    ) -> None:
        self.base_model = base_model
        self.load_delay_s = load_delay_s
        self.stream_gate = stream_gate
        self.stream_started = stream_started
        self.lock = threading.Lock()
        self.loaded: dict[str, str] = {}
        self.load_calls: list[str] = []
        self.unload_calls: list[str] = []
        self.events: list[tuple[str, str]] = []
        self.chat_models: list[str] = []
        self.seen_auth: list[str | None] = []
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        assert self._server is not None
        return f"http://127.0.0.1:{self._server.server_address[1]}/v1"

    def __enter__(self) -> _MockVLLM:
        mock = self

        class _H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _reply(self, code: int, payload: dict[str, Any]) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                if self.path.rstrip("/") == "/v1/models":
                    with mock.lock:
                        data = [{"id": mock.base_model}] + [{"id": k} for k in sorted(mock.loaded)]
                    self._reply(200, {"object": "list", "data": data})
                    return
                self._reply(404, {"error": "not found"})

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                path = self.path.rstrip("/")
                if path == "/v1/load_lora_adapter":
                    name = body["lora_name"]
                    if mock.load_delay_s > 0:
                        time.sleep(mock.load_delay_s)
                    with mock.lock:
                        mock.loaded[name] = body["lora_path"]
                        mock.load_calls.append(name)
                        mock.events.append(("load", name))
                    self._reply(200, {"status": "loaded", "lora_name": name})
                    return
                if path == "/v1/unload_lora_adapter":
                    name = body["lora_name"]
                    with mock.lock:
                        mock.loaded.pop(name, None)
                        mock.unload_calls.append(name)
                        mock.events.append(("unload", name))
                    self._reply(200, {"status": "unloaded", "lora_name": name})
                    return
                if path == "/v1/chat/completions":
                    model = body.get("model", "")
                    with mock.lock:
                        mock.chat_models.append(model)
                        mock.seen_auth.append(self.headers.get("Authorization"))
                        if model != mock.base_model and model not in mock.loaded:
                            self._reply(404, {"error": f"model {model} not loaded"})
                            return
                    if body.get("stream"):
                        self.send_response(200)
                        self.send_header("Content-Type", "text/event-stream")
                        self.send_header("Connection", "close")
                        self.end_headers()
                        self.wfile.write(
                            f'data: {json.dumps({"model": model, "choices": [{"delta": {"content": "part1"}}]})}\n\n'.encode()
                        )
                        self.wfile.flush()
                        if mock.stream_started is not None:
                            mock.stream_started.set()
                        if mock.stream_gate is not None:
                            mock.stream_gate.wait(timeout=5)
                        self.wfile.write(
                            f'data: {json.dumps({"model": model, "choices": [{"delta": {"content": "part2"}}]})}\n\n'.encode()
                        )
                        self.wfile.write(b"data: [DONE]\n\n")
                        self.wfile.flush()
                        with mock.lock:
                            mock.events.append(("stream_done", model))
                        return
                    self._reply(
                        200,
                        {
                            "model": model,
                            "choices": [{"message": {"content": f"ok:{model}"}}],
                            "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
                        },
                    )
                    return
                self._reply(404, {"error": f"unknown path {path}"})

            def log_message(self, format: str, *args: object) -> None:
                return None

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        del exc
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


def _http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> tuple[int, dict[str, Any], dict[str, str]]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8")), dict(resp.headers.items())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw), dict(exc.headers.items())


def _http_get_json(url: str) -> tuple[int, dict[str, Any]]:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_cold_miss_single_load_under_concurrency(tmp_path: Path) -> None:
    cart_dir = _make_dummy_cartridge(tmp_path / "cart_a", marker="a")
    resolver = CartridgeResolver(tmp_path / "cache")
    with _MockVLLM(load_delay_s=0.1) as backend:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(BackendConfig(url=backend.url, api_key="bk-secret", max_loras=4),),
            routes={"role/explorer": RouteSpec(name="role/explorer", path=str(cart_dir))},
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            def _call(_: int) -> tuple[int, dict[str, Any]]:
                code, body, _ = _http_post_json(
                    f"{proxy.url}/chat/completions",
                    {"model": "role/explorer", "messages": [{"role": "user", "content": "hi"}]},
                    headers={"Authorization": "Bearer client-token-should-be-stripped"},
                )
                return code, body

            with ThreadPoolExecutor(max_workers=8) as ex:
                results = list(ex.map(_call, range(8)))

            assert all(code == 200 for code, _ in results)
            assert len(backend.load_calls) == 1
            assert backend.seen_auth == ["Bearer bk-secret"] * 8
            _, slots = _http_get_json(f"{proxy.admin_url}/admin/slots")
            assert slots["pool"]["misses"] == 1
            assert slots["pool"]["hits"] == 7


def test_lru_eviction_respects_inflight_requests(tmp_path: Path) -> None:
    c1 = _make_dummy_cartridge(tmp_path / "c1", marker="1")
    c2 = _make_dummy_cartridge(tmp_path / "c2", marker="2")
    c3 = _make_dummy_cartridge(tmp_path / "c3", marker="3")
    started = threading.Event()
    release = threading.Event()
    resolver = CartridgeResolver(tmp_path / "cache")
    with _MockVLLM(stream_started=started, stream_gate=release) as backend:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(BackendConfig(url=backend.url, max_loras=2),),
            routes={
                "r1": RouteSpec(name="r1", path=str(c1)),
                "r2": RouteSpec(name="r2", path=str(c2)),
                "r3": RouteSpec(name="r3", path=str(c3)),
            },
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            # Start slow stream on r1 (occupies slot 0 with inflight=1).
            def _stream_r1() -> str:
                req = urllib.request.Request(
                    f"{proxy.url}/chat/completions",
                    data=json.dumps({"model": "r1", "stream": True, "messages": []}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    return resp.read().decode("utf-8")

            with ThreadPoolExecutor(max_workers=2) as ex:
                fut_r1 = ex.submit(_stream_r1)
                assert started.wait(timeout=5)

                # Fill slot 1 with idle r2.
                code2, _, _ = _http_post_json(
                    f"{proxy.url}/chat/completions", {"model": "r2", "messages": []}
                )
                assert code2 == 200

                # Request r3: must evict idle r2 (NOT active r1 even though r1 is older!).
                code3, _, _ = _http_post_json(
                    f"{proxy.url}/chat/completions", {"model": "r3", "messages": []}
                )
                assert code3 == 200
                r2_lora = resolver.resolve(cfg.routes["r2"]).lora_name
                r1_lora = resolver.resolve(cfg.routes["r1"]).lora_name
                assert backend.unload_calls == [r2_lora]
                assert r1_lora in backend.loaded

                # Start stream on r3 so BOTH slots are active, then try r2 -> 429 Retry-After: 1.
                started3 = threading.Event()
                backend.stream_started = started3

                def _stream_r3() -> str:
                    req = urllib.request.Request(
                        f"{proxy.url}/chat/completions",
                        data=json.dumps({"model": "r3", "stream": True, "messages": []}).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        return resp.read().decode("utf-8")

                fut_r3 = ex.submit(_stream_r3)
                assert started3.wait(timeout=5)

                code_busy, busy_body, busy_hdrs = _http_post_json(
                    f"{proxy.url}/chat/completions", {"model": "r2", "messages": []}
                )
                assert code_busy == 429
                assert busy_body["error"]["type"] == "slots_busy"
                assert busy_hdrs.get("Retry-After") == "1"

                release.set()
                assert "part2" in fut_r1.result()
                assert "part2" in fut_r3.result()


def test_security_gate_rejects_pickle_symlinks_and_oversized(tmp_path: Path) -> None:
    # Pickle artifact rejected
    d_pkl = _make_dummy_cartridge(tmp_path / "d_pkl")
    (d_pkl / "pytorch_model.bin").write_bytes(b"pickle")
    with pytest.raises(CartridgeSecurityError, match="Forbidden pickle"):
        validate_cartridge_dir(d_pkl)

    # Symlink rejected
    d_sym = _make_dummy_cartridge(tmp_path / "d_sym")
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    (d_sym / "wsp_metadata.json").symlink_to(outside)
    with pytest.raises(CartridgeSecurityError, match="Symlink forbidden"):
        validate_cartridge_dir(d_sym)

    # Oversized file rejected
    d_big = _make_dummy_cartridge(tmp_path / "d_big")
    with pytest.raises(CartridgeSecurityError, match="exceeds size cap"):
        validate_cartridge_dir(d_big, max_cartridge_bytes=16)

    # Missing required adapter_config.json rejected
    d_miss = tmp_path / "d_miss"
    d_miss.mkdir()
    save_file({"a": torch.zeros((2, 2))}, str(d_miss / "adapter_model.safetensors"))
    with pytest.raises(CartridgeSecurityError, match="missing required files"):
        validate_cartridge_dir(d_miss)

    # Subdirectory rejected
    d_sub = _make_dummy_cartridge(tmp_path / "d_sub")
    (d_sub / "nested").mkdir()
    with pytest.raises(CartridgeSecurityError, match="Subdirectory forbidden"):
        validate_cartridge_dir(d_sub)


def test_admin_swap_zero_drop_mid_sse_stream(tmp_path: Path) -> None:
    c_v1 = _make_dummy_cartridge(tmp_path / "v1", marker="v1")
    c_v2 = _make_dummy_cartridge(tmp_path / "v2", marker="v2")
    started = threading.Event()
    release = threading.Event()
    resolver = CartridgeResolver(tmp_path / "cache")
    v1_lora = resolver.resolve(RouteSpec(name="role/explorer", path=str(c_v1))).lora_name
    v2_lora = resolver.resolve(RouteSpec(name="role/explorer", path=str(c_v2))).lora_name

    with _MockVLLM(stream_started=started, stream_gate=release) as backend:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(BackendConfig(url=backend.url, max_loras=2),),
            routes={"role/explorer": RouteSpec(name="role/explorer", path=str(c_v1))},
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            def _stream_v1() -> str:
                req = urllib.request.Request(
                    f"{proxy.url}/chat/completions",
                    data=json.dumps({"model": "role/explorer", "stream": True, "messages": []}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    return resp.read().decode("utf-8")

            with ThreadPoolExecutor(max_workers=2) as ex:
                fut = ex.submit(_stream_v1)
                assert started.wait(timeout=5)

                # Swap route mid-stream from v1 -> v2.
                sw_code, sw_body, _ = _http_post_json(
                    f"{proxy.admin_url}/admin/swap",
                    {"route": "role/explorer", "path": str(c_v2)},
                )
                assert sw_code == 200
                assert sw_body["swapped"] is True
                assert sw_body["old_lora"] == v1_lora
                assert sw_body["new_lora"] == v2_lora
                # v1 must NOT be unloaded while SSE stream is active!
                assert sw_body["unloaded_immediately_on"] == []
                assert v1_lora not in backend.unload_calls

                # New request immediately routes to v2 while v1 stream is still open.
                c_new, b_new, _ = _http_post_json(
                    f"{proxy.url}/chat/completions",
                    {"model": "role/explorer", "messages": []},
                )
                assert c_new == 200
                assert b_new["model"] == v2_lora

                # Now let v1 finish cleanly.
                release.set()
                stream_text = fut.result()
                assert "part1" in stream_text and "part2" in stream_text
                # Wait briefly for release() hook to issue unload.
                deadline = time.monotonic() + 2.0
                while v1_lora not in backend.unload_calls and time.monotonic() < deadline:
                    time.sleep(0.02)

            assert v1_lora in backend.unload_calls
            idx_done = backend.events.index(("stream_done", v1_lora))
            idx_unload = backend.events.index(("unload", v1_lora))
            assert idx_done < idx_unload


def test_sticky_replica_affinity(tmp_path: Path) -> None:
    ca = _make_dummy_cartridge(tmp_path / "ca", marker="a")
    cb = _make_dummy_cartridge(tmp_path / "cb", marker="b")
    resolver = CartridgeResolver(tmp_path / "cache")
    with _MockVLLM() as b0, _MockVLLM() as b1:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(
                BackendConfig(url=b0.url, max_loras=2),
                BackendConfig(url=b1.url, max_loras=2),
            ),
            routes={
                "role/a": RouteSpec(name="role/a", path=str(ca)),
                "role/b": RouteSpec(name="role/b", path=str(cb)),
            },
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            for _ in range(3):
                code, _, _ = _http_post_json(f"{proxy.url}/chat/completions", {"model": "role/a", "messages": []})
                assert code == 200
            # role/a stays pinned to b0 (1 load total).
            assert len(b0.load_calls) == 1
            assert len(b1.load_calls) == 0
            assert len(b0.chat_models) == 3

            # Cold role/b spreads to b1 (fewer loaded slots).
            code, _, _ = _http_post_json(f"{proxy.url}/chat/completions", {"model": "role/b", "messages": []})
            assert code == 200
            assert len(b1.load_calls) == 1


def test_recipe_lazy_compile_and_mount(tmp_path: Path) -> None:
    # Build tiny synthetic SVD basis matching cache_donor_basis() output schema.
    basis_dir = tmp_path / "bases" / "toy_donor"
    basis_dir.mkdir(parents=True)
    key = "model.layers.0.self_attn.q_proj.weight"
    U = torch.eye(8, 4, dtype=torch.float32)
    S = torch.tensor([1.0, 0.5, 0.25, 0.1], dtype=torch.float32)
    Vh = torch.eye(4, 8, dtype=torch.float32)
    save_file(
        {f"{key}::U": U, f"{key}::S": S, f"{key}::Vh": Vh},
        str(basis_dir / "svd_basis.safetensors"),
    )
    (basis_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "2.0",
                "arch_family": "qwen2",
                "base_id": "mock-base-1.5b",
                "ref_id": "toy/donor",
                "max_rank": 4,
                "basis_dtype": "fp32",
                "config_check": {},
                "keys": [key],
                "per_key": {key: {"shape": [8, 8], "rank": 4, "energy_captured": 1.0, "delta_fro": 1.15}},
            }
        ),
        encoding="utf-8",
    )

    recipe_path = tmp_path / "toy_recipe.yaml"
    recipe_path.write_text(
        yaml.safe_dump(
            {
                "schema_version": "wsp-recipe/v1",
                "slug": "toy/lazy-r4",
                "title": "Toy Lazy Test",
                "description": "Synthetic lazy recipe build test.",
                "base_model": {"model_id": "mock-base-1.5b", "arch": "qwen2", "num_layers": 1},
                "max_rank": 4,
                "global_alpha": 1.0,
                "lora_dtype": "fp16",
                "donors": [
                    {
                        "name": "toy_donor",
                        "model_id": "toy/donor",
                        "weight": 1.0,
                        "band_weights": {"0:2": 1.0},
                        "layer_profile": "uniform",
                        "module_weights": {"attn": 1.0, "mlp": 1.0},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    resolver = CartridgeResolver(tmp_path / "cache", bases_dir=tmp_path / "bases", device="cpu")
    with _MockVLLM() as backend:
        cfg_file = tmp_path / "routes.yaml"
        cfg_file.write_text(
            yaml.safe_dump(
                {
                    "base_model": "mock-base-1.5b",
                    "backends": [{"url": backend.url, "max_loras": 2}],
                    "routes": {"role/toy": {"recipe": "./toy_recipe.yaml"}},
                }
            ),
            encoding="utf-8",
        )
        cfg = load_proxy_config(cfg_file)
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            code, body, _ = _http_post_json(
                f"{proxy.url}/chat/completions", {"model": "role/toy", "messages": []}
            )
            assert code == 200
            assert body["model"].startswith("role-toy-")
            assert len(backend.load_calls) == 1


def test_admin_listener_rejects_non_loopback_by_default(tmp_path: Path) -> None:
    resolver = CartridgeResolver(tmp_path / "cache")
    cfg = ProxyConfig(
        base_model="mock-base-1.5b",
        backends=(BackendConfig(url="http://127.0.0.1:9999/v1"),),
    )
    with pytest.raises(ValueError, match="non-loopback"):
        CartridgeProxyServer(cfg, resolver, admin_host="0.0.0.0")
    with pytest.raises(ValueError, match="admin_token"):
        CartridgeProxyServer(cfg, resolver, admin_host="0.0.0.0", allow_remote_admin=True)


def test_admin_csrf_host_content_type_and_token_guards(tmp_path: Path) -> None:
    c1 = _make_dummy_cartridge(tmp_path / "c1", marker="1")
    c2 = _make_dummy_cartridge(tmp_path / "c2", marker="2")
    resolver = CartridgeResolver(tmp_path / "cache")
    with _MockVLLM() as backend:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(BackendConfig(url=backend.url, max_loras=2),),
            routes={"role/a": RouteSpec(name="role/a", path=str(c1))},
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0, admin_token="adm-secret") as proxy:
            # Missing bearer token -> 401
            code, _, _ = _http_post_json(
                f"{proxy.admin_url}/admin/swap",
                {"route": "role/a", "path": str(c2)},
            )
            assert code == 401

            # Cross-origin CSRF header -> 403
            code, _, _ = _http_post_json(
                f"{proxy.admin_url}/admin/swap",
                {"route": "role/a", "path": str(c2)},
                headers={"Authorization": "Bearer adm-secret", "Origin": "https://evil.example"},
            )
            assert code == 403

            # Disallowed Host header (DNS rebinding) -> 403
            code, _, _ = _http_post_json(
                f"{proxy.admin_url}/admin/swap",
                {"route": "role/a", "path": str(c2)},
                headers={"Authorization": "Bearer adm-secret", "Host": "rebind.evil.example"},
            )
            assert code == 403

            # Non-JSON Content-Type -> 415
            req = urllib.request.Request(
                f"{proxy.admin_url}/admin/swap",
                data=json.dumps({"route": "role/a", "path": str(c2)}).encode(),
                headers={"Authorization": "Bearer adm-secret", "Content-Type": "text/plain"},
                method="POST",
            )
            with pytest.raises(urllib.error.HTTPError) as exc:
                urllib.request.urlopen(req, timeout=5)
            assert exc.value.code == 415

            # Valid request succeeds
            code, body, _ = _http_post_json(
                f"{proxy.admin_url}/admin/swap",
                {"route": "role/a", "path": str(c2)},
                headers={"Authorization": "Bearer adm-secret"},
            )
            assert code == 200 and body["swapped"] is True


def test_security_gate_rejects_fifo_and_outside_allowed_roots(tmp_path: Path) -> None:
    import os

    d_fifo = tmp_path / "d_fifo"
    d_fifo.mkdir()
    os.mkfifo(d_fifo / "adapter_model.safetensors")
    (d_fifo / "adapter_config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(CartridgeSecurityError, match="Non-regular file"):
        validate_cartridge_dir(d_fifo)

    allowed = tmp_path / "allowed"
    outside = _make_dummy_cartridge(tmp_path / "outside")
    allowed.mkdir()
    with pytest.raises(CartridgeSecurityError, match="outside allowed_local_roots"):
        validate_cartridge_dir(outside, allowed_roots=(allowed,))


def test_github_uri_traversal_and_remote_recipe_blocked(tmp_path: Path) -> None:
    resolver = CartridgeResolver(tmp_path / "cache")
    with pytest.raises(CartridgeSecurityError, match="Invalid GitHub tag segment"):
        resolver.resolve(RouteSpec(name="r", uri="github://owner/repo@v1/../../../secret"))
    with pytest.raises(CartridgeSecurityError, match="Remote recipe URL"):
        resolver.resolve(RouteSpec(name="r", recipe="https://evil.example/recipe.yaml"))


def test_malformed_and_chunked_request_bodies_rejected(tmp_path: Path) -> None:
    import http.client
    import urllib.parse

    resolver = CartridgeResolver(tmp_path / "cache")
    with _MockVLLM() as backend:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(BackendConfig(url=backend.url),),
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            p = urllib.parse.urlsplit(proxy.url)
            # Non-numeric Content-Length -> 400
            conn = http.client.HTTPConnection(p.hostname, p.port, timeout=5)
            conn.request("POST", "/v1/chat/completions", headers={"Content-Length": "abc"})
            assert conn.getresponse().status == 400
            conn.close()

            # Oversized Content-Length -> 413
            conn = http.client.HTTPConnection(p.hostname, p.port, timeout=5)
            conn.putrequest("POST", "/v1/chat/completions")
            conn.putheader("Content-Length", str(50 * 1024 * 1024))
            conn.endheaders()
            assert conn.getresponse().status == 413
            conn.close()

            # Chunked Transfer-Encoding -> 501
            conn = http.client.HTTPConnection(p.hostname, p.port, timeout=5)
            conn.putrequest("POST", "/v1/chat/completions")
            conn.putheader("Transfer-Encoding", "chunked")
            conn.endheaders()
            conn.send(b"0\r\n\r\n")
            assert conn.getresponse().status == 501
            conn.close()


def test_unload_failure_quarantines_slot_instead_of_double_allocating(tmp_path: Path) -> None:
    from wsp_evolve.proxy import LoraSlotPool, PoolBusyError

    class _FailUnloadBackend:
        base_url = "http://mock"

        def load_cartridge(self, name: str, path: Path | str) -> None:
            return None

        def unload_cartridge(self, name: str) -> None:
            raise RuntimeError("backend unload error")

    c1 = _make_dummy_cartridge(tmp_path / "u1", marker="1")
    c2 = _make_dummy_cartridge(tmp_path / "u2", marker="2")
    pool = LoraSlotPool([_FailUnloadBackend()], [1], "base")  # type: ignore[list-item]
    pool.acquire(0, "a1", c1)
    pool.release(0, "a1")
    with pytest.raises(PoolBusyError, match="LoRA slots on backend 0 are busy"):
        pool.acquire(0, "a2", c2)
    snap = pool.snapshot()
    assert snap["evictions"] == 0
    assert len(snap["backends"][0]["slots"]) == 1
    assert snap["backends"][0]["slots"][0]["pending_unload"] is True


def test_quarantined_slot_rollback_does_not_spin_and_skips_to_healthy_victim(tmp_path: Path) -> None:
    from wsp_evolve.proxy import LoraSlotPool, PoolBusyError

    class _SelectiveUnloadBackend:
        base_url = "http://mock"

        def __init__(self) -> None:
            self.unloaded: list[str] = []

        def load_cartridge(self, name: str, path: Path | str) -> None:
            return None

        def unload_cartridge(self, name: str) -> None:
            if name == "bad":
                raise RuntimeError("stuck unload")
            self.unloaded.append(name)

    c1 = _make_dummy_cartridge(tmp_path / "q1", marker="1")
    c2 = _make_dummy_cartridge(tmp_path / "q2", marker="2")
    c3 = _make_dummy_cartridge(tmp_path / "q3", marker="3")
    bk = _SelectiveUnloadBackend()
    pool = LoraSlotPool([bk], [2], "base")  # type: ignore[list-item]
    pool.acquire(0, "bad", c1)
    pool.release(0, "bad")
    pool.acquire(0, "good", c2)
    pool.release(0, "good")
    # Quarantine "bad" (fails unload).
    pool.mark_drain("bad")
    # Reloading idle quarantined "bad" must fail fast (NOT spin forever).
    with pytest.raises(PoolBusyError, match="failed to unload"):
        pool.acquire(0, "bad", c1)
    # Loading "new" must skip quarantined "bad" and evict healthy idle "good"!
    pool.acquire(0, "new", c3)
    assert bk.unloaded == ["good"]


def test_allowed_local_roots_blocks_relative_recipe_escape(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    esc = outside / "escape.yaml"
    esc.write_text("schema_version: wsp-recipe/v1\n", encoding="utf-8")
    resolver = CartridgeResolver(tmp_path / "cache", allowed_local_roots=(allowed,))
    with pytest.raises(CartridgeSecurityError, match="outside allowed_local_roots"):
        resolver.resolve(RouteSpec(name="r", recipe=str(esc)))


def test_ipv6_host_spoofing_and_duplicate_content_length_rejected(tmp_path: Path) -> None:
    import http.client
    import urllib.parse

    from wsp_evolve.proxy import _parse_host_header

    assert _parse_host_header("[::1]:8082") == "::1"
    assert _parse_host_header("[::1].evil.com") is None
    assert _parse_host_header("[[::1]]:8082") is None

    resolver = CartridgeResolver(tmp_path / "cache")
    with _MockVLLM() as backend:
        cfg = ProxyConfig(
            base_model="mock-base-1.5b",
            backends=(BackendConfig(url=backend.url),),
        )
        with CartridgeProxyServer(cfg, resolver, port=0, admin_port=0) as proxy:
            p = urllib.parse.urlsplit(proxy.url)
            conn = http.client.HTTPConnection(p.hostname, p.port, timeout=5)
            conn.putrequest("POST", "/v1/chat/completions")
            conn.putheader("Content-Length", "2")
            conn.putheader("Content-Length", "2")
            conn.endheaders()
            conn.send(b"{}")
            assert conn.getresponse().status == 400
            conn.close()


def test_relative_https_redirect_allowed_and_cross_host_strips_auth() -> None:
    import urllib.request

    from wsp_evolve.proxy import _StrictGitHubRedirectHandler

    handler = _StrictGitHubRedirectHandler()
    req = urllib.request.Request(
        "https://api.github.com/repos/a/b/releases/latest",
        headers={"Authorization": "Bearer secret-tok"},
    )
    rel = handler.redirect_request(req, None, 302, "Found", {}, "/repos/a/b/releases/1")
    assert rel is not None
    assert rel.full_url == "https://api.github.com/repos/a/b/releases/1"
    assert rel.get_header("Authorization") == "Bearer secret-tok"

    cross = handler.redirect_request(
        req, None, 302, "Found", {}, "https://objects.githubusercontent.com/asset/file"
    )
    assert cross is not None
    assert cross.get_header("Authorization") is None
