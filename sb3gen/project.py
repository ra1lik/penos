"""Scratch 3.0 Project, Stage, Sprite, Costume, Monitor, and TurboWarpConfig."""
from __future__ import annotations

import hashlib
import json
import os
import zipfile
from dataclasses import dataclass, field
from typing import Any

from .optimizer import optimize_project
from .validator import (
    SCRATCH_MAX_LIST_LEN,
    SCRATCH_MAX_PROJECT_JSON_BYTES,
    ValidationReport,
    validate_project,
)


def stage_backdrop_svg(width: int = 640, height: int = 360, fill: str = "#0d1117") -> str:
    return (
        f'<svg version="1.1" xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{fill}"/>'
        f"</svg>"
    )


# Large transparent SVG costume prevents Scratch sprite fencing from clamping
# off-screen pen/goto coordinates even if fencing is enabled.
PEN_SPRITE_SVG = (
    '<svg version="1.1" xmlns="http://www.w3.org/2000/svg" '
    'width="1280" height="720" viewBox="0 0 1280 720">'
    '<rect x="0" y="0" width="1280" height="720" fill="none" stroke="none"/>'
    "</svg>"
)

TINY_SVG = (
    '<svg version="1.1" xmlns="http://www.w3.org/2000/svg" '
    'width="2" height="2" viewBox="0 0 2 2"></svg>'
)


@dataclass
class TurboWarpConfig:
    """TurboWarp project configuration serialized into a Stage _twconfig_ comment."""

    width: int = 640
    height: int = 360
    framerate: int = 60
    hq: bool = True
    fencing: bool = False
    max_clones: int | None = None
    misc_limits: bool | None = None

    def to_json_dict(self) -> dict[str, Any]:
        runtime_opts: dict[str, Any] = {"fencing": self.fencing}
        if self.max_clones is not None:
            runtime_opts["maxClones"] = self.max_clones
        if self.misc_limits is not None:
            runtime_opts["miscLimits"] = self.misc_limits
        return {
            "framerate": int(self.framerate),
            "hq": bool(self.hq),
            "runtimeOptions": runtime_opts,
            "width": int(self.width),
            "height": int(self.height),
        }

    def to_comment_text(self) -> str:
        payload = json.dumps(self.to_json_dict(), separators=(",", ":"))
        return (
            "Configuration for https://turbowarp.org/\n"
            "You can move, resize, and minimize this comment, but don't edit it by hand. "
            "This comment can be deleted to remove the stored settings.\n"
            f"{payload} // _twconfig_"
        )


def estimate_comment_height(text: str, width: int = 340) -> int:
    """Estimate Scratch workspace comment bubble height in pixels."""
    chars_per_line = max(18, int((width - 36) / 7.5))
    visual_lines = 0
    for raw_line in text.splitlines() or [""]:
        visual_lines += max(1, (len(raw_line) + chars_per_line - 1) // chars_per_line)
    return max(76, min(420, 44 + visual_lines * 19))


@dataclass
class Costume:
    """An SVG costume asset embedded into the .sb3 archive."""

    name: str
    svg_content: str
    rotation_center_x: int = 240
    rotation_center_y: int = 180
    bitmap_resolution: int = 1

    @property
    def data_bytes(self) -> bytes:
        return self.svg_content.encode("utf-8")

    @property
    def asset_id(self) -> str:
        return hashlib.md5(self.data_bytes).hexdigest()

    @property
    def md5ext(self) -> str:
        return f"{self.asset_id}.svg"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "bitmapResolution": self.bitmap_resolution,
            "dataFormat": "svg",
            "assetId": self.asset_id,
            "md5ext": self.md5ext,
            "rotationCenterX": self.rotation_center_x,
            "rotationCenterY": self.rotation_center_y,
        }


@dataclass
class Monitor:
    """Scratch Stage monitor widget for displaying variables on screen."""

    var_id: str
    var_name: str
    x: int = 6
    y: int = 6
    mode: str = "default"
    visible: bool = True
    sprite_name: str | None = None
    slider_min: float = 0
    slider_max: float = 100
    is_discrete: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.var_id,
            "mode": self.mode,
            "opcode": "data_variable",
            "params": {"VARIABLE": self.var_name},
            "spriteName": self.sprite_name,
            "value": 0,
            "width": 0,
            "height": 0,
            "x": self.x,
            "y": self.y,
            "visible": self.visible,
            "sliderMin": self.slider_min,
            "sliderMax": self.slider_max,
            "isDiscrete": self.is_discrete,
        }


