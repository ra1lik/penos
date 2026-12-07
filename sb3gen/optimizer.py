"""Scratch 3.0 project.json size optimizer (disjoint base-62 IDs, number trimming)."""
from __future__ import annotations

import copy
import json
from typing import Any


_ALNUM = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _encode_id(idx: int) -> str:
    """Generate compact disjoint ID prefixed with '~' (never collides with Scratch flyout IDs)."""
    base = len(_ALNUM)
    chars: list[str] = []
    n = idx
    while True:
        chars.append(_ALNUM[n % base])
        n //= base
        if n == 0:
            break
        n -= 1
    return "~" + "".join(chars)


def _trim_num_str(val: str) -> str:
    if "." in val and "e" not in val and "E" not in val:
        stripped = val.rstrip("0").rstrip(".")
        if stripped in ("", "-"):
            return "0"
        return stripped
    return val


def optimize_project(project_dict: dict[str, Any], strip_comments: bool = False) -> dict[str, Any]:
    """Minify internal IDs & literals while keeping readable names, disjoint IDs, and _twconfig_ intact."""
    out = copy.deepcopy(project_dict)
    targets: list[dict[str, Any]] = out.get("targets", [])
    if not targets:
        return out

    stage = targets[0]
    id_counter = 0

    def next_id() -> str:
        nonlocal id_counter
        res = _encode_id(id_counter)
        id_counter += 1
        return res

    # 1. Global ID mapping (Stage variables, Stage lists, Stage broadcasts)
    global_id_map: dict[str, str] = {}

    def alloc_global(old_id: str) -> str:
        if old_id not in global_id_map:
            global_id_map[old_id] = next_id()
        return global_id_map[old_id]

    for vid in list(stage.get("variables", {}).keys()):
        alloc_global(vid)
    for lid in list(stage.get("lists", {}).keys()):
        alloc_global(lid)
    for bid in list(stage.get("broadcasts", {}).keys()):
        alloc_global(bid)

    stage["variables"] = {global_id_map[k]: v for k, v in stage.get("variables", {}).items()}
    stage["lists"] = {global_id_map[k]: v for k, v in stage.get("lists", {}).items()}
    stage["broadcasts"] = {global_id_map[k]: v for k, v in stage.get("broadcasts", {}).items()}

    # 2. Per-target variable/list remapping
    local_maps: list[dict[str, str]] = []
    for t_idx, target in enumerate(targets):
        t_map: dict[str, str] = dict(global_id_map)

        def alloc_local(old_id: str) -> str:
            if old_id not in t_map:
                t_map[old_id] = next_id()
            return t_map[old_id]

        if t_idx > 0:
            target["variables"] = {
                alloc_local(k): v for k, v in target.get("variables", {}).items()
            }
            target["lists"] = {
                alloc_local(k): v for k, v in target.get("lists", {}).items()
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

    # 3. Remap blocks, comments, and procedure argument IDs per target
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

        blk_map: dict[str, str] = {bid: next_id() for bid in blocks.keys()}
        cmt_map: dict[str, str] = {cid: next_id() for cid in kept_comments.keys()}

        # Build procedure argumentid map per proccode
        proc_arg_maps: dict[str, dict[str, str]] = {}
        for blk in blocks.values():
            if not isinstance(blk, dict):
                continue
            if blk.get("opcode") == "procedures_prototype":
                mut = blk.get("mutation", {})
                proccode = mut.get("proccode")
                if proccode:
                    old_args = json.loads(mut.get("argumentids", "[]"))
                    arg_map = {old_a: _encode_id(i) for i, old_a in enumerate(old_args)}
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

        target["blocks"] = new_blocks
        target["comments"] = new_comments

    return out
