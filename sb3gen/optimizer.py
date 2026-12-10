"""Scratch 3.0 project.json size optimizer (frequency-sorted base-62 IDs, comment stripping)."""
from __future__ import annotations

import copy
import json
from typing import Any

from .validator import RESERVED_BLOCK_IDS


_ALNUM = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _encode_id(idx: int) -> str:
    """Generate compact bijective base-62 ID without '~' prefix."""
    base = len(_ALNUM)
    chars: list[str] = []
    n = idx
    while True:
        chars.append(_ALNUM[n % base])
        n //= base
        if n == 0:
            break
        n -= 1
    return "".join(chars)


class _IdGenerator:
    """Sequential compact ID allocator skipping reserved or already-used IDs."""

    def __init__(self, forbidden: set[str] | frozenset[str] = RESERVED_BLOCK_IDS) -> None:
        self._idx = 0
        self._forbidden = forbidden

    def next_id(self) -> str:
        while True:
            cand = _encode_id(self._idx)
            self._idx += 1
            if cand not in self._forbidden:
                return cand


def _trim_num_str(val: str) -> str:
    if "." in val and "e" not in val and "E" not in val:
        stripped = val.rstrip("0").rstrip(".")
        if stripped in ("", "-"):
            return "0"
        return stripped
    return val


