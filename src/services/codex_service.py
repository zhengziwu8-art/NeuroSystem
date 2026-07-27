"""Read-only fallback access to official FlyWire Codex release files.

CAVE remains the preferred live source. Codex is used only when the live CAVE
endpoint is unavailable and never pretends to contain post-release edits.
"""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
import re
import threading
from typing import Any, Iterable, Optional

import pandas as pd
import requests

from ..utils.config import settings
from ..utils.logger import logger


class CodexDataError(RuntimeError):
    """Raised when an official Codex release resource cannot be used."""


class CodexService:
    """Access official, static FlyWire FAFB resources published by Codex."""

    API_URL = "https://codex.flywire.ai/api/download_resource"
    RESOURCE_PRODUCTS = {
        "neurons": "neurons",
        "classification": "classification",
        "cell_types": "consolidated_cell_types",
        "cell_stats": "cell_stats",
        "coordinates": "coordinates",
        "connections": "connections_princeton",
        "synapse_coordinates": "synapse_coordinates",
    }
    SEARCH_FIELDS = {
        "root_id",
        "group",
        "nt_type",
        "flow",
        "super_class",
        "class",
        "sub_class",
        "hemilineage",
        "side",
        "nerve",
        "primary_type",
    }

    def __init__(
        self,
        dataset: Optional[str] = None,
        snapshot: Optional[int] = None,
        cache_dir: Optional[str | Path] = None,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.dataset = dataset or settings.CODEX_DATASET
        self.snapshot = int(snapshot or settings.CODEX_SNAPSHOT)
        self.cache_dir = Path(cache_dir or settings.CODEX_CACHE_DIR).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = session or requests.Session()
        self._download_lock = threading.Lock()

    @property
    def provenance(self) -> dict[str, Any]:
        return {
            "data_source": "FlyWire Codex official static release",
            "dataset": self.dataset,
            "snapshot": self.snapshot,
            "live": False,
            "mock_data": False,
            "source_url": "https://codex.flywire.ai",
        }

    def _resource_path(self, resource: str) -> Path:
        product = self.RESOURCE_PRODUCTS.get(resource)
        if product is None:
            raise CodexDataError(f"Unsupported Codex resource: {resource}")
        path = self.cache_dir / f"{product}_{self.dataset}_{self.snapshot}.csv.gz"
        if path.exists() and path.stat().st_size > 0:
            return path
        with self._download_lock:
            if path.exists() and path.stat().st_size > 0:
                return path
            temp_path = path.with_suffix(path.suffix + ".part")
            logger.info("Downloading official FlyWire Codex resource: %s", product)
            try:
                with self.session.get(
                    self.API_URL,
                    params={"data_product": product, "dataset": self.dataset},
                    stream=True,
                    timeout=(15, int(settings.CODEX_DOWNLOAD_TIMEOUT)),
                ) as response:
                    response.raise_for_status()
                    with temp_path.open("wb") as handle:
                        for chunk in response.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                handle.write(chunk)
                if temp_path.stat().st_size == 0:
                    raise CodexDataError(f"Codex returned an empty {product} resource")
                os.replace(temp_path, path)
            except Exception as exc:
                if temp_path.exists():
                    temp_path.unlink()
                raise CodexDataError(f"Failed to download Codex {product}: {exc}") from exc
        return path

    @lru_cache(maxsize=8)
    def _read_resource(self, resource: str) -> pd.DataFrame:
        return pd.read_csv(self._resource_path(resource), compression="gzip")

    def _metadata(self) -> pd.DataFrame:
        neurons = self._read_resource("neurons")
        classification = self._read_resource("classification")
        cell_types = self._read_resource("cell_types")
        merged = neurons.merge(classification, on="root_id", how="left")
        return merged.merge(cell_types, on="root_id", how="left")

    @staticmethod
    def _safe_value(value: Any) -> Any:
        if pd.isna(value):
            return None
        if hasattr(value, "item"):
            value = value.item()
        return int(value) if isinstance(value, int) else value

    def get_neuron_info(self, root_id: int) -> dict[str, Any]:
        root_id = int(root_id)
        rows = self._metadata()
        match = rows[rows["root_id"].astype("uint64") == root_id]
        if match.empty:
            return {
                "success": False,
                "error": f"Root ID {root_id} is not present in Codex FAFB v{self.snapshot}",
                **self.provenance,
            }
        info = {
            key: self._safe_value(value)
            for key, value in match.iloc[0].to_dict().items()
        }
        coordinates = self._read_resource("coordinates")
        coord_rows = coordinates[coordinates["root_id"].astype("uint64") == root_id]
        if not coord_rows.empty:
            info["coordinates"] = [
                {
                    key: self._safe_value(value)
                    for key, value in row.items()
                }
                for row in coord_rows.head(20).to_dict("records")
            ]
        return {"success": True, "root_id": root_id, "attributes": info, **self.provenance}

    def get_neuron_location(self, root_id: int) -> Optional[dict[str, Any]]:
        coordinates = self._read_resource("coordinates")
        match = coordinates[coordinates["root_id"].astype("uint64") == int(root_id)]
        if match.empty:
            return None
        row = match.iloc[0]
        values = re.findall(r"-?\d+(?:\.\d+)?", str(row.get("position", "")))
        if len(values) < 3:
            return None
        return {
            "root_id": int(root_id),
            "x": float(values[0]),
            "y": float(values[1]),
            "z": float(values[2]),
            "supervoxel_id": (
                None if pd.isna(row.get("supervoxel_id")) else int(row["supervoxel_id"])
            ),
            **self.provenance,
        }

    def get_cell_stats(self, root_ids: Iterable[int]) -> dict[str, Any]:
        """Return official per-neuron morphology statistics for a FAFB release."""
        wanted = {int(root_id) for root_id in root_ids}
        if not wanted:
            return {"success": True, "count": 0, "results": [], **self.provenance}
        data = self._read_resource("cell_stats")
        matches = data[data["root_id"].astype("uint64").isin(wanted)]
        results = [
            {key: self._safe_value(value) for key, value in row.items()}
            for row in matches.to_dict("records")
        ]
        return {
            "success": True,
            "count": len(results),
            "requested": len(wanted),
            "results": results,
            **self.provenance,
        }

    @lru_cache(maxsize=64)
    def _get_synapse_coordinates_cached(self, root_ids: tuple[int, ...]) -> pd.DataFrame:
        """Filter the official v783 coordinate release without loading it all into RAM."""
        wanted = set(root_ids)
        wanted_text = {str(root_id) for root_id in root_ids}
        selected: list[pd.DataFrame] = []
        path = self._resource_path("synapse_coordinates")
        for chunk in pd.read_csv(
            path,
            compression="gzip",
            chunksize=500_000,
            # The official release contains a small number of blank root cells.
            # Read IDs as nullable text for filtering, then restore UInt64 only
            # on the selected rows.
            dtype={"pre_root_id": "string", "post_root_id": "string"},
        ):
            mask = chunk["pre_root_id"].isin(wanted_text) | chunk["post_root_id"].isin(
                wanted_text
            )
            if mask.any():
                selected.append(chunk.loc[mask].copy())
        if selected:
            result = pd.concat(selected, ignore_index=True).drop_duplicates()
            for column in ("pre_root_id", "post_root_id"):
                result[column] = pd.to_numeric(result[column], errors="coerce").astype(
                    "UInt64"
                )
        else:
            result = pd.DataFrame(
                columns=["pre_root_id", "post_root_id", "x", "y", "z"]
            )
        result["site_type"] = "other"
        if not result.empty:
            is_pre = result["pre_root_id"].isin(wanted)
            is_post = result["post_root_id"].isin(wanted)
            result.loc[is_pre, "site_type"] = "pre"
            result.loc[is_post, "site_type"] = "post"
            result.loc[is_pre & is_post, "site_type"] = "pre_post"
        result.attrs.update(
            {
                **self.provenance,
                "resource": "synapse_coordinates",
                "source_format": "official Codex v783 synapse coordinate release",
            }
        )
        return result

    def get_synapse_coordinates(self, root_ids: Iterable[int]) -> pd.DataFrame:
        """Return real synapse coordinates touching any requested v783 root ID."""
        normalized = tuple(dict.fromkeys(int(root_id) for root_id in root_ids))
        if not normalized:
            raise CodexDataError("At least one root ID is required")
        return self._get_synapse_coordinates_cached(normalized).copy()

    def search_neurons(
        self,
        filters: Optional[dict[str, Any]] = None,
        *,
        text: Optional[str] = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        data = self._metadata()
        filters = filters or {}
        applied: dict[str, Any] = {}
        for field, expected in filters.items():
            if field not in self.SEARCH_FIELDS or field not in data:
                continue
            applied[field] = expected
            series = data[field]
            values = expected if isinstance(expected, list) else [expected]
            if field == "root_id":
                wanted = {int(value) for value in values}
                data = data[series.astype("uint64").isin(wanted)]
            else:
                wanted = {str(value).casefold() for value in values}
                data = data[series.fillna("").astype(str).str.casefold().isin(wanted)]
        if text:
            needle = str(text).strip()
            if needle:
                columns = [
                    column for column in self.SEARCH_FIELDS
                    if column in data and column != "root_id"
                ]
                mask = pd.Series(False, index=data.index)
                for column in columns:
                    mask |= data[column].fillna("").astype(str).str.contains(
                        re.escape(needle), case=False, regex=True
                    )
                data = data[mask]
        total = len(data)
        shown = data.head(max(1, min(int(limit), 200)))
        return {
            "success": True,
            "count": total,
            "returned": len(shown),
            "filters": applied,
            "results": [
                {key: self._safe_value(value) for key, value in row.items()}
                for row in shown.to_dict("records")
            ],
            **self.provenance,
        }

    def annotation_stats(
        self, field: str = "super_class", value: Optional[str] = None
    ) -> dict[str, Any]:
        if field not in self.SEARCH_FIELDS or field == "root_id":
            raise CodexDataError(f"Unsupported annotation field: {field}")
        data = self._metadata()
        if field not in data:
            raise CodexDataError(f"Codex resource has no field {field!r}")
        if value:
            data = data[
                data[field].fillna("").astype(str).str.casefold() == value.casefold()
            ]
        counts = data[field].dropna().astype(str).value_counts()
        return {
            "success": True,
            "field": field,
            "value": value,
            "neuron_count": len(data),
            "categories": {str(key): int(count) for key, count in counts.head(50).items()},
            **self.provenance,
        }

    @lru_cache(maxsize=256)
    def get_partners(
        self,
        root_id: int,
        *,
        direction: str,
        threshold: int = 5,
        limit: int = 100,
    ) -> dict[str, Any]:
        root_id = int(root_id)
        if direction not in {"upstream", "downstream"}:
            raise CodexDataError("direction must be upstream or downstream")
        filter_column = "post_root_id" if direction == "upstream" else "pre_root_id"
        partner_column = "pre_root_id" if direction == "upstream" else "post_root_id"
        selected: list[pd.DataFrame] = []
        for chunk in pd.read_csv(
            self._resource_path("connections"), compression="gzip", chunksize=250_000
        ):
            part = chunk[chunk[filter_column].astype("uint64") == root_id]
            if not part.empty:
                selected.append(part)
        if not selected:
            return {
                "success": True,
                "root_id": root_id,
                "direction": direction,
                "count": 0,
                "partners": [],
                **self.provenance,
            }
        rows = pd.concat(selected, ignore_index=True)
        grouped = (
            rows.groupby(partner_column, sort=False)
            .agg(
                synapse_count=("syn_count", "sum"),
                neuropils=("neuropil", lambda values: sorted(set(map(str, values)))),
                nt_type=("nt_type", lambda values: str(values.mode().iloc[0]) if not values.mode().empty else None),
            )
            .reset_index()
        )
        grouped = grouped[grouped["synapse_count"] >= max(1, int(threshold))]
        grouped = grouped.sort_values("synapse_count", ascending=False).head(limit)
        partners = [
            {
                "partner_id": int(row[partner_column]),
                "synapse_count": int(row["synapse_count"]),
                "nt_type": row["nt_type"],
                "neuropils": row["neuropils"],
            }
            for _, row in grouped.iterrows()
        ]
        return {
            "success": True,
            "root_id": root_id,
            "direction": direction,
            "count": len(partners),
            "partners": partners,
            **self.provenance,
        }

    @lru_cache(maxsize=128)
    def neuropil_summary(
        self,
        source: str,
        target: Optional[str] = None,
        nt_type: Optional[str] = None,
    ) -> dict[str, Any]:
        source_upper = source.upper()
        target_upper = target.upper() if target else None
        selected: list[pd.DataFrame] = []
        for chunk in pd.read_csv(
            self._resource_path("connections"), compression="gzip", chunksize=250_000
        ):
            source_rows = chunk[
                chunk["neuropil"].fillna("").astype(str).str.upper().str.startswith(source_upper)
            ]
            if not source_rows.empty:
                selected.append(source_rows)
        rows = pd.concat(selected, ignore_index=True) if selected else pd.DataFrame()
        if nt_type and not rows.empty:
            rows = rows[
                rows["nt_type"].fillna("").astype(str).str.upper() == nt_type.upper()
            ]
        result: dict[str, Any] = {
            "success": True,
            "source": source,
            "synapse_count": int(rows["syn_count"].sum()) if "syn_count" in rows else 0,
            "connection_rows": len(rows),
            "neuron_count": int(rows["pre_root_id"].nunique()) if "pre_root_id" in rows else 0,
            "nt_distribution": (
                {
                    str(key): int(value)
                    for key, value in rows.groupby("nt_type")["syn_count"].sum().items()
                }
                if not rows.empty else {}
            ),
            **self.provenance,
        }
        if target_upper:
            target_ids: set[int] = set()
            for chunk in pd.read_csv(
                self._resource_path("connections"), compression="gzip", chunksize=250_000
            ):
                target_rows = chunk[
                    chunk["neuropil"].fillna("").astype(str).str.upper().str.startswith(target_upper)
                ]
                target_ids.update(map(int, target_rows["pre_root_id"].dropna()))
            source_ids = set(map(int, rows.get("pre_root_id", pd.Series(dtype=int))))
            shared = sorted(source_ids & target_ids)
            result.update(
                {
                    "target": target,
                    "shared_neurons": len(shared),
                    "shared_root_ids": shared[:100],
                    "interpretation": (
                        "projection candidates with presynaptic sites in both regions; "
                        "not a direct region-to-region synapse count"
                    ),
                }
            )
        return result


_codex_service: Optional[CodexService] = None


def get_codex_service() -> CodexService:
    global _codex_service
    if _codex_service is None:
        _codex_service = CodexService()
    return _codex_service
