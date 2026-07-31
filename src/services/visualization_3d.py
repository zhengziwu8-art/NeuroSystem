"""FlyWire morphology visualization built on fafbseg, navis and Plotly.

The render pipeline follows the FlyWire mirroring tutorial: fetch real meshes or
skeletons with ``fafbseg.flywire``, transform with ``navis.mirror_brain`` and use
Navis for both publication-style 2D figures and interactive Plotly HTML.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
from time import perf_counter
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

import pandas as pd

from ..utils.config import settings
from ..utils.logger import logger
from .flywire_service import FlyWireDataError, FlyWireService, get_flywire_service


class Visualization3DService:
    """Create reproducible render artifacts from real FlyWire morphology data."""

    VALID_MODES = {"mesh", "skeleton", "synapses", "mirror", "overlay", "circuit"}
    PALETTE = ("#b2182b", "#2166ac", "#1b9e77", "#d95f02", "#7570b3", "#e7298a")

    def __init__(
        self,
        output_dir: str | Path = "data/visualizations",
        flywire_service: Optional[FlyWireService] = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        matplotlib_cache = Path(settings.FLYWIRE_CACHE_DIR) / "matplotlib"
        matplotlib_cache.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("MPLCONFIGDIR", str(matplotlib_cache.resolve()))
        self.flywire = flywire_service or get_flywire_service()

    @staticmethod
    def _require_navis() -> Any:
        try:
            import navis
        except ImportError as exc:
            raise FlyWireDataError("navis is required for FlyWire visualization") from exc
        return navis

    @staticmethod
    def _require_plotly() -> Any:
        try:
            import plotly.graph_objects as go
        except ImportError as exc:
            raise FlyWireDataError("plotly is required for interactive 3D output") from exc
        return go

    @staticmethod
    def _items(value: Any) -> list[Any]:
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return list(value)
        try:
            # NeuronList is iterable while a single neuron generally is not.
            if value.__class__.__name__ == "NeuronList":
                return list(value)
        except Exception:
            pass
        return [value]

    @staticmethod
    def _synapse_coordinate_sets(table: Any) -> list[tuple[Any, str, str]]:
        if not isinstance(table, pd.DataFrame) or table.empty:
            return []
        sets: list[tuple[Any, str, str]] = []
        if all(column in table for column in ("x", "y", "z", "site_type")):
            site_styles = (
                ("pre", "presynaptic sites", "#e31a1c"),
                ("post", "postsynaptic sites", "#00bcd4"),
                ("pre_post", "internal synapses", "#984ea3"),
            )
            for site_type, label, color in site_styles:
                rows = table[table["site_type"].astype(str) == site_type]
                if not rows.empty:
                    sets.append(
                        (rows.loc[:, ["x", "y", "z"]].to_numpy(dtype=float), label, color)
                    )
            if sets:
                return sets
        candidates = (
            (("pre_x", "pre_y", "pre_z"), "presynaptic sites", "#e31a1c"),
            (("post_x", "post_y", "post_z"), "postsynaptic sites", "#00bcd4"),
        )
        for columns, label, color in candidates:
            if all(column in table for column in columns):
                sets.append((table.loc[:, list(columns)].to_numpy(dtype=float), label, color))
        if sets:
            return sets
        if all(column in table for column in ("x", "y", "z")):
            return [(table.loc[:, ["x", "y", "z"]].to_numpy(dtype=float), "synapses", "#00bcd4")]
        for column in ("ctr_pt_position", "pre_pt_position", "post_pt_position"):
            if column in table:
                values = table[column].dropna().tolist()
                if values and all(hasattr(value, "__len__") and len(value) >= 3 for value in values):
                    import numpy as np

                    return [(np.asarray([value[:3] for value in values], dtype=float), "synapses", "#00bcd4")]
        return []

    @staticmethod
    def _brain_template() -> Any:
        try:
            import flybrains
            import navis
        except ImportError as exc:
            raise FlyWireDataError("flybrains is required for the whole-brain backdrop") from exc
        volume = navis.Volume.from_object(flybrains.FLYWIRE.mesh_whole_brain)
        volume.color = (0.88, 0.88, 0.88, 0.12)
        return volume

    def _artifact_paths(
        self,
        root_ids: Sequence[int],
        mode: str,
        html_path: Optional[str | Path],
        png_path: Optional[str | Path],
    ) -> tuple[Path, Path]:
        token = "-".join(str(value) for value in root_ids[:4])
        if len(root_ids) > 4:
            token += f"-plus{len(root_ids) - 4}"
        stem = f"flywire_{token}_{mode}"
        html = Path(html_path) if html_path else self.output_dir / f"{stem}.html"
        png = Path(png_path) if png_path else self.output_dir / f"{stem}.png"
        html.parent.mkdir(parents=True, exist_ok=True)
        png.parent.mkdir(parents=True, exist_ok=True)
        return html, png

    def _prepare_scene(
        self,
        root_ids: Sequence[int],
        mode: str,
        *,
        lod: Optional[int],
        mirror: bool,
        include_brain: bool,
        neuropils: Optional[Sequence[str]],
    ) -> tuple[list[Any], list[str], Optional[pd.DataFrame], dict[str, Any]]:
        objects: list[Any] = []
        colors: list[str] = []
        backdrop_objects: list[Any] = []
        backdrop_colors: list[str] = []
        synapses: Optional[pd.DataFrame] = None
        effective_mode = "mirror" if mirror else mode

        if mode == "mesh":
            neurons = self.flywire.get_mesh_neurons(root_ids, lod=lod)
        else:
            neurons = self.flywire.get_skeletons(root_ids)
        neuron_items = self._items(neurons)
        if not neuron_items:
            raise FlyWireDataError("FlyWire returned no morphology for the requested root IDs")

        if include_brain:
            backdrop_objects.append(self._brain_template())
            backdrop_colors.append("#e6e6e6")
        if neuropils:
            volumes = self.flywire.get_neuropil_volumes(list(neuropils))
            volume_items = self._items(volumes)
            backdrop_objects.extend(volume_items)
            backdrop_colors.extend(["#d9d9d9"] * len(volume_items))

        if effective_mode in {"mirror", "overlay"}:
            mirrored = self.flywire.mirror_neurons(neurons)
            original_items = self._items(neurons)
            mirrored_items = self._items(mirrored)
            objects.extend(original_items)
            colors.extend(["#111111"] * len(original_items))
            objects.extend(mirrored_items)
            colors.extend(["#e31a1c"] * len(mirrored_items))
        else:
            objects.extend(neuron_items)
            if mode == "synapses":
                colors.extend(["#777777"] * len(neuron_items))
            else:
                colors.extend([self.PALETTE[index % len(self.PALETTE)] for index in range(len(neuron_items))])

        # Navis groups neurons before volumes internally. Keep the color vector in
        # that same order so a grey backdrop cannot inherit the neuron colour.
        objects.extend(backdrop_objects)
        colors.extend(backdrop_colors)

        if mode == "synapses":
            data = self.flywire.get_synapses(
                root_ids,
                attach=False,
                transmitters=True,
                neuropils=True,
            )
            if isinstance(data, pd.DataFrame):
                synapses = data

        metadata = {
            "representation": "mesh" if mode == "mesh" else "skeleton",
            "mirrored": effective_mode in {"mirror", "overlay"},
            "morphology_count": len(neuron_items),
            "synapse_count": 0 if synapses is None else len(synapses),
            "synapse_coordinate_source": (
                None if synapses is None else synapses.attrs.get("source_format")
            ),
            "brain_template": bool(include_brain),
            "neuropils": list(neuropils or []),
        }
        if mode == "synapses" and synapses is not None and synapses.empty:
            metadata["scene_warning"] = (
                "No synapse coordinates were found for these root IDs in the official "
                f"Codex v{settings.CODEX_SNAPSHOT} fallback snapshot; morphology was rendered."
            )
        return objects, colors, synapses, metadata

    def _plot_interactive(
        self,
        objects: list[Any],
        colors: list[str],
        synapses: Optional[pd.DataFrame],
        title: str,
        output: Path,
    ) -> None:
        navis = self._require_navis()
        go = self._require_plotly()
        try:
            figure = navis.plot3d(
                objects,
                backend="plotly",
                inline=False,
                color=colors,
                hover_id=True,
                title=title,
            )
        except TypeError:
            figure = navis.plot3d(objects, backend="plotly", color=colors)
        for coordinates, label, point_color in self._synapse_coordinate_sets(synapses):
            figure.add_trace(
                go.Scatter3d(
                    x=coordinates[:, 0],
                    y=coordinates[:, 1],
                    z=coordinates[:, 2],
                    mode="markers",
                    name=label or "synapses",
                    marker={"size": 2.5, "color": point_color, "opacity": 0.8},
                )
            )
        figure.update_layout(
            title=title,
            template="plotly_white",
            scene={"aspectmode": "data", "xaxis": {"visible": False}, "yaxis": {"visible": False}, "zaxis": {"visible": False}},
            margin={"l": 0, "r": 0, "t": 42, "b": 0},
        )
        figure.write_html(str(output), include_plotlyjs=True, full_html=True)

    def _plot_static(
        self,
        objects: list[Any],
        colors: list[str],
        synapses: Optional[pd.DataFrame],
        title: str,
        output: Path,
    ) -> None:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        navis = self._require_navis()
        try:
            figure, axis = navis.plot2d(
                objects,
                method="3d_complex",
                color=colors,
                figsize=(9, 7),
            )
        except TypeError:
            figure, axis = navis.plot2d(objects, color=colors)
        for coordinates, _, point_color in self._synapse_coordinate_sets(synapses):
            if not hasattr(axis, "scatter"):
                continue
            try:
                axis.scatter(
                    coordinates[:, 0], coordinates[:, 1], coordinates[:, 2],
                    s=5, c=point_color, alpha=0.85, depthshade=False,
                )
            except TypeError:
                axis.scatter(coordinates[:, 0], coordinates[:, 1], s=5, c=point_color, alpha=0.85)
        if hasattr(axis, "view_init"):
            axis.view_init(elev=-90, azim=-90)
        axis.set_axis_off()
        axis.set_title(title)
        figure.patch.set_facecolor("white")
        figure.savefig(output, dpi=220, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    def visualize(
        self,
        root_ids: int | Iterable[int],
        *,
        mode: str = "mesh",
        dataset: Optional[str] = None,
        materialization: Optional[int | str] = None,
        lod: Optional[int] = None,
        mirror: bool = False,
        include_brain: bool = False,
        neuropils: Optional[Sequence[str]] = None,
        export_html: bool = True,
        export_png: bool = True,
        html_path: Optional[str | Path] = None,
        png_path: Optional[str | Path] = None,
    ) -> dict[str, Any]:
        requested_mode = mode.lower().strip()
        aliases = {"auto": "mesh", "enhanced": "synapses", "webgl": "skeleton", "demo": "mesh"}
        requested_mode = aliases.get(requested_mode, requested_mode)
        if requested_mode not in self.VALID_MODES:
            return {"status": "error", "error": f"Unsupported visualization mode: {mode}"}
        if requested_mode == "overlay":
            requested_mode = "mirror"
        try:
            started = perf_counter()
            timings_ms: dict[str, float] = {}
            root_id_list = self.flywire.normalize_root_ids(root_ids)
            if dataset is not None and dataset != self.flywire.dataset:
                self.flywire.dataset = dataset
                self.flywire._flywire = None
            if materialization is not None:
                self.flywire.materialization = materialization
            html, png = self._artifact_paths(root_id_list, requested_mode, html_path, png_path)
            default_lod = settings.FLYWIRE_LOD if lod is None else int(lod)
            cache_safe = (
                export_html
                and not export_png
                and html_path is None
                and html.exists()
                and requested_mode == "mesh"
                and not mirror
                and not include_brain
                and not neuropils
                and default_lod in {int(settings.FLYWIRE_LOD), 3}
            )
            if cache_safe:
                total_ms = round((perf_counter() - started) * 1000, 2)
                logger.info(
                    "FlyWire visualization cache hit: roots=%s mode=%s html=%s total_ms=%s",
                    root_id_list,
                    requested_mode,
                    html,
                    total_ms,
                )
                return {
                    "status": "success",
                    "root_ids": root_id_list,
                    "neuron_id": root_id_list[0] if len(root_id_list) == 1 else None,
                    "mode": requested_mode,
                    "html_path": str(html.resolve()),
                    "png_path": None,
                    "generated_at": datetime.fromtimestamp(
                        html.stat().st_mtime, timezone.utc
                    ).isoformat(),
                    "demo_mode": False,
                    "lod": default_lod,
                    "warnings": ["已复用本地已生成的 3D HTML，可刷新生成最新版本。"],
                    "representation": "mesh",
                    "mirrored": False,
                    "morphology_count": len(root_id_list),
                    "synapse_count": 0,
                    "brain_template": False,
                    "neuropils": [],
                    "artifact_cache_hit": True,
                    "timings_ms": {"total_ms": total_ms, "cache_lookup_ms": total_ms},
                    "data_source": "FlyWire cached 3D artifact from previous fafbseg/Navis render",
                    "dataset": self.flywire.dataset,
                    "datastack": getattr(self.flywire, "datastack", "flywire_fafb_public"),
                    "materialization": self.flywire.materialization,
                    "mock_data": False,
                }
            stage_start = perf_counter()
            objects, colors, synapses, metadata = self._prepare_scene(
                root_id_list,
                requested_mode,
                lod=lod,
                mirror=mirror,
                include_brain=include_brain,
                neuropils=neuropils,
            )
            timings_ms["fetch_prepare_ms"] = round((perf_counter() - stage_start) * 1000, 2)
            title = f"FlyWire {requested_mode}: {', '.join(map(str, root_id_list))}"
            warnings: list[str] = []
            scene_warning = metadata.pop("scene_warning", None)
            if scene_warning:
                warnings.append(scene_warning)
            if export_html:
                stage_start = perf_counter()
                self._plot_interactive(objects, colors, synapses, title, html)
                timings_ms["html_render_ms"] = round((perf_counter() - stage_start) * 1000, 2)
            if export_png:
                try:
                    stage_start = perf_counter()
                    self._plot_static(objects, colors, synapses, title, png)
                    timings_ms["png_render_ms"] = round((perf_counter() - stage_start) * 1000, 2)
                except Exception as exc:
                    logger.warning("Static FlyWire render failed: %s", exc)
                    warnings.append(f"PNG export failed: {exc}")
            else:
                warnings.append("PNG 未自动导出；如需静态图，请明确要求导出 PNG。")
            provenance = getattr(
                self.flywire, "visualization_provenance", self.flywire.provenance
            )
            timings_ms["total_ms"] = round((perf_counter() - started) * 1000, 2)
            logger.info(
                "FlyWire visualization completed: roots=%s mode=%s export_png=%s timings_ms=%s",
                root_id_list,
                requested_mode,
                export_png,
                timings_ms,
            )
            return {
                "status": "success",
                "root_ids": root_id_list,
                "neuron_id": root_id_list[0] if len(root_id_list) == 1 else None,
                "mode": requested_mode,
                "html_path": str(html.resolve()) if export_html else None,
                "png_path": str(png.resolve()) if export_png and png.exists() else None,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "demo_mode": False,
                "lod": default_lod,
                "warnings": warnings,
                "artifact_cache_hit": False,
                "timings_ms": timings_ms,
                **metadata,
                **provenance,
            }
        except Exception as exc:
            logger.error("FlyWire visualization failed: %s", exc)
            provenance = getattr(
                self.flywire, "visualization_provenance", self.flywire.provenance
            )
            return {
                "status": "error",
                "error": str(exc),
                "mode": requested_mode,
                "demo_mode": False,
                **provenance,
            }

    def visualize_neuron_mesh(
        self,
        neuron_id: int,
        color: str = "#b2182b",
        opacity: float = 0.8,
        save_path: Optional[str] = None,
        include_brain: bool = True,
        lod: Optional[int] = None,
    ) -> dict[str, Any]:
        del color, opacity
        return self.visualize(
            neuron_id,
            mode="mesh",
            include_brain=include_brain,
            lod=lod,
            html_path=save_path,
            export_png=False,
        )

    def visualize_neuron_with_synapses(
        self,
        neuron_id: int,
        show_pre_synapses: bool = True,
        show_post_synapses: bool = True,
    ) -> dict[str, Any]:
        del show_pre_synapses, show_post_synapses
        return self.visualize(neuron_id, mode="synapses", export_png=False)

    def visualize_neural_circuit(
        self, neuron_ids: Sequence[int], show_connections: bool = True
    ) -> dict[str, Any]:
        del show_connections
        return self.visualize(neuron_ids, mode="circuit", export_png=False)

    def create_skeleton_visualization(self, neuron_id: int) -> dict[str, Any]:
        return self.visualize(neuron_id, mode="skeleton", export_png=False)


_visualization_service: Optional[Visualization3DService] = None


def get_visualization_service() -> Visualization3DService:
    global _visualization_service
    if _visualization_service is None:
        _visualization_service = Visualization3DService()
    return _visualization_service


def visualize_neuron_connectivity(
    neuron_id: int,
    max_partners: int = 50,
    depth: int = 1,
    output_dir: str = "data/visualizations",
) -> dict[str, Any]:
    del max_partners, depth
    return Visualization3DService(output_dir=output_dir).visualize(
        neuron_id, mode="synapses", export_png=False
    )


def visualize_connectivity_enhanced(neuron_id: int, max_partners: int = 80) -> dict[str, Any]:
    del max_partners
    return get_visualization_service().visualize(neuron_id, mode="synapses", export_png=False)


def visualize_multi_neuron_connectivity(
    neuron_ids: list[int], max_partners: int = 50
) -> dict[str, Any]:
    del max_partners
    return get_visualization_service().visualize(neuron_ids, mode="circuit", export_png=False)


def visualize_connectivity_webgl(neuron_id: int, max_nodes: int = 200) -> dict[str, Any]:
    del max_nodes
    return get_visualization_service().visualize(neuron_id, mode="skeleton", export_png=False)


def visualize_neuron_3d_best(
    neuron_id: int, mode: str = "auto", max_nodes: int = 200
) -> dict[str, Any]:
    del max_nodes
    return get_visualization_service().visualize(neuron_id, mode=mode, export_png=False)
