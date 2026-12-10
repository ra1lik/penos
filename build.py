"""Build script for PenOS Stage 1 (.sb3 generation + validation report)."""
from __future__ import annotations

import argparse
import os
import sys

from sb3gen import ListMonitor, Project, TurboWarpConfig

from penos.config import OS_VERSION, SCREEN_H, SCREEN_W, TARGET_FPS
from penos.editor import build_editor_sprite
from penos.files import build_files_sprite
from penos.fs import build_vfs_sprite
from penos.gfx import build_gfx_sprite
from penos.input import build_input_sprite
from penos.kernel import build_stage_boot
from penos.pkg import build_pkg_sprite
from penos.runtime import build_runtime_sprite
from penos.shell import build_shell_sprite
from penos.state import OSState
from penos.wm import build_session_sprite


def build_penos(
    output_path: str = f"dist/penos-v{OS_VERSION}.sb3",
    optimize: bool = True,
    strip_comments: bool = True,
):
    project = Project()
    project.set_tw_config(
        TurboWarpConfig(
            width=SCREEN_W,
            height=SCREEN_H,
            framerate=TARGET_FPS,
            hq=True,
            fencing=False,
        )
    )

    state = OSState.create(project.stage)
    project.add_monitor(
        ListMonitor(
            list_id=state.export_buf.lid,
            list_name=state.export_buf.name,
            x=140,
            y=36,
            width=360,
            height=220,
            visible=False,
        )
    )
    build_stage_boot(project, state)
    build_gfx_sprite(project, state)
    build_input_sprite(project, state)
    build_vfs_sprite(project, state)
    build_shell_sprite(project, state)
    build_pkg_sprite(project, state)
    build_session_sprite(project, state)
    build_files_sprite(project, state)
    build_editor_sprite(project, state)
    build_runtime_sprite(project, state)

    project_dict, report = project.save_sb3(
        output_path,
        optimize=optimize,
        strip_comments=strip_comments,
    )
    return project_dict, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build PenOS .sb3")
    parser.add_argument(
        "-o",
        "--output",
        default=f"dist/penos-v{OS_VERSION}.sb3",
        help=f"Output .sb3 file path (default: dist/penos-v{OS_VERSION}.sb3)",
    )
    parser.add_argument(
        "--strip-comments",
        action="store_true",
        help="Strip non-_twconfig_ workspace comments (enabled by default)",
    )
    parser.add_argument(
        "--keep-comments",
        action="store_true",
        help="Keep non-_twconfig_ workspace comments for debugging",
    )
    parser.add_argument(
        "--no-optimize",
        action="store_true",
        help="Disable base-62 ID minification",
    )
    args = parser.parse_args(argv)

    _, report = build_penos(
        output_path=args.output,
        optimize=not args.no_optimize,
        strip_comments=not args.keep_comments,
    )
    sb3_size = os.path.getsize(args.output)
    print(f"Built {args.output} ({sb3_size:,} bytes compressed)")
    print(report.format_summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