@dataclass
class ListMonitor:
    """Scratch Stage monitor widget for displaying a list on screen (with RMB -> Export)."""

    list_id: str
    list_name: str
    x: int = 140
    y: int = 36
    width: int = 360
    height: int = 220
    visible: bool = False
    sprite_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.list_id,
            "mode": "list",
            "opcode": "data_listcontents",
            "params": {"LIST": self.list_name},
            "spriteName": self.sprite_name,
            "value": [],
            "width": self.width,
            "height": self.height,
            "x": self.x,
            "y": self.y,
            "visible": self.visible,
        }


class Target:
    """Base class for Stage and Sprite targets."""

    def __init__(self, name: str, is_stage: bool, layer_order: int = 0) -> None:
        self.name = name
        self.is_stage = is_stage
        self.layer_order = layer_order
        self.variables: dict[str, list[Any]] = {}
        self.lists: dict[str, list[Any]] = {}
        self.broadcasts: dict[str, str] = {}
        self.blocks: dict[str, dict[str, Any]] = {}
        self.comments: dict[str, Any] = {}
        self.costumes: list[Costume] = []
        self.sounds: list[dict[str, Any]] = []
        self.visible = False
        self.x = 0.0
        self.y = 0.0
        self.size = 100.0
        self.direction = 90.0
        self.draggable = False
        self.rotation_style = "all around"
        self._id_counter = 0
        self._var_by_name: dict[str, Any] = {}
        self._list_by_name: dict[str, Any] = {}
        self._procs: dict[str, Any] = {}

    def next_id(self, prefix: str = "b") -> str:
        self._id_counter += 1
        return f"{self.name}_{prefix}{self._id_counter}"

    def add_var(self, name: str, initial_value: Any = 0) -> Any:
        from .builder import VarRef

        if name in self._var_by_name:
            return self._var_by_name[name]
        vid = f"v_{self.name}_{name}"
        self.variables[vid] = [name, initial_value]
        ref = VarRef(name=name, vid=vid)
        self._var_by_name[name] = ref
        return ref

    def add_list(self, name: str, initial_items: list[Any] | None = None) -> Any:
        from .builder import ListRef

        if name in self._list_by_name:
            return self._list_by_name[name]
        lid = f"l_{self.name}_{name}"
        self.lists[lid] = [name, list(initial_items) if initial_items else []]
        ref = ListRef(name=name, lid=lid)
        self._list_by_name[name] = ref
        return ref

    def add_costume(self, costume: Costume) -> None:
        self.costumes.append(costume)

    def add_comment(
        self,
        text: str,
        block_id: str | None = None,
        x: float = 0,
        y: float = 0,
        width: int = 340,
        height: int | None = None,
        minimized: bool = False,
    ) -> str:
        """Create a Scratch workspace comment (floating or attached to a non-shadow block)."""
        cid = self.next_id("c")
        if block_id is not None:
            if block_id not in self.blocks:
                raise ValueError(f"{self.name}: cannot attach comment to missing block {block_id}")
            blk = self.blocks[block_id]
            if blk.get("shadow"):
                raise ValueError(f"{self.name}: cannot attach comment to shadow block {block_id}")
            if "comment" in blk:
                raise ValueError(f"{self.name}: block {block_id} already has comment {blk['comment']}")
            blk["comment"] = cid

        est_h = height if height is not None else estimate_comment_height(text, width)
        self.comments[cid] = {
            "blockId": block_id,
            "x": round(x),
            "y": round(y),
            "width": int(width),
            "height": int(est_h),
            "minimized": bool(minimized),
            "text": text,
        }
        return cid

    def to_dict(self) -> dict[str, Any]:
        base: dict[str, Any] = {
            "isStage": self.is_stage,
            "name": self.name,
            "variables": self.variables,
            "lists": self.lists,
            "broadcasts": self.broadcasts,
            "blocks": self.blocks,
            "comments": self.comments,
            "currentCostume": 0,
            "costumes": [c.to_dict() for c in self.costumes],
            "sounds": self.sounds,
            "volume": 100,
            "layerOrder": self.layer_order,
        }
        if self.is_stage:
            base.update(
                {
                    "tempo": 60,
                    "videoTransparency": 50,
                    "videoState": "on",
                    "textToSpeechLanguage": None,
                }
            )
        else:
            base.update(
                {
                    "visible": self.visible,
                    "x": self.x,
                    "y": self.y,
                    "size": self.size,
                    "direction": self.direction,
                    "draggable": self.draggable,
                    "rotationStyle": self.rotation_style,
                }
            )
        return base


