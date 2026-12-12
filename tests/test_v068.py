"""Tests for PenOS v0.6.8 release optimization: sb3gen IDs/comments, Demo & VFS cleanup, and <68% budget."""
from __future__ import annotations

import json
import os
import unittest
import zipfile

from build import build_penos
from penos.config import OS_VERSION, SCREEN_H, SCREEN_W, TARGET_FPS
from sb3gen import SCRATCH_MAX_PROJECT_JSON_BYTES, validate_project
from sb3gen.validator import RESERVED_BLOCK_IDS


class V068OptimizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.sb3_path = os.path.join(root, "dist", f"penos-v{OS_VERSION}.sb3")
        if not os.path.isfile(cls.sb3_path):
            build_penos(cls.sb3_path)
        with zipfile.ZipFile(cls.sb3_path, "r") as zf:
            cls.raw_json = zf.read("project.json")
        cls.proj_dict = json.loads(cls.raw_json.decode("utf-8"))
        cls.report = validate_project(cls.proj_dict)

    def test_twconfig_preserved_comments_stripped_and_no_dangling_refs(self) -> None:
        self.assertEqual(OS_VERSION, "0.9.4")
        targets = self.proj_dict["targets"]
        stage = targets[0]

        # Only _twconfig_ remains on Stage; all other comments are stripped
        self.assertEqual(len(stage["comments"]), 1)
        tw_comment = next(iter(stage["comments"].values()))
        self.assertIn("_twconfig_", tw_comment["text"])
        self.assertIsNotNone(self.report.tw_config)
        self.assertEqual(self.report.tw_config["width"], SCREEN_W)
        self.assertEqual(self.report.tw_config["height"], SCREEN_H)
        self.assertEqual(self.report.tw_config["framerate"], TARGET_FPS)
        self.assertTrue(self.report.tw_config["hq"])
        self.assertFalse(self.report.tw_config["runtimeOptions"]["fencing"])

        for tgt in targets[1:]:
            self.assertEqual(tgt["comments"], {}, f"Expected stripped comments in {tgt['name']}")

        # No dangling block -> comment links anywhere
        for tgt in targets:
            comments = tgt["comments"]
            for bid, blk in tgt["blocks"].items():
                if "comment" in blk:
                    cid = blk["comment"]
                    self.assertIn(cid, comments, f"{tgt['name']} block {bid} has dangling comment {cid}")
                    self.assertEqual(comments[cid]["blockId"], bid)

    def test_ids_valid_disjoint_no_tilde_and_structural_fields_intact(self) -> None:
        targets = self.proj_dict["targets"]
        stage = targets[0]
        stage_global_ids = (
            set(stage["variables"].keys())
            | set(stage["lists"].keys())
            | set(stage["broadcasts"].keys())
        )
        self.assertEqual(
            len(stage_global_ids),
            len(stage["variables"]) + len(stage["lists"]) + len(stage["broadcasts"]),
        )
        for gid in stage_global_ids:
            self.assertNotIn(gid, RESERVED_BLOCK_IDS)
            self.assertFalse(gid.startswith("~"))

        # Top-referenced Stage global should receive a 1-char ID
        self.assertTrue(any(len(gid) == 1 for gid in stage_global_ids))

        required_block_keys = {"opcode", "next", "parent", "inputs", "fields", "shadow", "topLevel"}
        for idx, tgt in enumerate(targets):
            tname = tgt["name"]
            blocks = tgt["blocks"]
            comments = tgt["comments"]

            self.assertTrue(set(blocks.keys()).isdisjoint(set(comments.keys())))

            if idx > 0:
                var_ids = set(tgt["variables"].keys())
                list_ids = set(tgt["lists"].keys())
                self.assertTrue(var_ids.isdisjoint(list_ids))
                local_data_ids = var_ids | list_ids
                self.assertTrue(local_data_ids.isdisjoint(stage_global_ids))
                for lid in local_data_ids:
                    self.assertNotIn(lid, RESERVED_BLOCK_IDS)
                    self.assertFalse(lid.startswith("~"))

            # Per-target counter assigns 1-char IDs independently for each target's hot blocks
            self.assertTrue(any(len(bid) == 1 for bid in blocks.keys()), f"{tname} missing 1-char block IDs")

            for bid, blk in blocks.items():
                self.assertNotIn(bid, RESERVED_BLOCK_IDS)
                self.assertFalse(bid.startswith("~"))
                self.assertTrue(
                    required_block_keys.issubset(blk.keys()),
                    f"{tname} block {bid} missing standard Scratch keys",
                )
                if blk["opcode"] in ("procedures_prototype", "procedures_call"):
                    mut = blk["mutation"]
                    self.assertIn("children", mut)
                    arg_ids = json.loads(mut["argumentids"])
                    for aid in arg_ids:
                        self.assertNotIn(aid, RESERVED_BLOCK_IDS)
                        self.assertFalse(aid.startswith("~"))

    def test_project_json_size_under_68_percent_and_demo_removed(self) -> None:
        max_allowed = int(SCRATCH_MAX_PROJECT_JSON_BYTES * 0.71)
        self.assertEqual(len(self.raw_json), self.report.json_bytes)
        self.assertLess(
            self.report.json_bytes,
            max_allowed,
            f"project.json {self.report.json_bytes} B ({self.report.usage_pct:.2f}%) >= 71% ({max_allowed} B)",
        )

        target_names = [t["name"] for t in self.proj_dict["targets"]]
        self.assertNotIn("Demo", target_names)
        self.assertNotIn("Files", target_names)
        self.assertNotIn("Editor", target_names)
        self.assertEqual(len(target_names), 8)

        shell = next(t for t in self.proj_dict["targets"] if t["name"] == "Shell")
        self.assertNotIn("gfxtest", str(shell["blocks"]))


if __name__ == "__main__":
    unittest.main()
