"""Automated tests for PenOS Stage 1: font, sb3gen optimizer/validator, build, and clipping math."""
from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
import zipfile

from build import build_penos
from penos.assets.font_data import (
    CHAR_ORDER_STR,
    GLYPH_CHARS,
    GLYPHS,
    LOWER_LETTER_COSTUMES,
    pack_font,
    unpack_font_reference,
)
from penos.config import SCREEN_H, SCREEN_W, TARGET_FPS
from sb3gen import (
    SCRATCH_MAX_LIST_LEN,
    SCRATCH_MAX_PROJECT_JSON_BYTES,
    Project,
    TurboWarpConfig,
    optimize_project,
    validate_project,
)
from sb3gen.validator import RESERVED_BLOCK_IDS


def _liang_barsky_inset(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    cx0: float,
    cy0: float,
    cx1: float,
    cy1: float,
    r: float,
) -> tuple[float, float, float, float] | None:
    icx0, icy0, icx1, icy1 = cx0 + r, cy0 + r, cx1 - r, cy1 - r
    if icx0 > icx1 or icy0 > icy1:
        return None
    dx, dy = x1 - x0, y1 - y0
    if dx == 0 and dy == 0:
        if icx0 <= x0 <= icx1 and icy0 <= y0 <= icy1:
            return (x0, y0, x0, y0)
        return None
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - icx0), (dx, icx1 - x0), (-dy, y0 - icy0), (dy, icy1 - y0)):
        if p == 0:
            if q < 0:
                return None
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return None
                if t > t0:
                    t0 = t
            else:
                if t < t0:
                    return None
                if t < t1:
                    t1 = t
    if t0 > t1:
        return None
    return (x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy)