class Stage(Target):
    """Scratch Stage target holding global variables, lists, and broadcasts."""

    def __init__(self, width: int = 640, height: int = 360) -> None:
        super().__init__(name="Stage", is_stage=True, layer_order=0)
        self.visible = True
        self.add_costume(
            Costume("backdrop1", stage_backdrop_svg(width, height), width // 2, height // 2)
        )
        self._broadcast_by_name: dict[str, str] = {}

    def set_backdrop_size(self, width: int, height: int, fill: str = "#0d1117") -> None:
        self.costumes[0] = Costume(
            "backdrop1", stage_backdrop_svg(width, height, fill=fill), width // 2, height // 2
        )

    def ensure_broadcast(self, msg_name: str) -> str:
        if msg_name not in self._broadcast_by_name:
            bid = f"bc_{msg_name}"
            self.broadcasts[bid] = msg_name
            self._broadcast_by_name[msg_name] = bid
        return self._broadcast_by_name[msg_name]


class Sprite(Target):
    """Scratch Sprite target."""

    def __init__(
        self,
        name: str,
        layer_order: int,
        visible: bool = False,
        large_pen_costume: bool = False,
    ) -> None:
        super().__init__(name=name, is_stage=False, layer_order=layer_order)
        self.visible = visible
        if large_pen_costume:
            self.add_costume(Costume("pen_canvas", PEN_SPRITE_SVG, 640, 360))
        else:
            self.add_costume(Costume("blank", TINY_SVG, 1, 1))

    def add_technical_costumes(
        self,
        names: list[str],
        svg_content: str = PEN_SPRITE_SVG,
        cx: int = 640,
        cy: int = 360,
    ) -> None:
        """Replace costumes with technical costumes sharing one deduplicated SVG."""
        self.costumes = [Costume(name=n, svg_content=svg_content, rotation_center_x=cx, rotation_center_y=cy) for n in names]


@dataclass
class Project:
    """Complete Scratch 3.0 project container."""

    stage: Stage = field(default_factory=Stage)
    sprites: list[Sprite] = field(default_factory=list)
    monitors: list[Monitor | ListMonitor] = field(default_factory=list)
    extensions: list[str] = field(default_factory=lambda: ["pen"])
    tw_config: TurboWarpConfig | None = None
    _tw_comment_id: str | None = None

    def set_tw_config(self, cfg: TurboWarpConfig) -> None:
        self.tw_config = cfg
        self.stage.set_backdrop_size(cfg.width, cfg.height)
        text = cfg.to_comment_text()
        if self._tw_comment_id and self._tw_comment_id in self.stage.comments:
            self.stage.comments[self._tw_comment_id]["text"] = text
        else:
            self._tw_comment_id = self.stage.add_comment(
                text,
                block_id=None,
                x=40,
                y=40,
                width=440,
                height=160,
                minimized=True,
            )

    def add_sprite(
        self,
        name: str,
        visible: bool = False,
        large_pen_costume: bool = False,
    ) -> Sprite:
        sp = Sprite(
            name=name,
            layer_order=len(self.sprites) + 1,
            visible=visible,
            large_pen_costume=large_pen_costume,
        )
        self.sprites.append(sp)
        return sp

    def add_monitor(self, monitor: Monitor | ListMonitor) -> None:
        self.monitors.append(monitor)

    def to_dict(self) -> dict[str, Any]:
        return {
            "targets": [self.stage.to_dict(), *[s.to_dict() for s in self.sprites]],
            "monitors": [m.to_dict() for m in self.monitors],
            "extensions": list(self.extensions),
            "meta": {
                "semver": "3.0.0",
                "vm": "2.3.0",
                "agent": "sb3gen-python",
            },
        }

    def save_sb3(
        self,
        output_path: str,
        max_list_len: int | None = SCRATCH_MAX_LIST_LEN,
        optimize: bool = True,
        strip_comments: bool = False,
        max_json_bytes: int | None = SCRATCH_MAX_PROJECT_JSON_BYTES,
        allowed_extensions: set[str] | None = None,
    ) -> tuple[dict[str, Any], ValidationReport]:
        project_dict = self.to_dict()
        if optimize:
            project_dict = optimize_project(project_dict, strip_comments=strip_comments)

        report = validate_project(
            project_dict,
            max_list_len=max_list_len,
            max_json_bytes=max_json_bytes,
            allowed_extensions=allowed_extensions if allowed_extensions is not None else {"pen"},
        )

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        assets: dict[str, bytes] = {}
        for target in [self.stage, *self.sprites]:
            for costume in target.costumes:
                assets[costume.md5ext] = costume.data_bytes

        with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "project.json",
                json.dumps(project_dict, separators=(",", ":"), ensure_ascii=False),
            )
            for fname, raw in assets.items():
                zf.writestr(fname, raw)

        return project_dict, report
