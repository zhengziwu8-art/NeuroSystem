"""Unified access to public FlyWire data through CAVE and fafbseg.

This module intentionally never fabricates neurons or synapses.  A caller can
therefore distinguish a real empty result from an unavailable remote service.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional, Sequence

import pandas as pd

try:
    from caveclient import CAVEclient

    CAVE_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised in dependency diagnostics
    CAVEclient = None
    CAVE_AVAILABLE = False

from ..utils.config import settings
from ..utils.logger import logger


class FlyWireDataError(RuntimeError):
    """Raised when real FlyWire data cannot be retrieved or validated."""


@dataclass(frozen=True)
class SynapseConnection:
    partner_id: int
    synapse_count: int
    nt_type: Optional[str] = None
    avg_score: float = 0.0


@dataclass(frozen=True)
class NeuronLocation:
    root_id: int
    x: float
    y: float
    z: float
    supervoxel_id: Optional[int] = None


class FlyWireService:
    """CAVE table queries plus morphology helpers backed by :mod:`fafbseg`."""

    SYNAPSE_TABLE = "synapses_nt_v1"
    ANNOTATION_TABLE = "hierarchical_neuron_annotations"
    NUCLEI_TABLE = "nuclei_v1"
    _NEUROPIL_TABLE_CANDIDATES = (
        "fly_synapses_neuropil_v6",
        "fly_synapses_neuropil_v3",
        "fly_synapses_neuropil_v2",
        "fly_synapses_neuropil",
    )
    _NT_COLUMNS = ("gaba", "ach", "glut", "oct", "ser", "da")
    _NT_NAMES = {
        "gaba": "GABA",
        "ach": "ACH",
        "glut": "GLUT",
        "oct": "OCT",
        "ser": "SER",
        "da": "DOP",
    }

    def __init__(
        self,
        datastack: Optional[str] = None,
        dataset: Optional[str] = None,
        materialization: Optional[int | str] = None,
        client: Any = None,
    ) -> None:
        self.datastack = datastack or settings.CAVE_DATASTACK
        self.dataset = dataset or settings.FLYWIRE_DATASET
        self.materialization = (
            materialization
            if materialization is not None
            else settings.FLYWIRE_MATERIALIZATION
        )
        self._client = client
        self._initialized = client is not None
        self._flywire: Any = None
        self._neuropil_table: Optional[str] = None

    @property
    def client(self) -> Any:
        if not self._initialized:
            self._initialize_client()
        return self._client

    @property
    def available(self) -> bool:
        return self.client is not None

    @property
    def provenance(self) -> dict[str, Any]:
        return {
            "data_source": "FlyWire CAVE/fafbseg",
            "datastack": self.datastack,
            "dataset": self.dataset,
            "materialization": self.materialization,
            "skeleton_dataset": self._skeleton_dataset(),
            "mock_data": False,
        }

    def _skeleton_dataset(self) -> int | str:
        """Return a release that has precomputed skeleton/L2 infrastructure."""
        if self.dataset in {"public", "flywire_public"}:
            value = self.materialization
            if isinstance(value, str) and value.isdigit():
                value = int(value)
            if value in {630, 783}:
                return value
            return int(settings.FLYWIRE_SKELETON_DATASET)
        return self.dataset

    def _initialize_client(self) -> None:
        self._initialized = True
        if not CAVE_AVAILABLE:
            logger.error("caveclient is not installed")
            return
        try:
            self._client = CAVEclient(self.datastack)
            logger.info("Connected to CAVE datastack %s", self.datastack)
        except Exception as exc:
            self._client = None
            logger.error("Unable to connect to CAVE datastack %s: %s", self.datastack, exc)

    def require_client(self) -> Any:
        if self.client is None:
            raise FlyWireDataError(
                f"CAVE datastack {self.datastack!r} is unavailable; no mock data was generated"
            )
        return self.client

    def require_flywire(self) -> Any:
        if self._flywire is None:
            try:
                from fafbseg import flywire
            except ImportError as exc:
                raise FlyWireDataError(
                    "fafbseg is required for FlyWire morphology and Neuroglancer functions"
                ) from exc
            try:
                flywire.set_default_dataset(self.dataset)
            except Exception as exc:
                raise FlyWireDataError(
                    f"Unable to select fafbseg dataset {self.dataset!r}: {exc}"
                ) from exc
            self._flywire = flywire
        return self._flywire

    def _materialization_kwargs(self) -> dict[str, Any]:
        value = self.materialization
        if isinstance(value, int):
            return {"materialization_version": value}
        if isinstance(value, str) and value.isdigit():
            return {"materialization_version": int(value)}
        return {}

    def _query_table(self, table: str, **kwargs: Any) -> pd.DataFrame:
        client = self.require_client()
        query_kwargs = {**self._materialization_kwargs(), **kwargs}
        try:
            return client.materialize.query_table(table, **query_kwargs)
        except TypeError:
            # Older clients may not accept materialization_version on public data.
            query_kwargs.pop("materialization_version", None)
            return client.materialize.query_table(table, **query_kwargs)

    def _query_pages(
        self,
        table: str,
        *,
        max_rows: Optional[int] = None,
        **kwargs: Any,
    ) -> tuple[pd.DataFrame, bool]:
        page_size = max(1, int(settings.CAVE_PAGE_SIZE))
        ceiling = int(max_rows or settings.CAVE_MAX_ROWS)
        pages: list[pd.DataFrame] = []
        offset = 0
        truncated = False
        while offset < ceiling:
            limit = min(page_size, ceiling - offset)
            page = self._query_table(table, limit=limit, offset=offset, **kwargs)
            if page is None or page.empty:
                break
            pages.append(page)
            offset += len(page)
            if len(page) < limit:
                break
            if offset >= ceiling:
                truncated = True
        if not pages:
            return pd.DataFrame(), False
        return pd.concat(pages, ignore_index=True), truncated

    @staticmethod
    def normalize_root_ids(root_ids: int | Iterable[int]) -> list[int]:
        values = [root_ids] if isinstance(root_ids, int) else list(root_ids)
        normalized: list[int] = []
        for value in values:
            try:
                root_id = int(value)
            except (TypeError, ValueError) as exc:
                raise FlyWireDataError(f"Invalid FlyWire root ID: {value!r}") from exc
            if root_id <= 0:
                raise FlyWireDataError(f"FlyWire root IDs must be positive: {root_id}")
            if root_id not in normalized:
                normalized.append(root_id)
        if not normalized:
            raise FlyWireDataError("At least one FlyWire root ID is required")
        return normalized

    def validate_root_ids(self, root_ids: int | Iterable[int]) -> dict[str, Any]:
        ids = self.normalize_root_ids(root_ids)
        flywire = self.require_flywire()
        try:
            latest = flywire.is_latest_root(ids, dataset=self.dataset)
        except TypeError:
            latest = flywire.is_latest_root(ids)
        flags = [bool(value) for value in list(latest)]
        stale = [root_id for root_id, current in zip(ids, flags) if not current]
        return {"valid": not stale, "root_ids": ids, "stale_root_ids": stale, **self.provenance}

    def get_mesh_neurons(self, root_ids: int | Iterable[int], lod: Optional[int] = None) -> Any:
        ids = self.normalize_root_ids(root_ids)
        flywire = self.require_flywire()
        kwargs = {"lod": settings.FLYWIRE_LOD if lod is None else int(lod), "dataset": self.dataset}
        try:
            return flywire.get_mesh_neuron(ids, **kwargs)
        except TypeError:
            kwargs.pop("dataset", None)
            return flywire.get_mesh_neuron(ids, **kwargs)
        except Exception as exc:
            raise FlyWireDataError(f"Failed to fetch FlyWire mesh: {exc}") from exc

    def get_skeletons(self, root_ids: int | Iterable[int], method: Optional[str] = None) -> Any:
        ids = self.normalize_root_ids(root_ids)
        flywire = self.require_flywire()
        strategy = (method or settings.FLYWIRE_SKELETON_METHOD).lower()
        skeleton_dataset = self._skeleton_dataset()
        try:
            use_l2 = strategy == "l2" or (
                strategy == "auto" and skeleton_dataset not in {630, 783}
            )
            if use_l2:
                try:
                    result = [
                        flywire.get_l2_skeleton(root_id, refine=True, dataset=skeleton_dataset)
                        for root_id in ids
                    ]
                    try:
                        import navis

                        return navis.NeuronList(result)
                    except ImportError:
                        return result
                except Exception as exc:
                    if "does not have an L2 Cache" not in str(exc):
                        raise
                    logger.warning(
                        "Dataset %s has no L2 cache; falling back to get_skeletons",
                        skeleton_dataset,
                    )
            try:
                skeletons = flywire.get_skeletons(
                    ids, dataset=skeleton_dataset, omit_failures=False
                )
            except TypeError:
                skeletons = flywire.get_skeletons(ids)
            items = list(skeletons) if hasattr(skeletons, "__iter__") else [skeletons]
            valid = [
                neuron
                for neuron in items
                if hasattr(neuron, "nodes") and len(neuron.nodes) > 0
            ]
            if len(valid) == len(ids):
                return skeletons

            # Public IDs may be newer than the latest precomputed skeleton
            # release (783).  Skeletonizing their real mesh keeps morphology
            # truthful while avoiding an empty placeholder TreeNeuron.
            logger.warning(
                "No precomputed skeleton for %s in release %s; skeletonizing real mesh",
                ids,
                skeleton_dataset,
            )
            try:
                import navis
            except ImportError as exc:
                raise FlyWireDataError(
                    "navis is required to skeletonize current public FlyWire meshes"
                ) from exc
            meshes = self.get_mesh_neurons(ids, lod=settings.FLYWIRE_LOD)
            return navis.skeletonize(meshes)
        except Exception as exc:
            raise FlyWireDataError(f"Failed to fetch FlyWire skeleton: {exc}") from exc

    def get_synapses(
        self,
        root_ids: int | Iterable[int],
        *,
        attach: bool = False,
        transmitters: bool = True,
        neuropils: bool = True,
    ) -> Any:
        ids = self.normalize_root_ids(root_ids)
        flywire = self.require_flywire()
        materialization: int | str = self.materialization
        if materialization == "latest":
            materialization = "auto"
        kwargs = {
            "attach": attach,
            "transmitters": transmitters,
            "neuropils": neuropils,
            "materialization": materialization,
        }
        try:
            return flywire.get_synapses(ids, **kwargs)
        except TypeError:
            kwargs.pop("materialization", None)
            return flywire.get_synapses(ids, **kwargs)
        except Exception as exc:
            raise FlyWireDataError(f"Failed to fetch FlyWire synapses: {exc}") from exc

    def get_neuropil_volumes(self, neuropils: Optional[str | Sequence[str]] = None) -> Any:
        flywire = self.require_flywire()
        try:
            return flywire.get_neuropil_volumes(neuropils)
        except Exception as exc:
            raise FlyWireDataError(f"Failed to fetch neuropil volumes: {exc}") from exc

    def mirror_neurons(self, neurons: Any) -> Any:
        try:
            import navis
        except ImportError as exc:
            raise FlyWireDataError("navis is required to mirror FlyWire neurons") from exc
        try:
            template: Any = settings.FLYWIRE_MIRROR_TEMPLATE
            if str(template).upper() == "FLYWIRE":
                try:
                    import flybrains
                except ImportError as exc:
                    raise FlyWireDataError(
                        "flybrains is required for the FLYWIRE mirror template"
                    ) from exc
                template = flybrains.FLYWIRE
            return navis.mirror_brain(neurons, template=template)
        except Exception as exc:
            raise FlyWireDataError(f"Failed to mirror FlyWire neurons: {exc}") from exc

    def get_neuroglancer_url(
        self,
        root_ids: Sequence[int],
        center_coord: Optional[tuple[float, float, float]] = None,
    ) -> str:
        del center_coord  # encode_url chooses a useful view from the selected segments.
        ids = self.normalize_root_ids(root_ids)[:50]
        flywire = self.require_flywire()
        try:
            return str(flywire.encode_url(segments=ids, dataset=self.dataset, open=False))
        except TypeError:
            return str(flywire.encode_url(segments=ids, open=False))
        except Exception as exc:
            raise FlyWireDataError(f"Failed to create Neuroglancer URL: {exc}") from exc

    def _connections(self, root_id: int, direction: str, threshold: int) -> list[SynapseConnection]:
        root_id = self.normalize_root_ids(root_id)[0]
        if direction == "downstream":
            filter_column, partner_column = "pre_pt_root_id", "post_pt_root_id"
        elif direction == "upstream":
            filter_column, partner_column = "post_pt_root_id", "pre_pt_root_id"
        else:
            raise ValueError("direction must be upstream or downstream")
        try:
            table = self._query_table(
                self.SYNAPSE_TABLE,
                filter_in_dict={filter_column: [root_id]},
            )
        except Exception as exc:
            raise FlyWireDataError(f"Failed to query {direction} partners: {exc}") from exc
        if table.empty or partner_column not in table:
            return []
        # Background (0) and autapses are not biological partners.
        table = table[table[partner_column].fillna(0).astype("uint64") != 0]
        table = table[table[partner_column].astype("uint64") != root_id]
        if table.empty:
            return []
        score_column = next(
            (name for name in ("cleft_score", "connection_score", "score") if name in table),
            None,
        )
        nt_columns = [name for name in self._NT_COLUMNS if name in table]
        connections: list[SynapseConnection] = []
        for partner_id, rows in table.groupby(partner_column, sort=False):
            if len(rows) < max(1, int(threshold)):
                continue
            nt_type = None
            if nt_columns:
                means = rows[nt_columns].mean(numeric_only=True)
                if not means.empty and float(means.max()) > 0:
                    nt_type = self._NT_NAMES.get(str(means.idxmax()))
            avg_score = float(rows[score_column].mean()) if score_column else 0.0
            connections.append(SynapseConnection(int(partner_id), len(rows), nt_type, avg_score))
        return sorted(connections, key=lambda item: item.synapse_count, reverse=True)

    def get_downstream_partners(self, root_id: int, threshold: int = 5) -> list[SynapseConnection]:
        return self._connections(root_id, "downstream", threshold)

    def get_upstream_partners(self, root_id: int, threshold: int = 5) -> list[SynapseConnection]:
        return self._connections(root_id, "upstream", threshold)

    def get_neuron_location(self, root_id: int) -> Optional[NeuronLocation]:
        root_id = self.normalize_root_ids(root_id)[0]
        try:
            table = self._query_table(self.NUCLEI_TABLE, filter_in_dict={"pt_root_id": [root_id]})
        except Exception as exc:
            raise FlyWireDataError(f"Failed to query neuron location: {exc}") from exc
        if table.empty:
            return None
        row = table.iloc[0]
        position = row.get("pt_position")
        if position is None or len(position) < 3:
            return None
        supervoxel = row.get("pt_supervoxel_id")
        return NeuronLocation(
            root_id,
            float(position[0]),
            float(position[1]),
            float(position[2]),
            None if pd.isna(supervoxel) else int(supervoxel),
        )

    def get_neuron_info(self, root_id: int) -> dict[str, Any]:
        location = self.get_neuron_location(root_id)
        downstream = self.get_downstream_partners(root_id)
        upstream = self.get_upstream_partners(root_id)
        return {
            "success": True,
            "root_id": int(root_id),
            "location": (
                {"x": location.x, "y": location.y, "z": location.z} if location else None
            ),
            "downstream_count": len(downstream),
            "upstream_count": len(upstream),
            "total_connections": len(downstream) + len(upstream),
            **self.provenance,
        }

    def _get_neuropil_table(self) -> Optional[str]:
        if self._neuropil_table:
            return self._neuropil_table
        try:
            tables = set(self.require_client().materialize.get_tables())
        except Exception as exc:
            raise FlyWireDataError(f"Failed to list CAVE tables: {exc}") from exc
        for candidate in self._NEUROPIL_TABLE_CANDIDATES:
            if candidate in tables:
                self._neuropil_table = candidate
                return candidate
        discovered = sorted((name for name in tables if "neuropil" in name.lower()), reverse=True)
        self._neuropil_table = discovered[0] if discovered else None
        return self._neuropil_table

    @staticmethod
    def _region_names(prefix: str) -> list[str]:
        prefix = prefix.strip().upper()
        compound = {
            "MB": [
                "MB_CA_L", "MB_CA_R", "MB_ML_L", "MB_ML_R",
                "MB_PED_L", "MB_PED_R", "MB_VL_L", "MB_VL_R",
            ],
        }
        if prefix in compound:
            return compound[prefix]
        if prefix.endswith(("_L", "_R")):
            return [prefix]
        return [prefix, f"{prefix}_L", f"{prefix}_R"]

    def _query_neuropil(self, prefix: str, max_rows: Optional[int] = None) -> tuple[pd.DataFrame, bool]:
        table = self._get_neuropil_table()
        if not table:
            raise FlyWireDataError("No neuropil synapse table is available in this datastack")
        names = self._region_names(prefix)
        data, truncated = self._query_pages(
            table,
            max_rows=max_rows,
            filter_in_dict={"neuropil": names},
        )
        if not data.empty and "neuropil" in data:
            # Exact filtering is repeated locally for old CAVE deployments.
            data = data[data["neuropil"].astype(str).str.upper().isin(names)]
        return data, truncated

    def query_neuropil_pathway(
        self,
        source_neuropil: str,
        target_neuropil: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> dict[str, Any]:
        try:
            source, source_truncated = self._query_neuropil(source_neuropil, limit)
            root_column = "pre_pt_root_id" if "pre_pt_root_id" in source else "pre_root_id"
            source_ids = set(source[root_column].dropna().astype("uint64")) if root_column in source else set()
            result: dict[str, Any] = {
                "success": True,
                "source": source_neuropil,
                "source_synapses": len(source),
                "source_neuron_count": len(source_ids),
                "truncated": source_truncated,
                "method": "server-filtered neuropil synapse rows",
                "table": self._get_neuropil_table(),
                **self.provenance,
            }
            if target_neuropil:
                target, target_truncated = self._query_neuropil(target_neuropil, limit)
                target_root_column = (
                    "pre_pt_root_id" if "pre_pt_root_id" in target else "pre_root_id"
                )
                target_ids = (
                    set(target[target_root_column].dropna().astype("uint64"))
                    if target_root_column in target
                    else set()
                )
                shared = source_ids & target_ids
                result.update(
                    {
                        "target": target_neuropil,
                        "target_synapses": len(target),
                        "target_neuron_count": len(target_ids),
                        "shared_neurons": len(shared),
                        "shared_root_ids": [int(value) for value in sorted(shared)[:100]],
                        "truncated": source_truncated or target_truncated,
                        "interpretation": (
                            "projection candidates with presynaptic sites in both regions; "
                            "this is not a direct region-to-region synapse count"
                        ),
                    }
                )
            else:
                result.update(
                    {
                        "synapse_count": len(source),
                        "neuron_count": len(source_ids),
                        "distribution": (
                            source["neuropil"].value_counts().to_dict()
                            if "neuropil" in source
                            else {}
                        ),
                    }
                )
            return result
        except Exception as exc:
            logger.error("Neuropil pathway query failed: %s", exc)
            return {"success": False, "error": str(exc), **self.provenance}

    def query_annotation_stats(self, classification_system: Optional[str] = None) -> dict[str, Any]:
        try:
            filters = (
                {"filter_equal_dict": {"classification_system": classification_system}}
                if classification_system
                else {}
            )
            table, truncated = self._query_pages(self.ANNOTATION_TABLE, **filters)
            result: dict[str, Any] = {
                "success": True,
                "total_annotations": len(table),
                "unique_neurons": int(table["pt_root_id"].nunique()) if "pt_root_id" in table else 0,
                "truncated": truncated,
                **self.provenance,
            }
            if classification_system:
                result.update(
                    {
                        "system": classification_system,
                        "categories": table.get("cell_type", pd.Series(dtype=str)).value_counts().head(15).to_dict(),
                    }
                )
                result["category_count"] = len(result["categories"])
            else:
                result["by_system"] = {}
                if "classification_system" in table:
                    for system_name, subset in table.groupby("classification_system"):
                        result["by_system"][str(system_name)] = {
                            "count": len(subset),
                            "top_categories": subset.get("cell_type", pd.Series(dtype=str)).value_counts().head(5).to_dict(),
                        }
            return result
        except Exception as exc:
            return {"success": False, "error": str(exc), **self.provenance}

    def query_neuropil_nt_distribution(
        self, neuropil_prefix: str, nt_type: Optional[str] = None
    ) -> dict[str, Any]:
        try:
            table, truncated = self._query_neuropil(neuropil_prefix)
            root_column = "pre_pt_root_id" if "pre_pt_root_id" in table else "pre_root_id"
            nt_columns = [column for column in self._NT_COLUMNS if column in table]
            result: dict[str, Any] = {
                "success": True,
                "neuropil_prefix": neuropil_prefix,
                "synapse_count": len(table),
                "neuron_count": int(table[root_column].nunique()) if root_column in table else 0,
                "table": self._get_neuropil_table(),
                "truncated": truncated,
                **self.provenance,
            }
            if nt_columns and not table.empty:
                counts = table[nt_columns].idxmax(axis=1).value_counts()
                result["nt_distribution"] = {
                    self._NT_NAMES.get(name, name.upper()): {
                        "count": int(count),
                        "pct": round(100 * int(count) / len(table), 2),
                    }
                    for name, count in counts.items()
                }
            else:
                result["nt_distribution"] = {}
            requested = nt_type.lower() if nt_type else None
            if requested == "dop":
                requested = "da"
            if requested and requested in nt_columns:
                result.update(
                    {
                        "nt_type": self._NT_NAMES.get(requested, requested.upper()),
                        "mean_score": float(table[requested].mean()) if not table.empty else 0.0,
                        "synapses_with_nt": result["nt_distribution"].get(
                            self._NT_NAMES.get(requested, requested.upper()), {}
                        ).get("count", 0),
                    }
                )
            return result
        except Exception as exc:
            return {"success": False, "error": str(exc), **self.provenance}

    def get_circuit_data(
        self, root_id: int, threshold: int = 5, direction: str = "both"
    ) -> dict[str, Any]:
        root_id = self.normalize_root_ids(root_id)[0]
        location = self.get_neuron_location(root_id)
        upstream = self.get_upstream_partners(root_id, threshold) if direction in {"both", "upstream"} else []
        downstream = self.get_downstream_partners(root_id, threshold) if direction in {"both", "downstream"} else []
        all_ids = [root_id] + [item.partner_id for item in upstream[:10]] + [item.partner_id for item in downstream[:10]]
        return {
            "success": True,
            "center_neuron": root_id,
            "center_location": (
                {"x": location.x, "y": location.y, "z": location.z} if location else None
            ),
            "upstream": [item.__dict__ for item in upstream],
            "downstream": [item.__dict__ for item in downstream],
            "neuron_count": len(set(all_ids)),
            "connection_count": len(upstream) + len(downstream),
            "neuroglancer_url": self.get_neuroglancer_url(all_ids),
            **self.provenance,
        }


_flywire_service: Optional[FlyWireService] = None


def get_flywire_service() -> FlyWireService:
    global _flywire_service
    if _flywire_service is None:
        _flywire_service = FlyWireService()
    return _flywire_service
