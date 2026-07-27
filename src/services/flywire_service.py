"""Unified access to public FlyWire data through CAVE and fafbseg.

This module intentionally never fabricates neurons or synapses.  A caller can
therefore distinguish a real empty result from an unavailable remote service.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from time import monotonic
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
from .codex_service import CodexDataError, get_codex_service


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
        self._last_live_error: Optional[str] = None
        self._live_disabled_until: float = 0.0
        self._morphology_provenance: dict[str, Any] = {}
        self._synapse_provenance: dict[str, Any] = {}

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

    @property
    def visualization_provenance(self) -> dict[str, Any]:
        """Return the source actually used for the most recent morphology fetch."""
        return {
            **self.provenance,
            **self._morphology_provenance,
            **self._synapse_provenance,
        }

    def _set_synapse_provenance(
        self,
        *,
        data_source: str,
        dataset: int | str,
        materialization: int | str,
        live: bool,
        fallback: bool,
        primary_error: Optional[str] = None,
    ) -> None:
        self._synapse_provenance = {
            "synapse_data_source": data_source,
            "synapse_dataset": dataset,
            "synapse_materialization": materialization,
            "synapse_snapshot": materialization if isinstance(materialization, int) else None,
            "synapse_live": live,
            "synapse_fallback": fallback,
        }
        if primary_error:
            self._synapse_provenance["synapse_primary_error"] = primary_error

    def _set_morphology_provenance(
        self,
        *,
        data_source: str,
        dataset: int | str,
        materialization: int | str,
        live: bool,
        fallback: bool,
        source: Optional[str] = None,
        primary_error: Optional[str] = None,
    ) -> None:
        self._morphology_provenance = {
            "data_source": data_source,
            "dataset": dataset,
            "materialization": materialization,
            "snapshot": materialization if isinstance(materialization, int) else None,
            "live": live,
            "morphology_fallback": fallback,
        }
        if source:
            self._morphology_provenance["segmentation_source"] = source
        if primary_error:
            self._morphology_provenance["morphology_primary_error"] = primary_error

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
            self._use_codex_fallback(exc)
            logger.error("Unable to connect to CAVE datastack %s: %s", self.datastack, exc)

    def require_client(self) -> Any:
        if self.client is None:
            detail = f": {self._last_live_error}" if self._last_live_error else ""
            raise FlyWireDataError(
                f"CAVE datastack {self.datastack!r} is unavailable{detail}; "
                "no mock data was generated"
            )
        return self.client

    @staticmethod
    def _is_live_transport_error(exc: Exception) -> bool:
        text = str(exc).lower()
        return any(
            marker in text
            for marker in (
                "ssl", "certificate_verify_failed", "self-signed certificate",
                "connection", "timed out", "timeout", "502", "503", "504",
                "ingress", "name resolution",
            )
        )

    def _use_codex_fallback(self, exc: Exception) -> bool:
        error_text = str(exc)
        if "is in cooldown after a transport failure" not in error_text:
            self._last_live_error = error_text
        enabled = bool(settings.CAVE_FALLBACK_TO_CODEX)
        if enabled and self._is_live_transport_error(exc):
            self._live_disabled_until = monotonic() + max(
                1, int(settings.CAVE_FAILURE_COOLDOWN_SECONDS)
            )
            logger.warning(
                "CAVE live service unavailable; using official Codex v%s fallback: %s",
                settings.CODEX_SNAPSHOT,
                exc,
            )
            return True
        return False

    def connection_status(self) -> dict[str, Any]:
        """Probe CAVE and report the safe official fallback without disabling TLS."""
        try:
            client = self.require_client()
            versions = client.materialize.get_versions()
            self._last_live_error = None
            self._live_disabled_until = 0.0
            return {
                "success": True,
                "live_cave": True,
                "fallback_available": bool(settings.CAVE_FALLBACK_TO_CODEX),
                "versions": list(versions)[-5:],
                **self.provenance,
            }
        except Exception as exc:
            self._use_codex_fallback(exc)
            return {
                "success": bool(settings.CAVE_FALLBACK_TO_CODEX),
                "live_cave": False,
                "fallback_available": bool(settings.CAVE_FALLBACK_TO_CODEX),
                "error": str(exc),
                "security": "TLS verification remains enabled; verify=False is never used",
                **get_codex_service().provenance,
            }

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
        if self._last_live_error and monotonic() < self._live_disabled_until:
            raise FlyWireDataError(
                f"CAVE live service is in cooldown after a transport failure: {self._last_live_error}"
            )
        client = self.require_client()
        query_kwargs = {**self._materialization_kwargs(), **kwargs}
        try:
            result = client.materialize.query_table(table, **query_kwargs)
            self._last_live_error = None
            self._live_disabled_until = 0.0
            return result
        except TypeError:
            # Older clients may not accept materialization_version on public data.
            query_kwargs.pop("materialization_version", None)
            result = client.materialize.query_table(table, **query_kwargs)
            self._last_live_error = None
            self._live_disabled_until = 0.0
            return result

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
            try:
                meshes = flywire.get_mesh_neuron(ids, **kwargs)
            except TypeError:
                legacy_kwargs = dict(kwargs)
                legacy_kwargs.pop("dataset", None)
                meshes = flywire.get_mesh_neuron(ids, **legacy_kwargs)
            self._set_morphology_provenance(
                data_source="FlyWire live public segmentation via fafbseg",
                dataset=self.dataset,
                materialization=self.materialization,
                live=True,
                fallback=False,
            )
            return meshes
        except Exception as primary_exc:
            fallback_dataset = str(settings.FLYWIRE_MORPHOLOGY_FALLBACK_DATASET).strip()
            public_dataset = str(self.dataset).lower() in {"public", "flywire_public"}
            if (
                not fallback_dataset
                or not public_dataset
                or not self._is_live_transport_error(primary_exc)
            ):
                raise FlyWireDataError(f"Failed to fetch FlyWire mesh: {primary_exc}") from primary_exc
            fallback_kwargs = dict(kwargs)
            fallback_kwargs["dataset"] = fallback_dataset
            logger.warning(
                "Live FlyWire mesh endpoint unavailable; retrying official %s snapshot: %s",
                fallback_dataset,
                primary_exc,
            )
            try:
                meshes = flywire.get_mesh_neuron(ids, **fallback_kwargs)
            except Exception as fallback_exc:
                raise FlyWireDataError(
                    "Failed to fetch FlyWire mesh from both live public segmentation "
                    f"and official {fallback_dataset} snapshot. Live error: {primary_exc}; "
                    f"snapshot error: {fallback_exc}"
                ) from fallback_exc
            snapshot_match = re.search(r"(\d+)$", fallback_dataset)
            snapshot = int(snapshot_match.group(1)) if snapshot_match else fallback_dataset
            self._set_morphology_provenance(
                data_source="FlyWire official public flat snapshot via fafbseg",
                dataset=fallback_dataset,
                materialization=snapshot,
                live=False,
                fallback=True,
                source=f"precomputed://gs://flywire_v141_m{snapshot}",
                primary_error=str(primary_exc),
            )
            return meshes

    def get_skeletons(self, root_ids: int | Iterable[int], method: Optional[str] = None) -> Any:
        ids = self.normalize_root_ids(root_ids)
        flywire = self.require_flywire()
        strategy = (method or settings.FLYWIRE_SKELETON_METHOD).lower()
        skeleton_dataset = self._skeleton_dataset()
        self._morphology_provenance = {}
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
                import navis
            except ImportError as exc:
                raise FlyWireDataError(
                    "navis is required to skeletonize current public FlyWire meshes"
                ) from exc

            # fafbseg's multi-root branch validates every ID through CAVE before
            # reading the public precomputed files.  A scalar request skips that
            # unnecessary /materialize/version call, which is essential on
            # networks whose proxy injects an untrusted certificate.
            skeleton_by_id: dict[int, Any] = {}
            precomputed_errors: dict[int, str] = {}
            for root_id in ids:
                kwargs = {
                    "dataset": skeleton_dataset,
                    "omit_failures": False,
                    "progress": False,
                }
                try:
                    try:
                        fetched = flywire.get_skeletons(root_id, **kwargs)
                    except TypeError:
                        kwargs.pop("progress", None)
                        fetched = flywire.get_skeletons(root_id, **kwargs)
                    fetched_items = (
                        list(fetched)
                        if fetched.__class__.__name__ == "NeuronList"
                        else list(fetched)
                        if isinstance(fetched, (list, tuple))
                        else [fetched]
                    )
                    neuron = next(
                        (
                            item
                            for item in fetched_items
                            if hasattr(item, "nodes") and len(item.nodes) > 0
                        ),
                        None,
                    )
                    if neuron is None:
                        raise FlyWireDataError("precomputed skeleton is empty")
                    skeleton_by_id[root_id] = neuron
                except Exception as exc:
                    precomputed_errors[root_id] = str(exc)

            missing_ids = [root_id for root_id in ids if root_id not in skeleton_by_id]
            if missing_ids:
                logger.warning(
                    "No usable precomputed skeleton for %s in release %s; "
                    "skeletonizing their real FlyWire meshes",
                    missing_ids,
                    skeleton_dataset,
                )
                meshes = self.get_mesh_neurons(missing_ids, lod=settings.FLYWIRE_LOD)
                generated = navis.skeletonize(meshes)
                generated_items = (
                    list(generated)
                    if generated.__class__.__name__ == "NeuronList"
                    else list(generated)
                    if isinstance(generated, (list, tuple))
                    else [generated]
                )
                if len(generated_items) != len(missing_ids):
                    raise FlyWireDataError(
                        "Mesh skeletonization returned "
                        f"{len(generated_items)} neuron(s) for {len(missing_ids)} root ID(s)"
                    )
                for root_id, neuron in zip(missing_ids, generated_items):
                    skeleton_by_id[root_id] = neuron
                self._morphology_provenance.update(
                    {
                        "skeleton_strategy": "precomputed_then_mesh_skeletonization",
                        "precomputed_skeleton_dataset": skeleton_dataset,
                        "mesh_skeletonized_root_ids": missing_ids,
                        "precomputed_skeleton_errors": precomputed_errors,
                    }
                )
            else:
                self._set_morphology_provenance(
                    data_source="FlyWire official precomputed skeletons via fafbseg",
                    dataset=skeleton_dataset,
                    materialization=skeleton_dataset,
                    live=False,
                    fallback=str(self.dataset).lower() in {"public", "flywire_public"},
                    source=(
                        "https://flyem.mrc-lmb.cam.ac.uk/flyconnectome/"
                        f"flywire_skeletons_{skeleton_dataset}"
                    ),
                )
                self._morphology_provenance["skeleton_strategy"] = "precomputed_scalar"

            return navis.NeuronList([skeleton_by_id[root_id] for root_id in ids])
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
        self._synapse_provenance = {}
        materialization: int | str = self.materialization
        if materialization == "latest":
            materialization = "auto"
        kwargs = {
            "attach": attach,
            "transmitters": transmitters,
            "neuropils": neuropils,
            "materialization": materialization,
            "dataset": self.dataset,
            "progress": False,
        }
        try:
            try:
                result = flywire.get_synapses(ids, **kwargs)
            except TypeError:
                legacy_kwargs = dict(kwargs)
                legacy_kwargs.pop("materialization", None)
                legacy_kwargs.pop("dataset", None)
                legacy_kwargs.pop("progress", None)
                result = flywire.get_synapses(ids, **legacy_kwargs)
            self._set_synapse_provenance(
                data_source="FlyWire live CAVE synapses via fafbseg",
                dataset=self.dataset,
                materialization=self.materialization,
                live=True,
                fallback=False,
            )
            return result
        except Exception as primary_exc:
            public_dataset = str(self.dataset).lower() in {"public", "flywire_public"}
            if not public_dataset or not self._use_codex_fallback(primary_exc):
                raise FlyWireDataError(
                    f"Failed to fetch FlyWire synapses: {primary_exc}"
                ) from primary_exc
            try:
                codex = get_codex_service()
                result = codex.get_synapse_coordinates(ids)
            except Exception as fallback_exc:
                raise FlyWireDataError(
                    "Failed to fetch synapses from both live CAVE and the official "
                    f"Codex v{settings.CODEX_SNAPSHOT} coordinate release. "
                    f"CAVE error: {primary_exc}; Codex error: {fallback_exc}"
                ) from fallback_exc
            self._set_synapse_provenance(
                data_source="FlyWire Codex official synapse coordinates",
                dataset=codex.dataset,
                materialization=codex.snapshot,
                live=False,
                fallback=True,
                primary_error=str(primary_exc),
            )
            return result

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
        try:
            return self._connections(root_id, "downstream", threshold)
        except Exception as exc:
            if not self._use_codex_fallback(exc):
                raise
            result = get_codex_service().get_partners(
                root_id, direction="downstream", threshold=threshold
            )
            return [
                SynapseConnection(
                    item["partner_id"], item["synapse_count"], item.get("nt_type")
                )
                for item in result["partners"]
            ]

    def get_upstream_partners(self, root_id: int, threshold: int = 5) -> list[SynapseConnection]:
        try:
            return self._connections(root_id, "upstream", threshold)
        except Exception as exc:
            if not self._use_codex_fallback(exc):
                raise
            result = get_codex_service().get_partners(
                root_id, direction="upstream", threshold=threshold
            )
            return [
                SynapseConnection(
                    item["partner_id"], item["synapse_count"], item.get("nt_type")
                )
                for item in result["partners"]
            ]

    def get_neuron_location(self, root_id: int) -> Optional[NeuronLocation]:
        root_id = self.normalize_root_ids(root_id)[0]
        try:
            table = self._query_table(self.NUCLEI_TABLE, filter_in_dict={"pt_root_id": [root_id]})
        except Exception as exc:
            if not self._use_codex_fallback(exc):
                raise FlyWireDataError(f"Failed to query neuron location: {exc}") from exc
            fallback = get_codex_service().get_neuron_location(root_id)
            if not fallback:
                return None
            return NeuronLocation(
                root_id,
                fallback["x"], fallback["y"], fallback["z"],
                fallback.get("supervoxel_id"),
            )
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
        try:
            location = self.get_neuron_location(root_id)
            downstream = self.get_downstream_partners(root_id)
            upstream = self.get_upstream_partners(root_id)
        except Exception as exc:
            if self._use_codex_fallback(exc):
                return get_codex_service().get_neuron_info(root_id)
            raise
        source_metadata = (
            get_codex_service().provenance if self._last_live_error else self.provenance
        )
        return {
            "success": True,
            "root_id": int(root_id),
            "location": (
                {"x": location.x, "y": location.y, "z": location.z} if location else None
            ),
            "downstream_count": len(downstream),
            "upstream_count": len(upstream),
            "total_connections": len(downstream) + len(upstream),
            **source_metadata,
            **({"live_cave_error": self._last_live_error} if self._last_live_error else {}),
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
            if self._use_codex_fallback(exc):
                try:
                    return get_codex_service().neuropil_summary(
                        source_neuropil, target_neuropil
                    )
                except CodexDataError as fallback_exc:
                    return {"success": False, "error": str(fallback_exc), **self.provenance}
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
            if self._use_codex_fallback(exc):
                field = classification_system or "super_class"
                try:
                    return get_codex_service().annotation_stats(field)
                except CodexDataError as fallback_exc:
                    return {"success": False, "error": str(fallback_exc), **self.provenance}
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
            if self._use_codex_fallback(exc):
                try:
                    summary = get_codex_service().neuropil_summary(
                        neuropil_prefix, nt_type=nt_type
                    )
                    total = max(1, int(summary.get("synapse_count", 0)))
                    summary["nt_distribution"] = {
                        name: {
                            "count": int(count),
                            "pct": round(100 * int(count) / total, 2),
                        }
                        for name, count in summary.get("nt_distribution", {}).items()
                    }
                    return summary
                except CodexDataError as fallback_exc:
                    return {"success": False, "error": str(fallback_exc), **self.provenance}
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