class Stage1Tests(unittest.TestCase):
    def test_ascii_font_coverage_and_roundtrip(self) -> None:
        expected_ascii = {chr(c) for c in range(32, 127)}
        self.assertEqual(set(GLYPH_CHARS), expected_ascii)
        self.assertEqual(len(GLYPH_CHARS), 95)
        self.assertEqual(len(CHAR_ORDER_STR), 69)
        self.assertEqual(len(LOWER_LETTER_COSTUMES), 26)

        packed = pack_font()
        self.assertLess(len(packed), 4000)
        advs, offs, ends, xs, ys, ops = unpack_font_reference(packed)
        self.assertEqual(len(advs), 95)
        self.assertEqual(len(offs), 95)
        self.assertEqual(len(ends), 95)
        self.assertEqual(len(xs), len(ys))
        self.assertEqual(len(xs), len(ops))

        for gid, ch in enumerate(GLYPH_CHARS):
            adv, polys = GLYPHS[ch]
            self.assertEqual(advs[gid], adv)
            pts_count = sum(len(p) for p in polys)
            actual_count = ends[gid] - offs[gid] + 1
            self.assertEqual(actual_count, pts_count)

    def test_validator_rejects_limits_and_nonstandard_blocks(self) -> None:
        proj = Project()
        proj.set_tw_config(TurboWarpConfig())
        base = proj.to_dict()

        # 1. Extension rejection
        bad_ext = copy.deepcopy(base)
        bad_ext["extensions"] = ["pen", "https://extensions.turbowarp.org/utilities.js"]
        with self.assertRaises(ValueError):
            validate_project(bad_ext)

        # 2. Non-standard opcode rejection
        bad_op = copy.deepcopy(base)
        bad_op["targets"][0]["blocks"]["x1"] = {
            "opcode": "control_while",
            "next": None,
            "parent": None,
            "inputs": {},
            "fields": {},
            "shadow": False,
            "topLevel": True,
        }
        with self.assertRaises(ValueError):
            validate_project(bad_op)

        # 3. 5 MB limit rejection
        with self.assertRaises(ValueError):
            validate_project(base, max_json_bytes=100)

        # 4. List limit rejection
        bad_list = copy.deepcopy(base)
        bad_list["targets"][0]["lists"]["l1"] = ["BIG", [0] * 10]
        with self.assertRaises(ValueError):
            validate_project(bad_list, max_list_len=5)

    def test_optimizer_shrinks_and_preserves_twconfig(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_raw = os.path.join(tmp, "raw.sb3")
            p_opt = os.path.join(tmp, "opt.sb3")
            p_rel = os.path.join(tmp, "rel.sb3")

            _, rep_raw = build_penos(p_raw, optimize=False, strip_comments=False)
            _, rep_opt = build_penos(p_opt, optimize=True, strip_comments=False)
            d_rel, rep_rel = build_penos(p_rel, optimize=True, strip_comments=True)

            self.assertLess(rep_opt.json_bytes, rep_raw.json_bytes)
            self.assertLess(rep_rel.json_bytes, rep_opt.json_bytes)
            self.assertIsNotNone(rep_rel.tw_config)
            self.assertEqual(rep_rel.tw_config["width"], SCREEN_W)
            self.assertEqual(rep_rel.tw_config["height"], SCREEN_H)
            self.assertEqual(rep_rel.tw_config["framerate"], TARGET_FPS)
            self.assertTrue(rep_rel.tw_config["hq"])
            self.assertFalse(rep_rel.tw_config["runtimeOptions"]["fencing"])
            # Only _twconfig_ comment remains on Stage when stripped
            self.assertEqual(len(d_rel["targets"][0]["comments"]), 1)

    def test_end_to_end_stage1_build_and_stage_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "penos.sb3")
            proj_dict, report = build_penos(out_path, optimize=True, strip_comments=False)

            self.assertLess(report.json_bytes, SCRATCH_MAX_PROJECT_JSON_BYTES)
            self.assertTrue(os.path.isfile(out_path))
            self.assertEqual(proj_dict["extensions"], ["pen"])

            stage = proj_dict["targets"][0]
            stage_var_names = {v[0] for v in stage["variables"].values()}
            stage_list_names = {v[0] for v in stage["lists"].values()}
            for req_var in (
                "os_frame",
                "os_fps",
                "font_unit_h",
                "font_line_h_ratio",
                "font_mono_adv",
                "font_space_adv",
                "font_cap_h_ratio",
                "gfx_measured_w",
            ):
                self.assertIn(req_var, stage_var_names)
            for req_list in ("FONT_CHAR_TBL", "FONT_ADV", "DL_OP", "DL_STR"):
                self.assertIn(req_list, stage_list_names)

            # Gfx sprite has 27 technical costumes sharing 1 deduplicated SVG
            gfx = next(t for t in proj_dict["targets"] if t["name"] == "Gfx")
            self.assertEqual(len(gfx["costumes"]), 27)
            self.assertEqual(len({c["md5ext"] for c in gfx["costumes"]}), 1)

            with zipfile.ZipFile(out_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("project.json", names)
                parsed = json.loads(zf.read("project.json"))
                self.assertEqual(len(parsed["targets"]), 10)

    def test_liang_barsky_inset_never_bleeds(self) -> None:
        cx0, cy0, cx1, cy1 = 26.0, 234.0, 210.0, 336.0
        for r in (0.5, 1.5, 2.0):
            for seg in (
                (10.0, 220.0, 226.0, 350.0),
                (226.0, 220.0, 10.0, 350.0),
                (20.0, 250.0, 220.0, 250.0),
                (100.0, 200.0, 100.0, 360.0),
                (26.0, 234.0, 210.0, 234.0),  # right on top border with r>0 -> clipped out
            ):
                res = _liang_barsky_inset(*seg, cx0, cy0, cx1, cy1, r)
                if res is not None:
                    nx0, ny0, nx1, ny1 = res
                    self.assertGreaterEqual(nx0 - r, cx0 - 1e-9)
                    self.assertLessEqual(nx0 + r, cx1 + 1e-9)
                    self.assertGreaterEqual(ny0 - r, cy0 - 1e-9)
                    self.assertLessEqual(ny0 + r, cy1 + 1e-9)
                    self.assertGreaterEqual(nx1 - r, cx0 - 1e-9)
                    self.assertLessEqual(nx1 + r, cx1 + 1e-9)
                    self.assertGreaterEqual(ny1 - r, cy0 - 1e-9)
                    self.assertLessEqual(ny1 + r, cy1 + 1e-9)

    def test_procedure_prototypes_and_disjoint_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for opt in (False, True):
                out_path = os.path.join(tmp, f"penos_{opt}.sb3")
                proj_dict, _ = build_penos(out_path, optimize=opt)
                validate_project(proj_dict)

                stage = proj_dict["targets"][0]
                stage_global_ids = (
                    set(stage["variables"].keys())
                    | set(stage["lists"].keys())
                    | set(stage["broadcasts"].keys())
                )
                for idx, target in enumerate(proj_dict["targets"]):
                    blocks = target["blocks"]
                    comments = target["comments"]
                    if opt:
                        # Block and comment IDs are disjoint within each target
                        self.assertTrue(set(blocks.keys()).isdisjoint(set(comments.keys())))
                        if idx > 0:
                            local_data_ids = set(target["variables"].keys()) | set(target["lists"].keys())
                            self.assertTrue(local_data_ids.isdisjoint(stage_global_ids))

                    for bid, blk in blocks.items():
                        if blk.get("opcode") == "procedures_prototype":
                            aids = json.loads(blk["mutation"]["argumentids"])
                            self.assertEqual(set(blk["inputs"].keys()), set(aids))
                            for aid in aids:
                                iv = blk["inputs"][aid]
                                self.assertEqual(iv[0], 1)
                                rep = blocks[iv[1]]
                                self.assertTrue(rep["shadow"])
                                self.assertEqual(rep["parent"], bid)

    def test_validator_catches_dangling_shadow_and_orphan_blocks(self) -> None:
        from sb3gen import BlockBuilder

        proj = Project()
        sp = proj.add_sprite("Test")
        b = BlockBuilder(sp, proj)
        with b.def_proc("my_proc", ["x"]):
            b.hide()
        base = proj.to_dict()

        # 1. Missing prototype input / dangling child
        bad_proto = copy.deepcopy(base)
        for blk in bad_proto["targets"][1]["blocks"].values():
            if blk.get("opcode") == "procedures_prototype":
                blk["inputs"] = {}
        with self.assertRaises(ValueError):
            validate_project(bad_proto)

        # 2. Missing block ID in shadow slot [2]
        bad_shadow_slot = copy.deepcopy(base)
        t_blocks = bad_shadow_slot["targets"][1]["blocks"]
        t_blocks["b_bad"] = {
            "opcode": "motion_setx",
            "next": None,
            "parent": None,
            "inputs": {"X": [3, [12, "v", "missing"], "nonexistent_shadow"]},
            "fields": {},
            "shadow": False,
            "topLevel": True,
        }
        with self.assertRaises(ValueError):
            validate_project(bad_shadow_slot)

        # 3. Non-shadow block placed in shadow slot [1, non_shadow]
        bad_non_shadow = copy.deepcopy(base)
        t_blocks = bad_non_shadow["targets"][1]["blocks"]
        t_blocks["b_child"] = {
            "opcode": "looks_hide",
            "next": None,
            "parent": "b_parent",
            "inputs": {},
            "fields": {},
            "shadow": False,
            "topLevel": False,
        }
        t_blocks["b_parent"] = {
            "opcode": "motion_setx",
            "next": None,
            "parent": None,
            "inputs": {"X": [1, "b_child"]},
            "fields": {},
            "shadow": False,
            "topLevel": True,
        }
        with self.assertRaises(ValueError):
            validate_project(bad_non_shadow)

        # 4. Orphan block (parent=None, topLevel=False)
        bad_orphan = copy.deepcopy(base)
        bad_orphan["targets"][1]["blocks"]["b_orphan"] = {
            "opcode": "looks_hide",
            "next": None,
            "parent": None,
            "inputs": {},
            "fields": {},
            "shadow": False,
            "topLevel": False,
        }
        with self.assertRaises(ValueError):
            validate_project(bad_orphan)

    def test_reserved_flyout_block_ids_rejected_and_prefixed(self) -> None:
        proj = Project()
        base = proj.to_dict()
        base["targets"][0]["blocks"]["of"] = {
            "opcode": "looks_hide",
            "next": None,
            "parent": None,
            "inputs": {},
            "fields": {},
            "shadow": False,
            "topLevel": True,
        }
        with self.assertRaises(ValueError):
            validate_project(base)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "penos_short_ids.sb3")
            proj_dict, _ = build_penos(out_path, optimize=True)
            for target in proj_dict["targets"]:
                for bid in target["blocks"]:
                    self.assertNotIn(bid, RESERVED_BLOCK_IDS)
                    self.assertFalse(bid.startswith("~"))


if __name__ == "__main__":
    unittest.main()
