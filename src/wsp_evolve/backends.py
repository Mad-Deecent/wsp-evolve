"""Runtime evaluation and hot-swap backends (Seam 3)."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Any, Protocol


class EvalBackend(Protocol):
    def load_cartridge(self, name: str, path: Path | str) -> None:
        ...

    def generate(
        self,
        prompt: str,
        *,
        cartridge: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> dict[str, Any]:
        ...


class VLLMHotSwapBackend:
    """OpenAI-compatible vLLM backend supporting zero-copy `/v1/load_lora_adapter` hot-swaps."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000/v1",
        base_model: str = "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
        timeout: float = 180.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.base_model = base_model
        self.timeout = timeout

    def _post(self, path: str, payload: dict[str, Any]) -> tuple[int, str]:
        url = f"{self.base_url}{path}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")

    def load_cartridge(self, name: str, path: Path | str) -> None:
        self._post(
            "/load_lora_adapter",
            {"lora_name": name, "lora_path": str(Path(path).resolve()), "load_inplace": True},
        )

    def generate(
        self,
        prompt: str,
        *,
        cartridge: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> dict[str, Any]:
        t0 = time.monotonic()
        _, raw = self._post(
            "/chat/completions",
            {
                "model": cartridge or self.base_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        dt = time.monotonic() - t0
        data = json.loads(raw)
        choice = data["choices"][0]
        return {
            "text": choice["message"]["content"],
            "completion_tokens": (data.get("usage") or {}).get("completion_tokens", 0),
            "finish_reason": choice.get("finish_reason", "unknown"),
            "latency_s": round(dt, 3),
        }


class PeftTransformersBackend:
    """In-process Transformers + PEFT backend ideal for free Google Colab T4 notebooks."""

    def __init__(
        self,
        base_model_id_or_path: str | Path,
        device: str = "auto",
        torch_dtype: str = "auto",
    ):
        try:
            import torch
            from peft import PeftModel  # noqa: F401
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:
            raise ImportError(
                "PeftTransformersBackend requires optional deps: pip install 'wsp-evolve[peft]'"
            ) from exc

        from wsp_evolve.core import resolve_device, resolve_lora_dtype
        from wsp_evolve.core import torch_dtype as _td

        self._torch = torch
        self._dev = resolve_device(device)
        resolved_dt = resolve_lora_dtype(torch_dtype, self._dev)
        self.tokenizer = AutoTokenizer.from_pretrained(str(base_model_id_or_path), trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            str(base_model_id_or_path),
            torch_dtype=_td(resolved_dt),
            device_map="auto" if self._dev.type == "cuda" else None,
            trust_remote_code=True,
        )
        if self._dev.type != "cuda":
            self.model.to(self._dev)
        self._peft_wrapped = False
        self._loaded_adapters: set[str] = set()

    def load_cartridge(self, name: str, path: Path | str) -> None:
        from peft import PeftModel

        p = str(Path(path).resolve())
        if not self._peft_wrapped:
            self.model = PeftModel.from_pretrained(self.model, p, adapter_name=name)
            self._peft_wrapped = True
        elif name not in self._loaded_adapters:
            self.model.load_adapter(p, adapter_name=name)
        self._loaded_adapters.add(name)

    def generate(
        self,
        prompt: str,
        *,
        cartridge: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> dict[str, Any]:
        messages = [{"role": "user", "content": prompt}]
        if hasattr(self.tokenizer, "apply_chat_template"):
            rendered = self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = self.tokenizer(rendered, add_special_tokens=False, return_tensors="pt").to(self.model.device)
        else:
            inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)

        prompt_len = int(inputs["input_ids"].shape[1])
        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": max_tokens,
            "do_sample": temperature > 0.0,
        }
        if temperature > 0.0:
            gen_kwargs["temperature"] = temperature
            gen_kwargs["top_p"] = 0.95

        t0 = time.monotonic()
        with self._torch.no_grad():
            if self._peft_wrapped:
                if cartridge is None:
                    with self.model.disable_adapter():
                        out = self.model.generate(**inputs, **gen_kwargs)
                else:
                    self.model.set_adapter(cartridge)
                    out = self.model.generate(**inputs, **gen_kwargs)
            else:
                out = self.model.generate(**inputs, **gen_kwargs)
        dt = time.monotonic() - t0
        gen_ids = out[0][prompt_len:]
        text = self.tokenizer.decode(gen_ids, skip_special_tokens=True)
        return {
            "text": text,
            "completion_tokens": int(gen_ids.numel()),
            "finish_reason": "length" if int(gen_ids.numel()) >= max_tokens else "stop",
            "latency_s": round(dt, 3),
        }
