"""Milestone 1: Dataset discovery, loading, and validation."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


@dataclass
class ComponentMapping:
    """Single component entry parsed from a CAD stencil JSON mapping."""

    node_id: int
    name: str
    stencil_value: int


@dataclass
class ImageAsset:
    """Loaded image asset with validated metadata."""

    name: str
    path: Path
    role: str  # "bg_baseline", "bg_test", "fg_cad", "mask"
    width: int
    height: int
    channels: int
    dtype: str
    mode: str
    file_size_bytes: int
    array: np.ndarray  # RGB(A) uint8 array as loaded by Pillow
    alpha_lt_255_count: int = 0
    is_digitally_modified_variant: bool = False


@dataclass
class SampleGroupValidation:
    """Validation results for a single sample group."""

    all_files_readable: bool
    dimensions_match: bool
    dtypes_valid: bool
    json_root_key: str
    json_key_matches_mask_filename: bool
    mask_channels_valid: bool
    mask_g_all_zero: bool
    mask_b_all_zero: bool
    mask_unique_r_values: list[int]
    unmapped_mask_values: list[int]
    zero_pixel_mapped_stencils: list[int]
    warnings: list[str] = field(default_factory=list)


@dataclass
class SampleGroupData:
    """All assets, mappings, and validation info for one sample group."""

    group_name: str
    group_dir: Path
    is_genuine_physical_defect_case: bool
    bg_baseline: ImageAsset
    bg_test_variants: list[ImageAsset]
    fg_cad: ImageAsset
    mask: ImageAsset
    mappings: list[ComponentMapping]
    validation: SampleGroupValidation


@dataclass
class DatasetSummary:
    """Structured summary of the discovered and validated dataset."""

    dataset_root: Path
    resolution_source: str
    sample_groups: list[SampleGroupData]

    def to_dict(self) -> dict[str, Any]:
        """Convert summary (excluding large raw image arrays) into a serializable dictionary."""
        groups_out: list[dict[str, Any]] = []
        for g in self.sample_groups:
            assets_meta = []
            for asset in [g.bg_baseline, *g.bg_test_variants, g.fg_cad, g.mask]:
                assets_meta.append(
                    {
                        "name": asset.name,
                        "role": asset.role,
                        "width": asset.width,
                        "height": asset.height,
                        "channels": asset.channels,
                        "dtype": asset.dtype,
                        "mode": asset.mode,
                        "file_size_bytes": asset.file_size_bytes,
                        "alpha_lt_255_count": asset.alpha_lt_255_count,
                        "is_digitally_modified_variant": asset.is_digitally_modified_variant,
                    }
                )
            groups_out.append(
                {
                    "group_name": g.group_name,
                    "group_dir": str(g.group_dir),
                    "is_genuine_physical_defect_case": g.is_genuine_physical_defect_case,
                    "asset_count": len(assets_meta),
                    "mapping_count": len(g.mappings),
                    "assets": assets_meta,
                    "validation": asdict(g.validation),
                }
            )
        return {
            "dataset_root": str(self.dataset_root),
            "resolution_source": self.resolution_source,
            "sample_group_count": len(self.sample_groups),
            "sample_groups": groups_out,
        }


def resolve_dataset_root(
    workspace_root: Path | str | None = None,
    explicit_root: Path | str | None = None,
) -> tuple[Path, str]:
    """Resolve dataset root, supporting AI_sample_CAD/ (preferred) and dataset/raw/AI_sample_CAD/.

    Args:
        workspace_root: Base project directory. Defaults to current working directory.
        explicit_root: Optional explicit path override.

    Returns:
        Tuple of (resolved_path, resolution_source_description).

    Raises:
        FileNotFoundError: If no valid dataset directory exists.
    """
    if explicit_root is not None:
        p = Path(explicit_root)
        if not p.is_dir():
            raise FileNotFoundError(f"Explicit dataset root does not exist: {p}")
        return p.resolve(), "explicit_override"

    base = Path(workspace_root) if workspace_root is not None else Path.cwd()
    preferred = base / "AI_sample_CAD"
    fallback = base / "dataset" / "raw" / "AI_sample_CAD"

    if preferred.is_dir() and any(preferred.iterdir()):
        return preferred.resolve(), "workspace_root (AI_sample_CAD/)"
    if fallback.is_dir() and any(fallback.iterdir()):
        return fallback.resolve(), "dataset_raw (dataset/raw/AI_sample_CAD/)"

    raise FileNotFoundError(
        f"Dataset not found in either '{preferred}' or '{fallback}'."
    )


def _load_image_asset(
    path: Path,
    role: str,
    is_digitally_modified_variant: bool = False,
) -> ImageAsset:
    """Load an image via Pillow, validate readability, and extract metadata."""
    if not path.is_file():
        raise FileNotFoundError(f"Expected image file missing: {path}")

    try:
        with Image.open(path) as pil_img:
            pil_img.load()
            mode = pil_img.mode
            arr = np.array(pil_img)
    except Exception as exc:
        raise ValueError(f"Failed to read image '{path}': {exc}") from exc

    if arr.ndim == 2:
        height, width = arr.shape
        channels = 1
    elif arr.ndim == 3:
        height, width, channels = arr.shape
    else:
        raise ValueError(f"Unexpected array shape {arr.shape} for image '{path}'")

    alpha_lt_255 = 0
    if channels == 4:
        alpha_lt_255 = int(np.sum(arr[:, :, 3] < 255))

    return ImageAsset(
        name=path.name,
        path=path,
        role=role,
        width=width,
        height=height,
        channels=channels,
        dtype=str(arr.dtype),
        mode=mode,
        file_size_bytes=path.stat().st_size,
        array=arr,
        alpha_lt_255_count=alpha_lt_255,
        is_digitally_modified_variant=is_digitally_modified_variant,
    )


def _load_json_mappings(
    json_path: Path,
    mask_filename: str,
) -> tuple[list[ComponentMapping], str, bool, list[str]]:
    """Parse 0000.json while handling mismatched root keys gracefully."""
    if not json_path.is_file():
        raise FileNotFoundError(f"Expected JSON mapping missing: {json_path}")

    try:
        with open(json_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception as exc:
        raise ValueError(f"Failed to parse JSON '{json_path}': {exc}") from exc

    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"JSON '{json_path}' must be a non-empty object.")

    warnings: list[str] = []
    if mask_filename in raw:
        root_key = mask_filename
        key_matches = True
    else:
        root_key = next(iter(raw.keys()))
        key_matches = False
        warnings.append(
            f"JSON root key '{root_key}' does not match mask filename '{mask_filename}'; "
            "used fallback key."
        )

    entries = raw[root_key]
    if not isinstance(entries, list):
        raise ValueError(f"JSON key '{root_key}' in '{json_path}' must map to a list.")

    mappings: list[ComponentMapping] = []
    seen_stencils: set[int] = set()
    for item in entries:
        sv = int(item["StencilValue"])
        if sv in seen_stencils:
            warnings.append(f"Duplicate StencilValue {sv} in '{json_path}'.")
        seen_stencils.add(sv)
        mappings.append(
            ComponentMapping(
                node_id=int(item.get("NodeId", 0)),
                name=str(item["Name"]),
                stencil_value=sv,
            )
        )

    return mappings, root_key, key_matches, warnings


def _load_sample_group(
    group_name: str,
    group_dir: Path,
    is_genuine_physical_defect_case: bool,
) -> SampleGroupData:
    """Load and validate all assets belonging to a single sample group."""
    bg_baseline = _load_image_asset(group_dir / "BG_00.png", role="bg_baseline")
    fg_cad = _load_image_asset(group_dir / "FG_00.png", role="fg_cad")
    mask = _load_image_asset(group_dir / "Mask_00_00.bmp", role="mask")

    # Discover any BG_00_TestImage*.png variants in deterministic order
    test_pattern = re.compile(r"^BG_00_TestImage.*\.png$", re.IGNORECASE)
    test_files = sorted(
        [p for p in group_dir.iterdir() if p.is_file() and test_pattern.match(p.name)],
        key=lambda p: p.name,
    )
    bg_test_variants = [
        _load_image_asset(p, role="bg_test", is_digitally_modified_variant=True)
        for p in test_files
    ]

    mappings, root_key, key_matches, warnings = _load_json_mappings(
        group_dir / "0000.json",
        mask.name,
    )

    all_assets = [bg_baseline, *bg_test_variants, fg_cad, mask]
    dims = {(a.width, a.height) for a in all_assets}
    dimensions_match = len(dims) == 1
    if not dimensions_match:
        warnings.append(f"Dimension mismatch within {group_name}: {sorted(dims)}")

    dtypes_valid = all(a.dtype == "uint8" for a in all_assets)
    if not dtypes_valid:
        warnings.append(f"Non-uint8 dtype detected in {group_name}")

    for variant in bg_test_variants:
        if variant.alpha_lt_255_count > 0:
            warnings.append(
                f"{variant.name} has {variant.alpha_lt_255_count} pixels with alpha < 255 "
                "(raster compositing artifact)."
            )

    mask_channels_valid = mask.channels == 3
    if not mask_channels_valid:
        raise ValueError(f"Expected 3-channel RGB mask, got {mask.channels} in '{mask.path}'")

    r_ch = mask.array[:, :, 0]
    g_ch = mask.array[:, :, 1]
    b_ch = mask.array[:, :, 2]
    mask_g_all_zero = bool(np.all(g_ch == 0))
    mask_b_all_zero = bool(np.all(b_ch == 0))
    if not (mask_g_all_zero and mask_b_all_zero):
        warnings.append(
            f"Mask '{mask.name}' has non-zero G or B channels (G_zero={mask_g_all_zero}, B_zero={mask_b_all_zero})."
        )

    unique_r = [int(v) for v in np.unique(r_ch)]
    mapped_stencils = {m.stencil_value for m in mappings}
    unmapped = [v for v in unique_r if v != 0 and v not in mapped_stencils]
    zero_pixel_stencils = [m.stencil_value for m in mappings if m.stencil_value not in unique_r]

    validation = SampleGroupValidation(
        all_files_readable=True,
        dimensions_match=dimensions_match,
        dtypes_valid=dtypes_valid,
        json_root_key=root_key,
        json_key_matches_mask_filename=key_matches,
        mask_channels_valid=mask_channels_valid,
        mask_g_all_zero=mask_g_all_zero,
        mask_b_all_zero=mask_b_all_zero,
        mask_unique_r_values=unique_r,
        unmapped_mask_values=unmapped,
        zero_pixel_mapped_stencils=zero_pixel_stencils,
        warnings=warnings,
    )

    return SampleGroupData(
        group_name=group_name,
        group_dir=group_dir,
        is_genuine_physical_defect_case=is_genuine_physical_defect_case,
        bg_baseline=bg_baseline,
        bg_test_variants=bg_test_variants,
        fg_cad=fg_cad,
        mask=mask,
        mappings=mappings,
        validation=validation,
    )


def discover_and_load_dataset(
    workspace_root: Path | str | None = None,
    explicit_root: Path | str | None = None,
) -> DatasetSummary:
    """Discover Main sample and TestCase2, load all assets, and return a DatasetSummary."""
    root, source = resolve_dataset_root(
        workspace_root=workspace_root,
        explicit_root=explicit_root,
    )

    groups: list[SampleGroupData] = []
    # Main sample lives directly at root
    if (root / "0000.json").is_file():
        groups.append(
            _load_sample_group(
                group_name="Main_sample",
                group_dir=root,
                is_genuine_physical_defect_case=False,
            )
        )

    # Subdirectories such as TestCase2
    for sub in sorted([p for p in root.iterdir() if p.is_dir()], key=lambda p: p.name):
        if (sub / "0000.json").is_file() and (sub / "Mask_00_00.bmp").is_file():
            groups.append(
                _load_sample_group(
                    group_name=sub.name,
                    group_dir=sub,
                    is_genuine_physical_defect_case=True,
                )
            )

    if not groups:
        raise FileNotFoundError(f"No valid sample groups found under '{root}'.")

    return DatasetSummary(
        dataset_root=root,
        resolution_source=source,
        sample_groups=groups,
    )
