"""Cartridge shipping-container exporters (Seam 2)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Protocol

import torch
from safetensors.torch import save_file

from wsp_evolve.arch import classify_tensor
from wsp_evolve.core import CompiledDelta, SafeTensorReader, sha256_file, torch_dtype


class CartridgeExporter(Protocol):
    format_name: str

    def export(self, delta: CompiledDelta, out_dir: Path | str, **kwargs: Any) -> Path:
        ...


def _lora_key_prefix(weight_key: str) -> str:
    base = weight_key[:-7] if weight_key.endswith(".weight") else weight_key
    return f"base_model.model.{base}"


class PeftLoRAExporter:
    """Exports a CompiledDelta as a standard PEFT / vLLM / Unsloth LoRA adapter directory."""

    format_name = "peft"

    def export(
        self,
        delta: CompiledDelta,
        out_dir: Path | str,
        *,
        lora_dtype: str | None = None,
        pad_to_rank: int | None = None,
        **_: Any,
    ) -> Path:
        target = Path(out_dir)
        target.mkdir(parents=True, exist_ok=True)
        dt_name = lora_dtype or delta.lora_dtype
        dt = torch_dtype(dt_name)

        # Compute uniform rank per packed group so fused loaders (qkv_proj, gate_up_proj) align cleanly.
        r_pad = max(delta.effective_rank, pad_to_rank or 0)
        tensors: dict[str, torch.Tensor] = {}
        target_modules: set[str] = set()
        zero_emitted = 0

        for key, (B_f, A_f) in sorted(delta.factors.items()):
            info = classify_tensor(key, delta.arch)
            if info.module_name:
                target_modules.add(info.module_name)
            out_f, cur_r = B_f.shape
            _, in_f = A_f.shape
            if cur_r < r_pad:
                B_pad = torch.zeros((out_f, r_pad), dtype=dt)
                A_pad = torch.zeros((r_pad, in_f), dtype=dt)
                B_pad[:, :cur_r] = B_f.to(dt)
                A_pad[:cur_r, :] = A_f.to(dt)
            else:
                B_pad = B_f[:, :r_pad].to(dt).contiguous()
                A_pad = A_f[:r_pad, :].to(dt).contiguous()
            pref = _lora_key_prefix(key)
            tensors[f"{pref}.lora_A.weight"] = A_pad.contiguous()
            tensors[f"{pref}.lora_B.weight"] = B_pad.contiguous()

        # Emit zero-padded sibling members for any partially populated packed group.
        if delta.arch.packed_groups:
            present_by_layer: dict[int | None, set[str]] = {}
            for key in delta.factors:
                info = classify_tensor(key, delta.arch)
                if info.module_name:
                    present_by_layer.setdefault(info.layer_idx, set()).add(info.module_name)
            for key, (B_f, A_f) in sorted(delta.factors.items()):
                info = classify_tensor(key, delta.arch)
                if not info.module_name:
                    continue
                for group_members in delta.arch.packed_groups.values():
                    if info.module_name in group_members:
                        present = present_by_layer.get(info.layer_idx, set())
                        if present & set(group_members):
                            for sib in group_members:
                                if sib not in present:
                                    sib_key = key.replace(f".{info.module_name}.", f".{sib}.")
                                    sib_pref = _lora_key_prefix(sib_key)
                                    if f"{sib_pref}.lora_A.weight" not in tensors:
                                        tensors[f"{sib_pref}.lora_A.weight"] = torch.zeros(
                                            (r_pad, A_f.shape[1]), dtype=dt
                                        )
                                        tensors[f"{sib_pref}.lora_B.weight"] = torch.zeros(
                                            (B_f.shape[0], r_pad), dtype=dt
                                        )
                                        target_modules.add(sib)
                                        zero_emitted += 1

        save_file(tensors, str(target / "adapter_model.safetensors"))
        adapter_cfg = {
            "peft_type": "LORA",
            "task_type": "CAUSAL_LM",
            "r": r_pad,
            "lora_alpha": r_pad,
            "lora_dropout": 0.0,
            "bias": "none",
            "fan_in_fan_out": False,
            "inference_mode": True,
            "target_modules": sorted(target_modules),
            "modules_to_save": None,
            "use_rslora": False,
            "use_dora": False,
        }
        (target / "adapter_config.json").write_text(json.dumps(adapter_cfg, indent=2) + "\n", encoding="utf-8")
        meta = dict(delta.metadata)
        meta.update(
            {
                "r": r_pad,
                "lora_alpha": r_pad,
                "lora_dtype": dt_name,
                "target_modules": sorted(target_modules),
                "n_tensors": len(tensors),
                "n_zero_emitted": zero_emitted,
                "base_config_sha256": delta.base_config_sha256,
                "per_tensor_norms": delta.per_tensor_norms,
            }
        )
        (target / "wsp_metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return target


class MergedCheckpointExporter:
    """Streams base checkpoint and merges a CompiledDelta into a full standalone checkpoint."""

    format_name = "merged"

    def export(
        self,
        delta: CompiledDelta,
        out_dir: Path | str,
        *,
        base_dir: Path | str | None = None,
        out_dtype: str = "fp32",
        allow_ulp_loss: bool = False,
        **_: Any,
    ) -> Path:
        if base_dir is None:
            raise ValueError("MergedCheckpointExporter requires base_dir=...")
        bdir = Path(base_dir)
        target = Path(out_dir)
        target.mkdir(parents=True, exist_ok=True)
        dt = torch_dtype(out_dtype)

        cfg_path = bdir / "config.json"
        if delta.base_config_sha256 and cfg_path.exists():
            actual_sha = sha256_file(cfg_path)
            if actual_sha != delta.base_config_sha256:
                raise ValueError(
                    f"Base config SHA mismatch! Expected {delta.base_config_sha256[:12]}, got {actual_sha[:12]}."
                )

        # Compute exact mean relative Frobenius displacement across modified tensors to guard bf16 ULP loss.
        with SafeTensorReader(bdir) as reader:
            if dt == torch.bfloat16 and not allow_ulp_loss:
                rels: list[float] = []
                for key, (B_f, A_f) in delta.factors.items():
                    if not reader.has_key(key):
                        continue
                    wb = reader.get_tensor(key).float()
                    bnorm = float(torch.linalg.vector_norm(wb).item())
                    dnorm = float(torch.linalg.vector_norm(B_f @ A_f).item())
                    if bnorm > 0:
                        rels.append(dnorm / bnorm)
                mean_rel = sum(rels) / len(rels) if rels else 0.0
                if 0.0 < mean_rel < 0.002:
                    raise ValueError(
                        f"Refusing bf16 merge: mean relative displacement ({mean_rel*100:.4f}%) is smaller "
                        "than bf16 rounding (~0.78% ULP) and would snap most of the update to zero. "
                        "Use out_dtype='fp32', out_dtype='fp16', or PeftLoRAExporter ('peft'), "
                        "or pass allow_ulp_loss=True to override."
                    )

            out_tensors: dict[str, torch.Tensor] = {}
            for key in reader.keys():
                wb = reader.get_tensor(key)
                if key in delta.factors:
                    B_f, A_f = delta.factors[key]
                    merged = wb.float() + (B_f.float() @ A_f.float())
                    out_tensors[key] = merged.to(dt).contiguous()
                else:
                    out_tensors[key] = wb.to(dt).contiguous()

        save_file(out_tensors, str(target / "model.safetensors"))
        for sidecar in bdir.iterdir():
            if sidecar.is_file() and sidecar.suffix in (".json", ".model", ".txt") and sidecar.name != "model.safetensors.index.json":
                shutil.copy2(sidecar, target / sidecar.name)
        return target


_EXPORTERS: dict[str, CartridgeExporter] = {
    "peft": PeftLoRAExporter(),
    "merged": MergedCheckpointExporter(),
}


def get_exporter(fmt: str = "peft") -> CartridgeExporter:
    key = fmt.lower()
    if key not in _EXPORTERS:
        raise ValueError(f"Unknown exporter format {fmt!r}; available: {sorted(_EXPORTERS)}.")
    return _EXPORTERS[key]
