"""wsp-evolve: Zero-training Weight-Space Programming (WSP) cartridge compiler & registry."""
from wsp_evolve.arch import ArchSpec, TensorInfo, classify_tensor, register_arch, resolve_arch
from wsp_evolve.core import (
    CompatibilityReport,
    CompiledDelta,
    DonorCheckResult,
    cache_donor_basis,
    check_compatibility,
    compile_delta,
    generate_spectrum_matched_randctrl,
    resolve_device,
    resolve_lora_dtype,
)
from wsp_evolve.exporters import (
    CartridgeExporter,
    GGUFLoRAExporter,
    MergedCheckpointExporter,
    PeftLoRAExporter,
    get_exporter,
    read_gguf_metadata,
)
from wsp_evolve.schema import (
    BaseModelSpec,
    ContrastStats,
    DonorSpec,
    LayerProfileSpec,
    RecipeSpec,
    ScorecardSpec,
    load_recipe,
    load_scorecard,
    save_recipe,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ArchSpec",
    "TensorInfo",
    "classify_tensor",
    "register_arch",
    "resolve_arch",
    "BaseModelSpec",
    "ContrastStats",
    "DonorSpec",
    "LayerProfileSpec",
    "RecipeSpec",
    "ScorecardSpec",
    "load_recipe",
    "load_scorecard",
    "save_recipe",
    "CompatibilityReport",
    "CompiledDelta",
    "DonorCheckResult",
    "cache_donor_basis",
    "check_compatibility",
    "compile_delta",
    "generate_spectrum_matched_randctrl",
    "resolve_device",
    "resolve_lora_dtype",
    "CartridgeExporter",
    "GGUFLoRAExporter",
    "MergedCheckpointExporter",
    "PeftLoRAExporter",
    "get_exporter",
    "read_gguf_metadata",
]