def optimize_project(project_dict: dict[str, Any], strip_comments: bool = True) -> dict[str, Any]:
    """Minify internal IDs & literals per target by frequency while keeping _twconfig_ intact."""
    out = copy.deepcopy(project_dict)
    targets: list[dict[str, Any]] = out.get("targets", [])
    if not targets:
        return out

    stage = targets[0]

    # 1. Global ID mapping (Stage variables, Stage lists, Stage broadcasts) sorted by total references
    global_counts: dict[str, int] = {}
    global_order: dict[str, int] = {}

    def _reg_global(gid: str) -> None:
        if gid not in global_counts:
            global_counts[gid] = 0
            global_order[gid] = len(global_order)

    for vid in stage.get("variables", {}).keys():
        _reg_global(vid)
    for lid in stage.get("lists", {}).keys():
        _reg_global(lid)
    for bid in stage.get("broadcasts", {}).keys():
        _reg_global(bid)

    for target in targets:
        for blk in target.get("blocks", {}).values():
            if not isinstance(blk, dict):
                continue
            flds = blk.get("fields", {})
            for fkey in ("VARIABLE", "LIST", "BROADCAST_OPTION"):
                if fkey in flds and isinstance(flds[fkey], list) and len(flds[fkey]) >= 2:
                    ref = flds[fkey][1]
                    if ref in global_counts:
                        global_counts[ref] += 1
            for in_val in blk.get("inputs", {}).values():
                if not isinstance(in_val, list):
                    continue
                for elem in in_val[1:]:
                    if (
                        isinstance(elem, list)
                        and elem
                        and elem[0] in (11, 12, 13)
                        and len(elem) >= 3
                        and elem[2] in global_counts
                    ):
                        global_counts[elem[2]] += 1

    for mon in out.get("monitors", []):
        mid = mon.get("id")
        if mid in global_counts:
            global_counts[mid] += 1

    global_gen = _IdGenerator(RESERVED_BLOCK_IDS)
    global_id_map: dict[str, str] = {}
    for old_gid in sorted(global_counts.keys(), key=lambda k: (-global_counts[k], global_order[k])):
        global_id_map[old_gid] = global_gen.next_id()
    used_global_ids = set(global_id_map.values())

    stage["variables"] = {global_id_map[k]: v for k, v in stage.get("variables", {}).items()}
    stage["lists"] = {global_id_map[k]: v for k, v in stage.get("lists", {}).items()}
    stage["broadcasts"] = {global_id_map[k]: v for k, v in stage.get("broadcasts", {}).items()}

    # 2. Per-target variable/list remapping (sorted by local frequency, disjoint from Stage globals)
    local_maps: list[dict[str, str]] = []
    local_forbidden = set(RESERVED_BLOCK_IDS) | used_global_ids
    for t_idx, target in enumerate(targets):
        t_map: dict[str, str] = dict(global_id_map)
        if t_idx > 0:
            tname = target.get("name")
            local_counts: dict[str, int] = {}
            local_order: dict[str, int] = {}
            for vid in target.get("variables", {}).keys():
                if vid not in t_map and vid not in local_counts:
                    local_counts[vid] = 0
                    local_order[vid] = len(local_order)
            for lid in target.get("lists", {}).keys():
                if lid not in t_map and lid not in local_counts:
                    local_counts[lid] = 0
                    local_order[lid] = len(local_order)

            for blk in target.get("blocks", {}).values():
                if not isinstance(blk, dict):
                    continue
                flds = blk.get("fields", {})
                for fkey in ("VARIABLE", "LIST"):
                    if fkey in flds and isinstance(flds[fkey], list) and len(flds[fkey]) >= 2:
                        ref = flds[fkey][1]
                        if ref in local_counts:
                            local_counts[ref] += 1
                for in_val in blk.get("inputs", {}).values():
                    if not isinstance(in_val, list):
                        continue
                    for elem in in_val[1:]:
                        if (
                            isinstance(elem, list)
                            and elem
                            and elem[0] in (12, 13)
                            and len(elem) >= 3
                            and elem[2] in local_counts
                        ):
                            local_counts[elem[2]] += 1

            for mon in out.get("monitors", []):
                if mon.get("spriteName") == tname:
                    mid = mon.get("id")
                    if mid in local_counts:
                        local_counts[mid] += 1

            local_gen = _IdGenerator(local_forbidden)
            for old_lid in sorted(local_counts.keys(), key=lambda k: (-local_counts[k], local_order[k])):
                t_map[old_lid] = local_gen.next_id()

            target["variables"] = {
                t_map[k]: v for k, v in target.get("variables", {}).items()
            }
            target["lists"] = {
                t_map[k]: v for k, v in target.get("lists", {}).items()
            }
        local_maps.append(t_map)

    # Remap monitors
    for mon in out.get("monitors", []):
        old_vid = mon.get("id")
        if old_vid in global_id_map:
            mon["id"] = global_id_map[old_vid]
        else:
            sname = mon.get("spriteName")
            for idx, target in enumerate(targets):
                if target.get("name") == sname and old_vid in local_maps[idx]:
                    mon["id"] = local_maps[idx][old_vid]
                    break

    # 3. Remap blocks, comments, and procedure argument IDs independently per target
    for t_idx, target in enumerate(targets):
        tname = target.get("name", f"target_{t_idx}")
        t_map = local_maps[t_idx]
        comments = target.get("comments", {})
        blocks = target.get("blocks", {})

        kept_comments: dict[str, dict[str, Any]] = {}
        for cid, cobj in comments.items():
            is_tw = "_twconfig_" in cobj.get("text", "")
            if not strip_comments or is_tw:
                kept_comments[cid] = cobj

        # Count references to each block within this target to assign shortest IDs to hot blocks
        blk_counts: dict[str, int] = {bid: 1 for bid in blocks.keys()}
        blk_order: dict[str, int] = {bid: idx for idx, bid in enumerate(blocks.keys())}
        for blk in blocks.values():
            if not isinstance(blk, dict):
                continue
            par = blk.get("parent")
            if par is not None and par in blk_counts:
                blk_counts[par] += 1
            nxt = blk.get("next")
            if nxt is not None and nxt in blk_counts:
                blk_counts[nxt] += 1
            for in_val in blk.get("inputs", {}).values():
                if not isinstance(in_val, list):
                    continue
                for elem in in_val[1:]:
                    if isinstance(elem, str) and elem in blk_counts:
                        blk_counts[elem] += 1
        for cobj in kept_comments.values():
            c_bid = cobj.get("blockId")
            if c_bid is not None and c_bid in blk_counts:
                blk_counts[c_bid] += 1

        target_gen = _IdGenerator(RESERVED_BLOCK_IDS)
        blk_map: dict[str, str] = {}
        for old_bid in sorted(blocks.keys(), key=lambda k: (-blk_counts[k], blk_order[k])):
            blk_map[old_bid] = target_gen.next_id()
        cmt_map: dict[str, str] = {cid: target_gen.next_id() for cid in kept_comments.keys()}

        # Build procedure argumentid map per proccode (using safe short IDs)
        proc_arg_maps: dict[str, dict[str, str]] = {}
        for blk in blocks.values():
            if not isinstance(blk, dict):
                continue
            if blk.get("opcode") == "procedures_prototype":
                mut = blk.get("mutation", {})
                proccode = mut.get("proccode")
                if proccode:
                    old_args = json.loads(mut.get("argumentids", "[]"))
                    arg_gen = _IdGenerator(RESERVED_BLOCK_IDS)
                    arg_map = {old_a: arg_gen.next_id() for old_a in old_args}
                    proc_arg_maps[proccode] = arg_map
                    mut["argumentids"] = json.dumps(
                        [arg_map[a] for a in old_args], separators=(",", ":")
                    )
                    blk["inputs"] = {
                        arg_map.get(k, k): v for k, v in blk.get("inputs", {}).items()
                    }

        new_blocks: dict[str, Any] = {}
        for old_bid, blk in blocks.items():
            new_bid = blk_map[old_bid]
            if not isinstance(blk, dict):
                new_blocks[new_bid] = blk
                continue

            if blk.get("parent") is not None:
                par = blk["parent"]
                if par not in blk_map:
                    raise ValueError(f"{tname}: block {old_bid} parent={par} missing during optimize")
                blk["parent"] = blk_map[par]
            if blk.get("next") is not None:
                nxt = blk["next"]
                if nxt not in blk_map:
                    raise ValueError(f"{tname}: block {old_bid} next={nxt} missing during optimize")
                blk["next"] = blk_map[nxt]

            if "comment" in blk:
                old_cid = blk["comment"]
                if old_cid in cmt_map:
                    blk["comment"] = cmt_map[old_cid]
                else:
                    del blk["comment"]

            if blk.get("topLevel"):
                if "x" in blk:
                    blk["x"] = round(blk["x"])
                if "y" in blk:
                    blk["y"] = round(blk["y"])

            if blk.get("opcode") == "procedures_call":
                mut = blk.get("mutation", {})
                proccode = mut.get("proccode")
                if proccode in proc_arg_maps:
                    arg_map = proc_arg_maps[proccode]
                    old_args = json.loads(mut.get("argumentids", "[]"))
                    mut["argumentids"] = json.dumps(
                        [arg_map.get(a, a) for a in old_args], separators=(",", ":")
                    )
                    blk["inputs"] = {
                        arg_map.get(k, k): v for k, v in blk.get("inputs", {}).items()
                    }

            flds = blk.get("fields", {})
            for fkey in ("VARIABLE", "LIST", "BROADCAST_OPTION"):
                if fkey in flds and isinstance(flds[fkey], list) and len(flds[fkey]) >= 2:
                    old_ref = flds[fkey][1]
                    if old_ref in t_map:
                        flds[fkey][1] = t_map[old_ref]

            for in_name, in_val in blk.get("inputs", {}).items():
                if not isinstance(in_val, list):
                    continue
                for idx in range(1, len(in_val)):
                    elem = in_val[idx]
                    if isinstance(elem, str):
                        if elem not in blk_map:
                            raise ValueError(
                                f"{tname}: block {old_bid} input {in_name}[{idx}] references missing block {elem}"
                            )
                        in_val[idx] = blk_map[elem]
                    elif isinstance(elem, list) and elem:
                        tag = elem[0]
                        if tag in (11, 12, 13) and len(elem) >= 3 and elem[2] in t_map:
                            elem[2] = t_map[elem[2]]
                        elif tag == 4 and len(elem) >= 2 and isinstance(elem[1], str):
                            elem[1] = _trim_num_str(elem[1])

            new_blocks[new_bid] = blk

        new_comments: dict[str, Any] = {}
        for old_cid, cobj in kept_comments.items():
            new_cid = cmt_map[old_cid]
            if cobj.get("blockId") is not None:
                c_bid = cobj["blockId"]
                if c_bid not in blk_map:
                    raise ValueError(
                        f"{tname}: comment {old_cid} references missing block {c_bid} during optimize"
                    )
                cobj["blockId"] = blk_map[c_bid]
            new_comments[new_cid] = cobj

        # Sanity-check no dangling block -> comment links remain
        for bid, blk in new_blocks.items():
            if isinstance(blk, dict) and "comment" in blk and blk["comment"] not in new_comments:
                raise ValueError(f"{tname}: dangling comment {blk['comment']} on block {bid}")

        target["blocks"] = new_blocks
        target["comments"] = new_comments

    return out
