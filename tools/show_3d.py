"""Command-line FlyWire morphology renderer using fafbseg and Navis."""
from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.services.visualization_3d import Visualization3DService


DEFAULT_ROOT = 720575940630479697


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render real FlyWire mesh/skeleton/synapse/mirror scenes"
    )
    parser.add_argument("root_ids", nargs="*", type=int, default=[DEFAULT_ROOT])
    parser.add_argument(
        "--mode",
        choices=["mesh", "skeleton", "synapses", "mirror", "circuit"],
        default="mesh",
    )
    parser.add_argument("--dataset", default="public")
    parser.add_argument("--materialization", default="latest")
    parser.add_argument("--lod", type=int, choices=range(4), default=2)
    parser.add_argument("--mirror", action="store_true", help="also mirror non-mirror modes")
    parser.add_argument("--brain", action="store_true", help="include flybrains.FLYWIRE")
    parser.add_argument("--neuropil", action="append", default=[])
    parser.add_argument("--output-dir", default="data/visualizations")
    parser.add_argument("--no-png", action="store_true")
    parser.add_argument("--open", action="store_true", dest="open_browser")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    materialization = (
        int(args.materialization) if str(args.materialization).isdigit() else args.materialization
    )
    roots = args.root_ids or [DEFAULT_ROOT]
    result = Visualization3DService(output_dir=args.output_dir).visualize(
        roots,
        mode=args.mode,
        dataset=args.dataset,
        materialization=materialization,
        lod=args.lod,
        mirror=args.mirror,
        include_brain=args.brain,
        neuropils=args.neuropil,
        export_png=not args.no_png,
    )
    if result.get("status") != "success":
        print(f"ERROR: {result.get('error')}", file=sys.stderr)
        return 1
    print(f"HTML: {result.get('html_path')}")
    print(f"PNG:  {result.get('png_path') or 'not requested'}")
    print(
        f"Source: {result.get('data_source')} / dataset={result.get('dataset')} / "
        f"materialization={result.get('materialization')} / demo={result.get('demo_mode')}"
    )
    if args.open_browser and result.get("html_path"):
        webbrowser.open(Path(result["html_path"]).resolve().as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
