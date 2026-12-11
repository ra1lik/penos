"""Structural, compatibility, and 5 MB size validator for Scratch 3.0 project dicts."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

SCRATCH_MAX_PROJECT_JSON_BYTES = 5 * 1024 * 1024  # 5,242,880 bytes
SCRATCH_MAX_LIST_LEN = 200_000

RESERVED_BLOCK_IDS: frozenset[str] = frozenset(
    {
        "of",
        "sensing_of",
        "sensing_of_object",
        "xposition",
        "yposition",
        "direction",
        "costumenumbername",
        "backdropnumbername",
        "size",
        "volume",
        "loudness",
        "timer",
        "current",
        "answer",
        "username",
        "mousedown",
        "mousex",
        "mousey",
        "__proto__",
        "constructor",
        "prototype",
        "toString",
        "valueOf",
    }
)

# Strict allowlist of standard Scratch 3.0 + Pen opcodes (no TurboWarp-only blocks).
STANDARD_SCRATCH_OPCODES: frozenset[str] = frozenset(
    {
        # Motion
        "motion_movesteps",
        "motion_turnright",
        "motion_turnleft",
        "motion_goto",
        "motion_goto_menu",
        "motion_gotoxy",
        "motion_glideto",
        "motion_glideto_menu",
        "motion_glidesecstoxy",
        "motion_pointindirection",
        "motion_pointtowards",
        "motion_pointtowards_menu",
        "motion_changexby",
        "motion_setx",
        "motion_changeyby",
        "motion_sety",
        "motion_ifonedgebounce",
        "motion_setrotationstyle",
        "motion_xposition",
        "motion_yposition",
        "motion_direction",
        # Looks
        "looks_sayforsecs",
        "looks_say",
        "looks_thinkforsecs",
        "looks_think",
        "looks_switchcostumeto",
        "looks_costume",
        "looks_nextcostume",
        "looks_switchbackdropto",
        "looks_backdrops",
        "looks_nextbackdrop",
        "looks_changesizeby",
        "looks_setsizeto",
        "looks_changeeffectby",
        "looks_seteffectto",
        "looks_cleargraphiceffects",
        "looks_show",
        "looks_hide",
        "looks_gotofrontback",
        "looks_goforwardbackwardlayers",
        "looks_costumenumbername",
        "looks_backdropnumbername",
        "looks_size",
        # Sound
        "sound_playuntildone",
        "sound_play",
        "sound_stopallsounds",
        "sound_changeeffectby",
        "sound_seteffectto",
        "sound_cleareffects",
        "sound_changevolumeby",
        "sound_setvolumeto",
        "sound_volume",
        # Events
        "event_whenflagclicked",
        "event_whenkeypressed",
        "event_whenthisspriteclicked",
        "event_whenstageclicked",
        "event_whenbackdropswitchesto",
        "event_whengreaterthan",
        "event_whenbroadcastreceived",
        "event_broadcast",
        "event_broadcastandwait",
        # Control
        "control_wait",
        "control_repeat",
        "control_forever",
        "control_if",
        "control_if_else",
        "control_wait_until",
        "control_repeat_until",
        "control_stop",
        "control_start_as_clone",
        "control_create_clone_of",
        "control_create_clone_of_menu",
        "control_delete_this_clone",
        # Sensing
        "sensing_touchingobject",
        "sensing_touchingobjectmenu",
        "sensing_touchingcolor",
        "sensing_coloristouchingcolor",
        "sensing_distanceto",
        "sensing_distancetomenu",
        "sensing_askandwait",
        "sensing_answer",
        "sensing_keypressed",
        "sensing_keyoptions",
        "sensing_mousedown",
        "sensing_mousex",
        "sensing_mousey",
        "sensing_setdragmode",
        "sensing_loudness",
        "sensing_timer",
        "sensing_resettimer",
        "sensing_of",
        "sensing_of_object_menu",
        "sensing_current",
        "sensing_dayssince2000",
        "sensing_username",
        # Operators
        "operator_add",
        "operator_subtract",
        "operator_multiply",
        "operator_divide",
        "operator_random",
        "operator_gt",
        "operator_lt",
        "operator_equals",
        "operator_and",
        "operator_or",
        "operator_not",
        "operator_join",
        "operator_letter_of",
        "operator_length",
        "operator_contains",
        "operator_mod",
        "operator_round",
        "operator_mathop",
        # Data
        "data_variable",
        "data_setvariableto",
        "data_changevariableby",
        "data_showvariable",
        "data_hidevariable",
        "data_listcontents",
        "data_addtolist",
        "data_deleteoflist",
        "data_deletealloflist",
        "data_insertatlist",
        "data_replaceitemoflist",
        "data_itemoflist",
        "data_itemnumoflist",
        "data_lengthoflist",
        "data_listcontainsitem",
        "data_showlist",
        "data_hidelist",
        # Procedures & Arguments
        "procedures_definition",
        "procedures_prototype",
        "procedures_call",
        "argument_reporter_string_number",
        "argument_reporter_boolean",
        # Pen extension
        "pen_clear",
        "pen_stamp",
        "pen_penDown",
        "pen_penUp",
        "pen_setPenColorToColor",
        "pen_changePenColorParamBy",
        "pen_setPenColorParamTo",
        "pen_menu_colorParam",
        "pen_changePenSizeBy",
        "pen_setPenSizeTo",
    }
)


@dataclass
class TargetStats:
    name: str
    total_blocks: int
    non_shadow_blocks: int
    shadow_blocks: int
    code_bytes: int
    data_bytes: int


@dataclass
class ValidationReport:
    json_bytes: int
    limit_bytes: int
    total_blocks: int
    non_shadow_blocks: int
    shadow_blocks: int
    code_bytes: int
    data_bytes: int
    meta_bytes: int
    per_target: list[TargetStats] = field(default_factory=list)
    tw_config: dict[str, Any] | None = None

    @property
    def usage_pct(self) -> float:
        return (self.json_bytes / self.limit_bytes) * 100.0 if self.limit_bytes > 0 else 0.0

    def format_summary(self) -> str:
        lines = [
            f"project.json: {self.json_bytes:,} / {self.limit_bytes:,} bytes ({self.usage_pct:.2f}%)",
            f"  breakdown: code={self.code_bytes:,} B | data={self.data_bytes:,} B | meta={self.meta_bytes:,} B",
            f"  blocks: {self.total_blocks:,} total ({self.non_shadow_blocks:,} non-shadow, {self.shadow_blocks:,} shadow)",
        ]
        for ts in self.per_target:
            lines.append(
                f"    - {ts.name}: {ts.non_shadow_blocks} blocks (+{ts.shadow_blocks} shadow), "
                f"code={ts.code_bytes:,} B, data={ts.data_bytes:,} B"
            )
        if self.tw_config is not None:
            lines.append(f"  _twconfig_: {json.dumps(self.tw_config, separators=(',', ':'))}")
        return "\n".join(lines)


def _compact_bytes(obj: Any) -> int:
    return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def _parse_tw_config(text: str) -> dict[str, Any]:
    for line in text.splitlines():
        if "// _twconfig_" in line:
            raw_json = line.split("// _twconfig_", 1)[0].strip()
            parsed = json.loads(raw_json)
            if not isinstance(parsed, dict):
                raise ValueError("_twconfig_ JSON payload must be an object.")
            return parsed
    raise ValueError("Comment mentions _twconfig_ without valid '// _twconfig_' JSON line.")


def validate_project(
    project_dict: dict[str, Any],
    max_list_len: int | None = SCRATCH_MAX_LIST_LEN,
    max_json_bytes: int | None = SCRATCH_MAX_PROJECT_JSON_BYTES,
    allowed_extensions: set[str] | None = None,
) -> ValidationReport:
    """Validate Scratch 3.0 project structure, opcodes, shadow/input slots, and 5 MB limit."""
    targets = project_dict.get("targets", [])
    if not targets or not targets[0].get("isStage"):
        raise ValueError("Target 0 must be the Stage.")

    exts = project_dict.get("extensions", [])
    allowed_exts = allowed_extensions if allowed_extensions is not None else {"pen"}
    for ext in exts:
        if ext not in allowed_exts or ext.startswith(("http://", "https://")):
            raise ValueError(f"Disallowed extension {ext!r}; allowed={sorted(allowed_exts)}")

    stage = targets[0]
    stage_vars = set(stage["variables"].keys())
    stage_lists = set(stage["lists"].keys())
    stage_broadcasts = set(stage["broadcasts"].keys())

    tw_config: dict[str, Any] | None = None
    for cid, cobj in stage.get("comments", {}).items():
        txt = cobj.get("text", "")
        if "_twconfig_" in txt:
            tw_config = _parse_tw_config(txt)

    if max_list_len is not None:
        for lid, lval in stage["lists"].items():
            if len(lval[1]) > max_list_len:
                raise ValueError(
                    f"Stage list {lval[0]} ({lid}) has {len(lval[1])} items (> {max_list_len:,} limit)."
                )

    total_blocks = 0
    total_non_shadow = 0
    total_shadow = 0
    total_code_bytes = 0
    total_data_bytes = 0
    per_target: list[TargetStats] = []

    for target in targets:
        tname = target["name"]
        blocks = target["blocks"]
        local_vars = set(target["variables"].keys()) | stage_vars
        local_lists = set(target["lists"].keys()) | stage_lists

        if max_list_len is not None:
            for lid, lval in target["lists"].items():
                if len(lval[1]) > max_list_len:
                    raise ValueError(
                        f"Target {tname} list {lval[0]} has {len(lval[1])} items (> {max_list_len:,} limit)."
                    )

        defined_procs: dict[str, list[str]] = {}
        t_non_shadow = 0
        t_shadow = 0

        for bid, blk in blocks.items():
            if bid in RESERVED_BLOCK_IDS:
                raise ValueError(
                    f"{tname}: block ID {bid!r} collides with reserved Scratch flyout or JS prototype ID"
                )
            if not isinstance(blk, dict):
                continue
            if blk.get("shadow"):
                t_shadow += 1
            else:
                t_non_shadow += 1
            if blk.get("opcode") == "procedures_prototype":
                mut = blk.get("mutation", {})
                proccode = mut.get("proccode")
                argids = json.loads(mut.get("argumentids", "[]"))
                if proccode:
                    defined_procs[proccode] = argids

        for bid, blk in blocks.items():
            if bid in RESERVED_BLOCK_IDS:
                raise ValueError(
                    f"{tname}: block ID {bid!r} collides with reserved Scratch flyout or JS prototype ID"
                )
            if not isinstance(blk, dict):
                raise ValueError(f"{tname}: non-dict block {bid}")
            op = blk.get("opcode")
            if not op:
                raise ValueError(f"{tname}: block {bid} missing opcode")
            if op not in STANDARD_SCRATCH_OPCODES:
                raise ValueError(
                    f"{tname}: block {bid} uses non-standard or disallowed opcode {op!r}"
                )

            is_shadow = bool(blk.get("shadow"))
            is_top = bool(blk.get("topLevel"))
            par = blk.get("parent")
            nxt = blk.get("next")

            # Orphan / topLevel / shadow invariants
            if is_top:
                if par is not None:
                    raise ValueError(f"{tname}: topLevel block {bid} has parent={par}")
                if is_shadow:
                    raise ValueError(f"{tname}: topLevel block {bid} cannot be shadow=True")
            elif par is None:
                raise ValueError(f"{tname}: orphan block {bid} ({op}) has parent=None and topLevel=False")

            # next/parent symmetry
            if nxt is not None:
                if nxt not in blocks:
                    raise ValueError(f"{tname}: block {bid} next={nxt} not found")
                if blocks[nxt].get("parent") != bid:
                    raise ValueError(
                        f"{tname}: block {bid} -> next {nxt} parent mismatch ({blocks[nxt].get('parent')})"
                    )
            if par is not None:
                if par not in blocks:
                    raise ValueError(f"{tname}: block {bid} parent={par} not found")
                pblk = blocks[par]
                referenced_by_parent = pblk.get("next") == bid or any(
                    isinstance(iv, list) and bid in iv[1:]
                    for iv in pblk.get("inputs", {}).values()
                )
                if not referenced_by_parent:
                    raise ValueError(
                        f"{tname}: dangling child {bid} ({op}) whose parent {par} ({pblk.get('opcode')}) does not reference it"
                    )

            # Check inputs & shadow slots
            for in_name, in_val in blk.get("inputs", {}).items():
                if not isinstance(in_val, list) or len(in_val) < 2:
                    raise ValueError(f"{tname}: block {bid} invalid input {in_name}: {in_val}")
                status = in_val[0]
                if status not in (1, 2, 3):
                    raise ValueError(f"{tname}: block {bid} input {in_name} invalid shadow status {status}")
                if any(elem is None for elem in in_val[1:]):
                    raise ValueError(f"{tname}: block {bid} input {in_name} contains None: {in_val}")
                if status in (1, 2) and len(in_val) != 2:
                    raise ValueError(f"{tname}: block {bid} input {in_name} status={status} must have len 2: {in_val}")
                if status == 3 and len(in_val) != 3:
                    raise ValueError(f"{tname}: block {bid} input {in_name} status=3 must have len 3: {in_val}")

                for slot_idx, elem in enumerate(in_val[1:], start=1):
                    if isinstance(elem, str):
                        if elem not in blocks:
                            raise ValueError(
                                f"{tname}: block {bid} input {in_name}[{slot_idx}] references missing block {elem}"
                            )
                        child_blk = blocks[elem]
                        if child_blk.get("parent") != bid:
                            raise ValueError(
                                f"{tname}: child {elem} of {bid}.{in_name} has wrong parent {child_blk.get('parent')}"
                            )
                        child_shadow = bool(child_blk.get("shadow"))
                        if status == 1 and not child_shadow:
                            raise ValueError(
                                f"{tname}: block {bid} input {in_name} status=1 references non-shadow block {elem} ({child_blk.get('opcode')})"
                            )
                        if status == 2 and child_shadow:
                            raise ValueError(
                                f"{tname}: block {bid} input {in_name} status=2 references shadow block {elem}"
                            )
                        if status == 3 and slot_idx == 1 and child_shadow:
                            raise ValueError(
                                f"{tname}: block {bid} input {in_name} status=3 slot[1] cannot be shadow block {elem}"
                            )
                        if status == 3 and slot_idx == 2 and not child_shadow:
                            raise ValueError(
                                f"{tname}: block {bid} input {in_name} status=3 shadow slot[2] must be shadow=True, got {elem} ({child_blk.get('opcode')})"
                            )
                    elif isinstance(elem, list) and elem:
                        tag = elem[0]
                        if tag == 12 and elem[2] not in local_vars:
                            raise ValueError(
                                f"{tname}: block {bid} references unknown var {elem[1]} ({elem[2]})"
                            )
                        elif tag == 13 and elem[2] not in local_lists:
                            raise ValueError(
                                f"{tname}: block {bid} references unknown list {elem[1]} ({elem[2]})"
                            )
                        elif tag == 11 and elem[2] not in stage_broadcasts:
                            raise ValueError(
                                f"{tname}: block {bid} references unknown broadcast {elem[1]} ({elem[2]})"
                            )

            # Check fields
            flds = blk.get("fields", {})
            if "VARIABLE" in flds and flds["VARIABLE"][1] not in local_vars:
                raise ValueError(f"{tname}: block {bid} unknown VARIABLE {flds['VARIABLE']}")
            if "LIST" in flds and flds["LIST"][1] not in local_lists:
                raise ValueError(f"{tname}: block {bid} unknown LIST {flds['LIST']}")
            if "BROADCAST_OPTION" in flds and flds["BROADCAST_OPTION"][1] not in stage_broadcasts:
                raise ValueError(
                    f"{tname}: block {bid} unknown BROADCAST_OPTION {flds['BROADCAST_OPTION']}"
                )

            # Procedure definition / prototype / call invariants
            if op == "procedures_definition":
                cb = blk.get("inputs", {}).get("custom_block")
                if not isinstance(cb, list) or cb[0] != 1 or not isinstance(cb[1], str):
                    raise ValueError(f"{tname}: procedures_definition {bid} invalid custom_block input {cb}")
                pblk = blocks[cb[1]]
                if pblk.get("opcode") != "procedures_prototype" or not pblk.get("shadow"):
                    raise ValueError(f"{tname}: procedures_definition {bid} custom_block {cb[1]} is not shadow prototype")

            if op == "procedures_prototype":
                mut = blk.get("mutation", {})
                argids = json.loads(mut.get("argumentids", "[]"))
                argnames = json.loads(mut.get("argumentnames", "[]"))
                argdefs = json.loads(mut.get("argumentdefaults", "[]"))
                if not (len(argids) == len(argnames) == len(argdefs)):
                    raise ValueError(f"{tname}: procedures_prototype {bid} argument metadata length mismatch")
                if set(blk.get("inputs", {}).keys()) != set(argids):
                    raise ValueError(
                        f"{tname}: procedures_prototype {bid} ({mut.get('proccode')}) inputs {sorted(blk.get('inputs', {}).keys())} != argumentids {sorted(argids)}"
                    )
                for aid in argids:
                    iv = blk["inputs"][aid]
                    if iv[0] != 1 or not isinstance(iv[1], str):
                        raise ValueError(f"{tname}: procedures_prototype {bid} arg {aid} must be [1, shadow_id], got {iv}")
                    rep = blocks[iv[1]]
                    if rep.get("opcode") not in {"argument_reporter_string_number", "argument_reporter_boolean"}:
                        raise ValueError(f"{tname}: procedures_prototype {bid} arg {aid} has invalid reporter {rep.get('opcode')}")

            if op == "procedures_call":
                mut = blk.get("mutation", {})
                pc = mut.get("proccode")
                if pc not in defined_procs:
                    raise ValueError(f"{tname}: call to undefined proc {pc!r}")
                call_args = json.loads(mut.get("argumentids", "[]"))
                if call_args != defined_procs[pc]:
                    raise ValueError(
                        f"{tname}: call to {pc!r} arg mismatch {call_args} vs {defined_procs[pc]}"
                    )
                if set(blk.get("inputs", {}).keys()) != set(call_args):
                    raise ValueError(
                        f"{tname}: procedures_call {bid} ({pc}) inputs {sorted(blk.get('inputs', {}).keys())} != argumentids {sorted(call_args)}"
                    )

            # Check block -> comment link
            if "comment" in blk:
                cid = blk["comment"]
                if cid not in target.get("comments", {}):
                    raise ValueError(f"{tname}: block {bid} references missing comment {cid}")
                if target["comments"][cid].get("blockId") != bid:
                    raise ValueError(
                        f"{tname}: block {bid} -> comment {cid} blockId mismatch ({target['comments'][cid].get('blockId')})"
                    )

        # Check comments structure & comment -> block link
        required_c_keys = {"blockId", "x", "y", "width", "height", "minimized", "text"}
        for cid, cobj in target.get("comments", {}).items():
            if not isinstance(cobj, dict):
                raise ValueError(f"{tname}: non-dict comment {cid}")
            missing = required_c_keys - set(cobj.keys())
            if missing:
                raise ValueError(f"{tname}: comment {cid} missing keys {sorted(missing)}")
            if not isinstance(cobj["text"], str):
                raise ValueError(f"{tname}: comment {cid} text must be str")
            c_bid = cobj["blockId"]
            if c_bid is not None:
                if c_bid not in blocks:
                    raise ValueError(f"{tname}: comment {cid} references missing block {c_bid}")
                if blocks[c_bid].get("shadow"):
                    raise ValueError(f"{tname}: comment {cid} attached to shadow block {c_bid}")
                if blocks[c_bid].get("comment") != cid:
                    raise ValueError(
                        f"{tname}: comment {cid} -> block {c_bid} comment mismatch ({blocks[c_bid].get('comment')})"
                    )

        t_code_bytes = _compact_bytes(blocks)
        t_data_bytes = _compact_bytes(target["variables"]) + _compact_bytes(target["lists"])
        t_total = t_non_shadow + t_shadow
        total_blocks += t_total
        total_non_shadow += t_non_shadow
        total_shadow += t_shadow
        total_code_bytes += t_code_bytes
        total_data_bytes += t_data_bytes
        per_target.append(
            TargetStats(
                name=tname,
                total_blocks=t_total,
                non_shadow_blocks=t_non_shadow,
                shadow_blocks=t_shadow,
                code_bytes=t_code_bytes,
                data_bytes=t_data_bytes,
            )
        )

    raw_bytes = _compact_bytes(project_dict)
    limit = max_json_bytes if max_json_bytes is not None else SCRATCH_MAX_PROJECT_JSON_BYTES
    if max_json_bytes is not None and raw_bytes >= max_json_bytes:
        raise ValueError(
            f"project.json size {raw_bytes:,} bytes exceeds Scratch 5 MB limit ({max_json_bytes:,} bytes)."
        )

    meta_bytes = max(0, raw_bytes - total_code_bytes - total_data_bytes)
    return ValidationReport(
        json_bytes=raw_bytes,
        limit_bytes=limit,
        total_blocks=total_blocks,
        non_shadow_blocks=total_non_shadow,
        shadow_blocks=total_shadow,
        code_bytes=total_code_bytes,
        data_bytes=total_data_bytes,
        meta_bytes=meta_bytes,
        per_target=per_target,
        tw_config=tw_config,
    )
