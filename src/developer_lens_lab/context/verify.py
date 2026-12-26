from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import sys
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import cast

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode, Node, SequenceNode

from developer_lens_lab.schemas import check_schemas

REQUIRED_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    ".agent-harness/tier.json",
    ".agent-harness/governor.json",
    ".agent-harness/prompt-parity.json",
    "docs/OWNER_CONSTITUTION.md",
    "docs/agent-system/README.md",
    "docs/agent-system/WORK_CLASSES.md",
    "docs/agent-system/EXPERIMENT_PROTOCOL.md",
    "docs/agent-system/DATASET_PROTOCOL.md",
    "docs/agent-system/MAINTENANCE_PROTOCOL.md",
    "docs/agent-system/IDEA_PROTOCOL.md",
    "docs/agent-system/PROMPT_LIBRARY.md",
    "docs/agent-system/CONTINUOUS_WORK_PROTOCOL.md",
    "docs/agent-system/FRICTION_LOG.md",
    "docs/agent-system/CROSS_REPO_CONTRACT.md",
    ".claude/agents/dll-implementer.md",
    ".claude/agents/dll-mechanic.md",
    ".claude/agents/dll-reviewer.md",
    ".claude/agents/dll-scout.md",
    ".claude/settings.json",
    ".claude/skills/developer-lens-lab-continuation/SKILL.md",
    "HUMAN_TODO.md",
    "README.md",
    "docs/CURRENT_STATE.md",
    "docs/IMPLEMENTATION_LEDGER.md",
    "docs/EXPERIMENT_LEDGER.md",
    "docs/FAILURE_ARCHIVE.md",
    "docs/OPERATING_MODEL.md",
    "docs/PRODUCT_BOUNDARY.md",
    "docs/DATA_POLICY.md",
    "docs/CONTRACTS.md",
    "docs/RESEARCH_PROGRAMME.md",
    "docs/CORPUS_PIPELINE.md",
    "docs/REPRODUCIBILITY.md",
    "docs/REVIEW_PROTOCOL.md",
    "docs/HARDENING_BACKLOG.md",
    "docs/ROADMAP.md",
    ".agents/skills/developer-lens-lab-continuation/SKILL.md",
    ".agents/skills/developer-lens-lab-continuation/agents/openai.yaml",
    "schemas/research-pack/v1/consumer.schema.json",
    "schemas/evaluation-bundle/v1/schema.json",
)

ALLOWED_TIER_KEYS = {
    "tier",
    "name",
    "authority",
    "public_synthetic_publication",
    "flags",
    "budgets",
    "human_todo",
    "last_reviewed",
}
ALLOWED_FLAGS = {
    "sensitive_data",
    "wave_mode",
    "dormant_production",
    "relaxed_work_loss_guards",
}
LOCAL_LINK_RE = re.compile(r"\[[^]]+\]\((?!https?://|mailto:|#)([^)]+)\)")
SKIPPED_MARKDOWN_PARTS = {
    ".dllab",
    ".git",
    ".package-smoke",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "artifacts",
    "htmlcov",
    "site",
}
# Gitignored run output; skipped by relative path because `generated` alone also names a
# tracked top-level directory.
SKIPPED_MARKDOWN_RELATIVE_PATHS = frozenset({Path("reports") / "generated"})

CURRENT_STATE_REQUIRED_KEYS = (
    "updated",
    "phase",
    "posture",
    "repository",
    "branch",
    "head",
    "active_wave",
    "delivered",
    "next_safe_slice",
    "release_and_owner_gates",
    "capabilities",
    "canonical_evidence",
    "blockers",
    "late_review_debt",
    "exact_resume_point",
)
CURRENT_STATE_MAPPING_KEYS = ("capabilities", "canonical_evidence")


@dataclass(frozen=True)
class VerificationReport:
    failures: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.failures


def _markdown_files(root: Path) -> list[Path]:
    paths: list[Path] = []
    for directory, dirnames, filenames in os.walk(root, topdown=True):
        directory_path = Path(directory)
        dirnames[:] = sorted(
            dirname
            for dirname in dirnames
            if dirname not in SKIPPED_MARKDOWN_PARTS
            and (directory_path / dirname).relative_to(root) not in SKIPPED_MARKDOWN_RELATIVE_PATHS
        )
        paths.extend(
            directory_path / filename
            for filename in filenames
            if (directory_path / filename).match("*.md")
        )
    return sorted(paths)


def verify_markdown_links(root: Path) -> list[str]:
    failures: list[str] = []
    for path in _markdown_files(root):
        relative_parts = path.relative_to(root).parts
        if relative_parts[:2] == ("reports", "generated"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"broken/unreadable file in {path.relative_to(root)}: {exc}")
            continue
        for raw_target in LOCAL_LINK_RE.findall(text):
            target = raw_target.split("#", 1)[0].replace("%20", " ")
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                failures.append(f"broken local link in {path.relative_to(root)}: {raw_target}")
    return failures


class _DuplicateYamlKeyError(ConstructorError):
    """A duplicate-key failure whose diagnostic contains no document content."""


class _UniqueKeySafeLoader(yaml.SafeLoader):
    """Check explicit keys before safe construction applies YAML merge overrides."""

    def construct_document(self, node: Node) -> object:
        construct_key = cast(
            Callable[[Node, bool], object],
            self.construct_object,  # pyright: ignore[reportUnknownMemberType] - untyped PyYAML hook
        )
        pending = [node]
        visited: set[Node] = set()
        merge_key = object()
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            # Aliases can share nodes or point back to an ancestor. Inspect each node once.
            visited.add(current)
            if isinstance(current, MappingNode):
                keys: set[Hashable] = set()
                for key_node, value_node in current.value:
                    if key_node.tag == "tag:yaml.org,2002:merge":
                        key: object = merge_key
                    elif key_node.tag == "tag:yaml.org,2002:value":
                        key = self.construct_scalar(key_node)
                    else:
                        key = construct_key(key_node, True)
                    if not isinstance(key, Hashable):
                        raise ConstructorError(
                            None, None, "unhashable mapping key", key_node.start_mark
                        )
                    if key in keys:
                        raise _DuplicateYamlKeyError(
                            None, None, "duplicate mapping key", key_node.start_mark
                        )
                    keys.add(key)
                    pending.extend((key_node, value_node))
            elif isinstance(current, SequenceNode):
                pending.extend(current.value)
        construct_document = cast(
            Callable[[Node], object],
            super().construct_document,  # pyright: ignore[reportUnknownMemberType] - PyYAML hook
        )
        return construct_document(node)


def verify_current_state_yaml(root: Path, *, verified_bootstrap_policy: bool = False) -> list[str]:
    """Validate the YAML shape, plus capability claims after repository policy verification.

    Standalone shape checks need no governor fixture. The repository entry point supplies the
    verified posture only after the existing tier and governor checks both succeed.
    """
    path = root / "docs" / "CURRENT_STATE.md"
    if not path.is_file():
        return ["missing docs/CURRENT_STATE.md"]
    lines = path.read_text(encoding="utf-8").splitlines()
    openings = [index for index, line in enumerate(lines) if line.strip() == "```yaml"]
    if len(openings) != 1:
        return [
            f"docs/CURRENT_STATE.md must contain exactly one YAML fence (found {len(openings)})"
        ]
    opening = openings[0]
    closing = next(
        (index for index, line in enumerate(lines) if index > opening and line.strip() == "```"),
        None,
    )
    if closing is None:
        return [
            "docs/CURRENT_STATE.md must contain exactly one closing YAML fence "
            f"after line {opening + 1}"
        ]
    body = "\n".join(lines[opening + 1 : closing])
    try:
        payload: object = yaml.load(body, Loader=_UniqueKeySafeLoader)
    except (
        yaml.YAMLError,
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        RecursionError,
        OverflowError,
    ) as exc:
        # SafeLoader scalar conversion and excessive nesting can raise native exceptions.
        # Their messages may contain document content, so report only fixed diagnostics.
        mark = getattr(exc, "problem_mark", None)
        line = opening + 2 + getattr(mark, "line", 0)
        problem = (
            "duplicate mapping key"
            if isinstance(exc, _DuplicateYamlKeyError)
            else "invalid syntax or structure"
        )
        return [f"docs/CURRENT_STATE.md:{line}: invalid YAML: {problem}"]
    if not isinstance(payload, dict):
        return [f"docs/CURRENT_STATE.md:{opening + 2}: YAML top level must be a mapping"]
    mapping = cast(dict[object, object], payload)
    if not all(isinstance(key, str) for key in mapping):
        return [f"docs/CURRENT_STATE.md:{opening + 2}: YAML keys must be strings"]
    values = cast(dict[str, object], mapping)
    failures = [
        f"docs/CURRENT_STATE.md:{opening + 2}: YAML missing required key {key!r}"
        for key in CURRENT_STATE_REQUIRED_KEYS
        if key not in values
    ]
    for key in CURRENT_STATE_MAPPING_KEYS:
        if key in values and not isinstance(values[key], dict):
            failures.append(
                f"docs/CURRENT_STATE.md:{opening + 2}: YAML key {key!r} must be a mapping"
            )
    if verified_bootstrap_policy and isinstance(values.get("capabilities"), dict):
        failures.extend(
            _verify_bootstrap_capability_claims(
                cast(dict[object, object], values["capabilities"]), opening + 2
            )
        )
    if "exact_resume_point" in values:
        resume = values["exact_resume_point"]
        if not isinstance(resume, str) or not resume.strip():
            failures.append(
                f"docs/CURRENT_STATE.md:{opening + 2}: YAML key 'exact_resume_point' "
                "must be a non-empty string"
            )
    active_wave = values.get("active_wave")
    if "active_wave" in values:
        if not isinstance(active_wave, list):
            failures.append(
                f"docs/CURRENT_STATE.md:{opening + 2}: YAML key 'active_wave' must be a list"
            )
        else:
            for index, item in enumerate(cast(list[object], active_wave), start=1):
                if not isinstance(item, dict):
                    failures.append(
                        f"docs/CURRENT_STATE.md:{opening + 2}: active_wave entry "
                        f"{index} must be a mapping"
                    )
                    continue
                wave = cast(dict[object, object], item)
                for key in ("lane", "writer", "state"):
                    value = wave.get(key)
                    if not isinstance(value, str) or not value.strip():
                        failures.append(
                            f"docs/CURRENT_STATE.md:{opening + 2}: active_wave entry "
                            f"{index} {key!r} must be a non-empty string"
                        )
    delivered = values.get("delivered")
    if "delivered" in values:
        if not isinstance(delivered, list):
            failures.append(
                f"docs/CURRENT_STATE.md:{opening + 2}: YAML key 'delivered' must be a list"
            )
        else:
            delivered_items = cast(list[object], delivered)
            for index, item in enumerate(delivered_items, start=1):
                if not isinstance(item, dict):
                    failures.append(
                        f"docs/CURRENT_STATE.md:{opening + 2}: delivered entry "
                        f"{index} must be a one-key mapping"
                    )
                else:
                    item_mapping = cast(dict[object, object], item)
                    if len(item_mapping) != 1 or not all(
                        isinstance(item_key, str) and isinstance(item_value, str)
                        for item_key, item_value in item_mapping.items()
                    ):
                        failures.append(
                            f"docs/CURRENT_STATE.md:{opening + 2}: delivered entry "
                            f"{index} must contain exactly one string key and value"
                        )
    return failures


def _verify_bootstrap_capability_claims(capabilities: dict[object, object], line: int) -> list[str]:
    """Check a resume summary of the existing bootstrap policy; never grant authority.

    _verify_tier and verify_governor already pin C0/T1, closed own/curated lanes, activation
    gates, and the stable-product promotion boundary. The bounded presentation exception is
    recorded in Chris0Jeky/developer-lens-lab::HUMAN_TODO.md::q-4. This vocabulary describes
    that verified posture, rather than introducing a second configurable policy.
    LAB-ACT-01 must replace these bootstrap checks
    together with the existing tier/lane pins before any activation can be represented.
    """
    expected = {
        "network_collection": "disabled",
        "external_model": "disabled",
        "real_data": "disabled",
        "product_integration": "bounded_c0_presentation_approved",
        "product_promotion": "prohibited",
    }
    prefix = f"docs/CURRENT_STATE.md:{line}:"
    failures: list[str] = []
    if any(key not in expected for key in capabilities):
        failures.append(f"{prefix} capabilities must contain only the five governed names")
    for name, status in expected.items():
        value = capabilities.get(name)
        # Keep explanatory prose optional, but do not accept substring/prefix matches such as
        # `disabled_but_enabled` or `disabled; enabled`. An annotation has no policy authority.
        if (
            not isinstance(value, str)
            or re.fullmatch(rf"{re.escape(status)}(?: \([^()\n]+\))?", value) is None
        ):
            failures.append(
                f"{prefix} capabilities.{name} must declare {status!r} under the verified "
                "bootstrap policy, optionally followed by a parenthesized explanation"
            )
    return failures


def _verify_tier(root: Path) -> list[str]:
    path = root / ".agent-harness" / "tier.json"
    try:
        payload_raw: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid tier.json: {exc}"]
    if not isinstance(payload_raw, dict):
        return ["invalid tier.json: top level must be a string-keyed object"]
    payload_mapping = cast(dict[object, object], payload_raw)
    if not all(isinstance(key, str) for key in payload_mapping):
        return ["invalid tier.json: top level must be a string-keyed object"]
    payload = cast(dict[str, object], payload_mapping)
    failures: list[str] = []
    unknown = set(payload) - ALLOWED_TIER_KEYS
    if unknown:
        failures.append(f"unsupported tier.json keys: {sorted(unknown)}")
    flags_raw = payload.get("flags")
    if not isinstance(flags_raw, dict):
        flags: dict[str, object] = {}
    else:
        flags_mapping = cast(dict[object, object], flags_raw)
        flags = (
            cast(dict[str, object], flags_mapping)
            if all(isinstance(key, str) for key in flags_mapping)
            else {}
        )
    if set(flags) != ALLOWED_FLAGS:
        failures.append("tier.json flags must exactly match the supported harness flags")
    if payload.get("tier") != 1:
        failures.append("bootstrap tier must remain T1 while the repository stores C0 only")
    if flags.get("sensitive_data") is not False:
        failures.append("sensitive_data must stay false while tracked/runtime scope is C0 only")
    publication = payload.get("public_synthetic_publication")
    if publication != {
        "remote": "origin",
        "repository": "Chris0Jeky/developer-lens-lab",
    }:
        failures.append("public synthetic publication must use the declared owner/repository route")
    return failures


# The governor policy (.agent-harness/governor.json, schema dllab-governor.v1) is the durable
# machine-readable half of the constitution. These checks keep it structurally honest and, above
# all, keep the two invariants a silent self-relaxation would target — the locked-invariant list
# and the model-pin coherence — harness-enforced rather than prose-only.
GOVERNOR_SCHEMA = "dllab-governor.v1"
GOVERNOR_PROTOCOL_KEYS = ("prompt_system", "friction_debt", "continuous_execution")
GOVERNOR_REQUIRED_KEYS = (
    "purpose",
    "authorities",
    "focus",
    "model_routing",
    "risk_classes",
    "experiment_lifecycle",
    "data_lanes",
    "activation_preconditions",
    "review_gates",
    "queues",
    "cross_repo",
    *GOVERNOR_PROTOCOL_KEYS,
    "self_evolution",
    "generated_indexes",
    "runtime_state",
)
# Hardcoded so a governor edit that drops one of these locked invariants fails loudly here rather
# than relaxing itself silently. Order matches docs/OWNER_CONSTITUTION.md.
GOVERNOR_LOCKED_INVARIANTS = (
    "secret prohibition",
    "data authority",
    "private-output locality",
    "missingness honesty",
    "deterministic fallback",
    "holdout integrity",
    "model-output labelling",
    "owner-only decisions",
    "stable-product promotion boundary",
    "review/merge gates",
)
# The constitution's binding attention allocation. Pinned by value, not merely by presence: a
# reallocation is a reviewed constitution edit, so the verifier is expected to move with it.
GOVERNOR_REQUIRED_FOCUS = (
    ("research", 7),
    ("story_product", 5),
    ("distribution", 3),
    ("community", 2),
    ("realdata_standalone", 0),
)
# The only model ids exempt from model_routing.prohibited_models (owner decision 2026-12-19).
GOVERNOR_PROHIBITED_MODEL_EXCEPTIONS = ("claude-haiku-5-5",)
# An exception covers quick mechanical work and searches only, so it holds on these paths alone.
GOVERNOR_EXCEPTION_PATHS = ("model_routing.mechanic.model", "model_routing.scout.model")
GOVERNOR_PIN_ROLES = ("scout", "implementer", "reviewer", "mechanic")
# Lane statuses are hardcoded until LAB-ACT-01 replaces them with executable activation state.
# Until then this is the only thing stopping a non-synthetic lane from being flipped open by an
# unreviewed edit, so the pin is deliberately exact rather than a presence check.
GOVERNOR_LANE_STATUSES = (
    ("S_synthetic", "active"),
    ("O_own_private", "authorised_awaiting_preconditions"),
    ("C_curated_public", "authorised_awaiting_preconditions"),
    ("P_publishable_c0", "active_with_release_review"),
)
# Identity, not just count: seven copies of "ok" satisfy a length floor while deleting every real
# precondition. Each token must appear in at least one item (case-insensitive substring).
GOVERNOR_ACTIVATION_TOKENS = (
    "tier.json",
    "sink",
    "deny rules",
    "secret scanning",
    "dependency",
    "retention",
    "owner",
)
GOVERNOR_REQUIRED_REVIEW_TRIGGERS = (
    "non-trivial code",
    "methodology",
    "contracts",
    "governor changes",
)


def _agent_frontmatter_model(path: Path) -> str | None:
    """Return the value of the first ``model:`` line inside a leading ``---`` frontmatter block.

    Minimal parse (no YAML dependency): the file must open with a ``---`` fence, and the model
    line is read from inside the first fenced block. Returns None if the file is unreadable, has
    no leading frontmatter block, or declares no ``model:`` line.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.startswith("---\n"):
        return None
    end = normalized.find("\n---", len("---\n"))
    if end == -1:
        return None
    block = normalized[len("---\n") : end + 1]
    for line in block.split("\n"):
        if line.startswith("model:"):
            return line[len("model:") :].strip()
    return None


def _routed_models(routing: dict[str, object]) -> list[tuple[str, str]]:
    """Every ``(full_path, model_id)`` a routing entry actually routes work to.

    Covers both the singular ``model`` key and the plural ``models`` list (``governor_lite``) at
    any depth, so a prohibited model cannot be reintroduced through a nested routing entry. Only
    those exact schema keys are meaningful here; arbitrary metadata strings are not model IDs.
    """
    routed: list[tuple[str, str]] = []

    def visit(value: object, path: str) -> None:
        if isinstance(value, dict):
            mapping = cast(dict[str, object], value)
            for key, child in mapping.items():
                child_path = f"{path}.{key}"
                if key == "model" and isinstance(child, str):
                    routed.append((child_path, child))
                elif key == "models" and isinstance(child, list):
                    for index, item in enumerate(cast(list[object], child)):
                        if isinstance(item, str):
                            routed.append((f"{child_path}[{index}]", item))
                visit(cast(object, child), child_path)
        elif isinstance(value, list):
            for index, item in enumerate(cast(list[object], value)):
                visit(item, f"{path}[{index}]")

    visit(routing, "model_routing")
    return routed


def _verify_governor_pins(routing: dict[str, object], root: Path) -> list[str]:
    failures: list[str] = []
    resolved_root = root.resolve()
    for role in GOVERNOR_PIN_ROLES:
        role_raw = routing.get(role)
        if not isinstance(role_raw, dict):
            failures.append(
                f"governor.json model_routing.{role} must declare agent and model for pin coherence"
            )
            continue
        role_cfg = cast(dict[str, object], role_raw)
        agent_rel = role_cfg.get("agent")
        model = role_cfg.get("model")
        # A missing/blank agent or model must fail loudly: silently skipping it would let a pinned
        # role drop its pin and keep the coherence check green — the exact gap this check closes.
        if not isinstance(agent_rel, str) or not isinstance(model, str):
            failures.append(
                f"governor.json model_routing.{role} must declare agent and model for pin coherence"
            )
            continue
        posix_path = PurePosixPath(agent_rel)
        windows_path = PureWindowsPath(agent_rel)
        if (
            posix_path.is_absolute()
            or bool(windows_path.drive)
            or bool(windows_path.root)
            or ".." in posix_path.parts
            or ".." in windows_path.parts
        ):
            failures.append(
                f"governor.json model_routing.{role} agent {agent_rel!r} must stay inside the "
                "repository as a lexical relative path without parent traversal"
            )
            continue
        try:
            resolved_agent = (resolved_root / agent_rel).resolve(strict=True)
        except (OSError, RuntimeError, ValueError):
            failures.append(
                f"governor.json model_routing.{role} agent {agent_rel!r} could not be resolved "
                "inside the repository"
            )
            continue
        if not resolved_agent.is_relative_to(resolved_root):
            failures.append(
                f"governor.json model_routing.{role} agent {agent_rel!r} must stay inside the "
                "repository; it resolves outside it"
            )
            continue
        agent_model = _agent_frontmatter_model(resolved_agent)
        if agent_model is None:
            failures.append(
                f"governor.json model_routing.{role} agent {agent_rel!r} has no readable "
                "frontmatter model: line to check the pin against"
            )
        elif agent_model != model:
            failures.append(
                f"governor.json model_routing.{role} declares model {model!r} but {agent_rel} "
                f"frontmatter declares {agent_model!r}"
            )
    return failures


def _verify_authority_path(name: str, target: object, root: Path) -> list[str]:
    """An authority must name an in-repo file.

    An absolute path or a ``..`` escape would point the governor's own authority list outside the
    repository — at a machine-local file no reviewer sees — so containment is checked before
    existence, and both produce a failure.
    """
    if not isinstance(target, str) or not target:
        return [f"governor.json authority {name!r} must be a repo-relative file path string"]
    resolved_root = root.resolve()
    resolved = (resolved_root / target).resolve()
    if not resolved.is_relative_to(resolved_root):
        return [
            f"governor.json authority {name!r} must stay inside the repository; "
            f"{target!r} resolves outside it"
        ]
    if not resolved.is_file():
        return [f"governor.json authority {name!r} must point at an existing repo file"]
    return []


def _verify_governor_lanes(payload: dict[str, object]) -> list[str]:
    lanes_raw = payload.get("data_lanes")
    if not isinstance(lanes_raw, dict):
        return ["governor.json data_lanes must be an object of declared lanes"]
    lanes = cast(dict[str, object], lanes_raw)
    failures: list[str] = []
    for lane, expected_status in GOVERNOR_LANE_STATUSES:
        lane_raw = lanes.get(lane)
        if not isinstance(lane_raw, dict):
            failures.append(f"governor.json data_lanes.{lane} must be an object declaring a status")
            continue
        status = cast(dict[str, object], lane_raw).get("status")
        if not isinstance(status, str):
            failures.append(f"governor.json data_lanes.{lane}.status must be a string")
        elif status != expected_status:
            failures.append(
                f"governor.json data_lanes.{lane}.status must remain {expected_status!r}, "
                f"not {status!r}"
            )
    return failures


# Presence-only key checks let a gate be emptied while verification stays green (an
# activation_preconditions with zero items, or a zeroed aging window, still "exists"). These floors
# pin the values themselves so weakening a gate is a verification failure, not a quiet edit.
GOVERNOR_MIN_ACTIVATION_ITEMS = 7
GOVERNOR_MIN_AGING_MINUTES = 15
GOVERNOR_MAX_FIX_ROUNDS = 2


def _verify_governor_gate_values(payload: dict[str, object]) -> list[str]:
    failures: list[str] = []
    preconditions_raw = payload.get("activation_preconditions")
    if not isinstance(preconditions_raw, dict):
        failures.append("governor.json activation_preconditions must be an object with items")
    else:
        preconditions = cast(dict[str, object], preconditions_raw)
        items_raw = preconditions.get("items")
        items = (
            [item for item in cast(list[object], items_raw) if isinstance(item, str)]
            if isinstance(items_raw, list)
            else None
        )
        if items is None or len(items) < GOVERNOR_MIN_ACTIVATION_ITEMS:
            failures.append(
                "governor.json activation_preconditions.items must be a list of at least "
                f"{GOVERNOR_MIN_ACTIVATION_ITEMS} precondition strings"
            )
        else:
            haystack = " | ".join(items).lower()
            missing_tokens = [
                token for token in GOVERNOR_ACTIVATION_TOKENS if token.lower() not in haystack
            ]
            if missing_tokens:
                failures.append(
                    "governor.json activation_preconditions.items must still cover every "
                    f"precondition subject; missing: {missing_tokens}"
                )
    gates_raw = payload.get("review_gates")
    if not isinstance(gates_raw, dict):
        failures.append("governor.json review_gates must be an object")
        return failures
    gates = cast(dict[str, object], gates_raw)
    aging = gates.get("aging_minutes_after_push")
    # bool is an int subclass; True would otherwise pass as a 1-minute aging window.
    if isinstance(aging, bool) or not isinstance(aging, int) or aging < GOVERNOR_MIN_AGING_MINUTES:
        failures.append(
            "governor.json review_gates.aging_minutes_after_push must be an integer of at least "
            f"{GOVERNOR_MIN_AGING_MINUTES}"
        )
    ceiling = gates.get("fix_round_ceiling")
    if (
        isinstance(ceiling, bool)
        or not isinstance(ceiling, int)
        or not 1 <= ceiling <= GOVERNOR_MAX_FIX_ROUNDS
    ):
        failures.append(
            "governor.json review_gates.fix_round_ceiling must be an integer between 1 and "
            f"{GOVERNOR_MAX_FIX_ROUNDS}"
        )
    triggers_raw = gates.get("fresh_context_review_required_for")
    triggers = (
        {item for item in cast(list[object], triggers_raw) if isinstance(item, str)}
        if isinstance(triggers_raw, list)
        else None
    )
    if triggers is None:
        failures.append(
            "governor.json review_gates.fresh_context_review_required_for must be a list of "
            "review triggers"
        )
    else:
        missing_triggers = [
            trigger for trigger in GOVERNOR_REQUIRED_REVIEW_TRIGGERS if trigger not in triggers
        ]
        if missing_triggers:
            failures.append(
                "governor.json review_gates.fresh_context_review_required_for must retain every "
                f"required trigger; missing: {missing_triggers}"
            )
    # Exactly True: a falsy or truthy-but-non-boolean value would quietly drop the sweep.
    if gates.get("post_merge_late_comment_sweep") is not True:
        failures.append("governor.json review_gates.post_merge_late_comment_sweep must be true")
    return failures


def verify_governor(root: Path) -> list[str]:
    path = root / ".agent-harness" / "governor.json"
    try:
        payload_raw: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid governor.json: {exc}"]
    if not isinstance(payload_raw, dict):
        return ["invalid governor.json: top level must be a string-keyed object"]
    payload_mapping = cast(dict[object, object], payload_raw)
    if not all(isinstance(key, str) for key in payload_mapping):
        return ["invalid governor.json: top level must be a string-keyed object"]
    payload = cast(dict[str, object], payload_mapping)
    failures: list[str] = []
    if payload.get("schema") != GOVERNOR_SCHEMA:
        failures.append(f'governor.json schema must be "{GOVERNOR_SCHEMA}"')
    for key in GOVERNOR_REQUIRED_KEYS:
        if key not in payload:
            failures.append(f"governor.json is missing required key: {key}")
    for key in GOVERNOR_PROTOCOL_KEYS:
        if key in payload and not isinstance(payload[key], dict):
            failures.append(f"governor.json {key} must be an object")
    authorities_raw = payload.get("authorities")
    if not isinstance(authorities_raw, dict):
        failures.append("governor.json authorities must be an object of repo-relative files")
    else:
        authorities = cast(dict[str, object], authorities_raw)
        for name, target in authorities.items():
            failures.extend(_verify_authority_path(name, target, root))
    routing_raw = payload.get("model_routing")
    routing = cast(dict[str, object], routing_raw) if isinstance(routing_raw, dict) else {}
    prohibited_raw = routing.get("prohibited_models")
    prohibited = (
        [item for item in cast(list[object], prohibited_raw) if isinstance(item, str)]
        if isinstance(prohibited_raw, list)
        else []
    )
    if "haiku" not in prohibited:
        failures.append('governor.json model_routing.prohibited_models must include "haiku"')
    exceptions_raw = routing.get("prohibited_model_exceptions", [])
    exceptions = cast(list[object], exceptions_raw) if isinstance(exceptions_raw, list) else None
    if exceptions is None or any(
        item not in GOVERNOR_PROHIBITED_MODEL_EXCEPTIONS for item in exceptions
    ):
        failures.append(
            "governor.json model_routing.prohibited_model_exceptions must be a list drawn from "
            f"{list(GOVERNOR_PROHIBITED_MODEL_EXCEPTIONS)}"
        )
        exceptions = []
    # Listing a prohibition is not enforcing it: a routed model id that carries a prohibited token
    # (e.g. "claude-haiku-4-5" against "haiku") must fail, or the list is prose. Case-insensitive
    # substring, because model ids embed the family name rather than equalling it. An exception is
    # an exact id, so the bare family alias and every other version stay prohibited.
    for role, routed_model in _routed_models(routing):
        if role in GOVERNOR_EXCEPTION_PATHS and routed_model in exceptions:
            continue
        for token in prohibited:
            if token.lower() in routed_model.lower():
                failures.append(
                    f"governor.json {role} routes to {routed_model!r}, which "
                    f"contains the prohibited model token {token!r}"
                )
    evolution_raw = payload.get("self_evolution")
    evolution = cast(dict[str, object], evolution_raw) if isinstance(evolution_raw, dict) else {}
    locked_raw = evolution.get("may_never_self_relax")
    if not isinstance(locked_raw, list):
        failures.append(
            "governor.json self_evolution.may_never_self_relax must be a list of locked invariants"
        )
    else:
        locked = {item for item in cast(list[object], locked_raw) if isinstance(item, str)}
        missing = [invariant for invariant in GOVERNOR_LOCKED_INVARIANTS if invariant not in locked]
        if missing:
            failures.append(
                "governor.json self_evolution.may_never_self_relax must retain every locked "
                f"invariant; missing: {missing}"
            )
    focus_raw = payload.get("focus")
    focus = cast(dict[str, object], focus_raw) if isinstance(focus_raw, dict) else {}
    for axis, expected_weight in GOVERNOR_REQUIRED_FOCUS:
        if axis not in focus:
            failures.append(f"governor.json focus is missing required axis: {axis}")
            continue
        weight = focus[axis]
        # bool is an int subclass; True must not satisfy a weight of 1.
        if isinstance(weight, bool) or not isinstance(weight, int) or weight != expected_weight:
            failures.append(
                f"governor.json focus.{axis} must be the constitution's allocated weight "
                f"{expected_weight}, not {weight!r}"
            )
    failures.extend(_verify_governor_lanes(payload))
    failures.extend(_verify_governor_gate_values(payload))
    failures.extend(_verify_governor_pins(routing, root))
    return failures


def _verify_cards(root: Path) -> list[str]:
    result = subprocess.run(
        [sys.executable, str(root / "tools" / "cards.py"), "--check"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return []
    message = (result.stdout + result.stderr).strip()
    return [f"generated task cards drifted: {message}"]


# Committed Claude settings must deny `Read` on the local generated-artifact sinks so that part of
# the protected-data rule (CLAUDE.md, docs/DATA_POLICY.md) is harness-enforced rather than prose.
# This mirrors the developer-lens product deny rules and shares their scope: only the `Read` tool
# on the confined store and generated output. `.dllab` is the confined C0 artifact store;
# `artifacts/` and `reports/generated/` are gitignored run output. Broader coverage (Grep/Glob,
# `.env`/keys, scattered artifacts) is tracked in docs/HARDENING_BACKLOG.md, not claimed here.
REQUIRED_SETTINGS_READ_DENY = (
    "Read(./.dllab/**)",
    "Read(./artifacts/**)",
    "Read(./reports/generated/**)",
)


# Every named block that must stay byte-identical between the two SKILL.md copies. Each entry is
# guarded independently so a new shared block only needs its marker pair added here plus the two
# marker lines wrapped around the paragraph in both files.
SHARED_SKILL_MARKERS = (
    "shared:evaluation-integrity",
    "shared:protected-data-defaults",
    "shared:continuation-friction-tasking-v1",
)
SKILL_PARITY_FILES = (
    ".claude/skills/developer-lens-lab-continuation/SKILL.md",
    ".agents/skills/developer-lens-lab-continuation/SKILL.md",
)

AGENT_FRICTION_MARKER = "shared:agent-friction-tasking-v1"
AGENT_FRICTION_FILES = (
    ".claude/agents/dll-implementer.md",
    ".claude/agents/dll-mechanic.md",
    ".claude/agents/dll-reviewer.md",
    ".claude/agents/dll-scout.md",
)
AGENT_FRICTION_REQUIRED_CLAUSES = (
    "docs/agent-system/FRICTION_LOG.md in the same hop and links to an existing issue, card, or "
    "durable",
    "A write-capable role appends it; a read-only role reports it as a required coordinator "
    "same-hop",
    "Capture never widens scope",
    "Never record a PID, absolute local path, token, or private",
)


def verify_one_shared_block(root: Path, marker: str) -> list[str]:
    label = marker.removeprefix("shared:")
    start_marker = f"<!-- {marker} start -->"
    end_marker = f"<!-- {marker} end -->"
    failures: list[str] = []
    blocks: list[str] = []
    for rel in SKILL_PARITY_FILES:
        path = root / rel
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            failures.append(f"{rel}: missing shared {label} marker(s)")
            continue
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        # Require exactly one ordered pair. A duplicate pair (e.g. a copy/paste while extending the
        # section) would otherwise leave find() comparing only the first block, silently ignoring a
        # divergent second one — a false pass in a check whose whole job is to catch divergence.
        if normalized.count(start_marker) != 1 or normalized.count(end_marker) != 1:
            failures.append(f"{rel}: expected exactly one shared {label} marker pair")
            continue
        start = normalized.find(start_marker)
        end = normalized.find(end_marker)
        if end <= start:
            failures.append(f"{rel}: shared {label} markers are out of order")
            continue
        block = normalized[start + len(start_marker) : end].strip()
        blocks.append(block)
    if len(blocks) == len(SKILL_PARITY_FILES) and len(set(blocks)) > 1:
        failures.append(f"shared {label} section drifted between the two SKILL.md copies")
    return failures


def verify_skill_parity(root: Path) -> list[str]:
    failures: list[str] = []
    for marker in SHARED_SKILL_MARKERS:
        failures.extend(verify_one_shared_block(root, marker))
    return failures


def verify_agent_friction_parity(root: Path) -> list[str]:
    """Require one identical, role-aware friction block across all lab Claude agents."""
    start_marker = f"<!-- {AGENT_FRICTION_MARKER} start -->"
    end_marker = f"<!-- {AGENT_FRICTION_MARKER} end -->"
    failures: list[str] = []
    blocks: list[tuple[str, str]] = []
    for rel in AGENT_FRICTION_FILES:
        path = root / rel
        try:
            normalized = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except OSError:
            failures.append(f"{rel}: missing agent friction marker(s)")
            continue
        start_count = normalized.count(start_marker)
        end_count = normalized.count(end_marker)
        if start_count != 1 or end_count != 1:
            failures.append(
                f"{rel}: expected exactly one agent friction marker pair "
                f"(found {start_count}/{end_count})"
            )
            continue
        start = normalized.find(start_marker)
        end = normalized.find(end_marker)
        if end <= start:
            failures.append(f"{rel}: agent friction markers are out of order")
            continue
        body = normalized[start + len(start_marker) : end]
        blocks.append((rel, body))
        for clause in AGENT_FRICTION_REQUIRED_CLAUSES:
            if clause not in body:
                failures.append(f"{rel}: agent friction block is missing required clause: {clause}")
    if len(blocks) == len(AGENT_FRICTION_FILES) and len({body for _, body in blocks}) > 1:
        failures.append(
            f"agent friction block bytes drift between {blocks[0][0]} and other agent files"
        )
    return failures


# --- Prompt operating system parity ------------------------------------------------------------
#
# The prompt library is the only executable-prompt surface, and its spine is shared byte-for-byte
# with Chris0Jeky/developer-lens through the repo-neutral parity manifest. Everything below exists
# because prose parity is not parity: the manifest pins the shared block bodies by SHA-256, so a
# block edited in one prompt (or drifting from the product side) fails here instead of silently
# giving the two repositories different operating rules.
PROMPT_PARITY_MANIFEST = ".agent-harness/prompt-parity.json"
PROMPT_LIBRARY = "docs/agent-system/PROMPT_LIBRARY.md"
CONTINUOUS_WORK_PROTOCOL = "docs/agent-system/CONTINUOUS_WORK_PROTOCOL.md"
LAB_REPOSITORY_SLUG = "Chris0Jeky/developer-lens-lab"

# Pinned in code, not merely read from the manifest: the manifest is a copied artifact, so a
# truncated or reordered copy must fail rather than redefine what this repository requires.
COMMON_PROMPT_IDS = (
    "DL-P01-FLAGSHIP-GOVERNOR",
    "DL-P02-GOVERNOR-LITE",
    "DL-P03-OVERNIGHT-CONTINUOUS",
    "DL-P04-RESUME-RECONCILE",
    "DL-P05-BOUNDED-IMPLEMENTER",
    "DL-P06-INDEPENDENT-REVIEWER",
    "DL-P07-MECHANICAL-SWEEP",
    "DL-P08-CI-REVIEW-RECOVERY",
    "DL-P09-RELEASE-CURATOR",
    "DL-P10-CROSS-REPO-COORDINATOR",
    "DL-P11-DISCOVERY-IDEA-MINER",
    "DL-P12-FRICTION-BURNDOWN",
)
LAB_EXTENSION_PROMPT_IDS = (
    "DL-LX01-LAB-EXPERIMENT-HARNESS",
    "DL-LX02-LAB-EVALUATION-REPRODUCIBILITY",
)
PRODUCT_EXTENSION_PROMPT_IDS = (
    "DL-PX01-PRODUCT-DEEP-DISCOVERY",
    "DL-PX02-PRODUCT-ANALYTICAL-VERTICAL",
)
SHARED_BLOCK_IDS = ("runtime-bootstrap-v1", "friction-tasking-v1")
CONTINUOUS_PROMPT_ID = "DL-P03-OVERNIGHT-CONTINUOUS"

# The dual-runtime contract, as literal substrings. A prompt that names neither runtime is not
# copy-ready: pasted cold it leaves the agent to guess which canon binds it and which agents exist.
REQUIRED_CLAUDE_CLAUSE = (
    "CLAUDE.md",
    "Opus 5.5 low",
    "dll-scout",
    "dll-implementer",
    "dll-reviewer",
    "dll-mechanic",
)
REQUIRED_CODEX_CLAUSE = ("AGENTS.md", "developer-lens-lab-continuation", "Sol/Terra/Luna")

CONTINUOUS_MARKER_PAIRS = (
    ("<!-- continuous-execution-begin -->", "<!-- continuous-execution-end -->"),
    ("<!-- continuous-impact-begin -->", "<!-- continuous-impact-end -->"),
    ("<!-- continuous-stop-begin -->", "<!-- continuous-stop-end -->"),
)
# The overnight launcher is the flagship delivery governor, not a documentation-maintenance
# default. The clauses are human-readable, repo-specific operating rules rather than loose
# keywords, so each must appear once and in this order outside the product-shared prompt spine.
P03_DELIVERY_CONTRACT_CLAUSES = (
    "FLAGSHIP OWNERSHIP: In Chris0Jeky/developer-lens-lab, the coordinator owns authority "
    "interpretation, methodology architecture, experiment-programme selection, cross-repository "
    "coordination, sequencing, and final merge judgment; the coordinator does not write research "
    "implementation code.",
    "SLICE IMPACT: Every selected slice records its consumer or research question, tangible "
    "artifact/behavior/decision, owned paths/non-goals, acceptance behavior/focused proof, "
    "data/capability/owner-gate state, evidence/docs update, and rollback/stop condition.",
    "MISSION DELIVERY BEFORE MAINTENANCE: MISSION DELIVERY chooses the FIRST dependency-safe "
    "ACTIVE card from tools/cards.py; only when no such card exists may it consider a tracked "
    "issue, and "
    "owner-focus/unlock ranking applies only where the card source explicitly permits a choice.",
    "METRIC-ONLY REJECTION: Reject metric-only research work; a research slice must name an "
    "actionable question or decision plus preregistration and holdout state.",
    "FINISH-BEFORE-EXPAND: Drive existing pull requests and lanes to merge, archive, or park "
    "before creating another write lane; no fixed numeric fleet cap applies.",
    "REVIEW EVENTS ONLY: While CI or review ages, start another write lane only when it is "
    "genuinely "
    "disjoint and review/merge capacity exists; otherwise do read-only discovery or continue the "
    "existing lane, and inspect review arrival only at workflow events.",
    "C0/HOLDOUT AUTHORITY: Unattended experiments use C0 invented data only, give the "
    "deterministic baseline the same selection budget, fit transforms on training data with "
    "grouped splits, and "
    "never open a final holdout without explicit custody instruction.",
    "CONDITIONAL EVIDENCE CLOSEOUT: Update EXPERIMENT_LEDGER only when a run or holdout "
    "decision occurred, FAILURE_ARCHIVE only when an approach was actually killed, and "
    "IMPLEMENTATION_LEDGER "
    "for code milestones; never fabricate entries.",
)
ALLOWED_PROMPT_CLASSIFICATIONS = ("redirect", "historical")

PROMPT_STATUS_ACTIVE = "active"
PROMPT_MARKER_RE = re.compile(r"<!-- prompt-id: (\S+) status: (\S+) -->")
TEXT_FENCE_RE = re.compile(r"^```text$", re.M)
PROMPT_CLASSIFICATION_RE = re.compile(r"<!-- prompt-classification: (\S+) -->")
PROMPT_METADATA_RE = re.compile(
    r" {0,3}<!--\s*(prompt-classification|prompt-id|shared-block)\b", re.I
)
MARKDOWN_FENCE_RE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
PROMPT_OPENING_RE = re.compile(
    r"(?:You are\b|Act as\b|Read (?:AGENTS|CLAUDE)\.md\b|"
    r"RUNTIME BOOTSTRAP \(runtime-bootstrap-v1\))",
    re.I,
)
# A bare q-N and its fully qualified form. Counting both and comparing is what makes an unqualified
# ref fail: product q-8 and lab q-8 are different gates, so an ambiguous ref is a real defect.
BARE_HUMAN_REF_RE = re.compile(r"q-\d+")
QUALIFIED_HUMAN_REF_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+::HUMAN_TODO\.md::q-\d+")


def normalize_newlines(text: str) -> str:
    """CRLF and CR collapsed to LF so digests are stable across platforms and checkouts."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def shared_block_digest(body: str) -> str:
    """The manifest's declared digest input: the exact block body, LF-normalized, UTF-8, no
    trailing newline."""
    return hashlib.sha256(normalize_newlines(body).encode("utf-8")).hexdigest()


def shared_blocks_in(library_text: str) -> dict[str, str]:
    """Map each declared shared-block ID to its fenced body, for blocks present in the library."""
    normalized = normalize_newlines(library_text)
    blocks: dict[str, str] = {}
    for block_id in SHARED_BLOCK_IDS:
        pattern = rf"<!-- shared-block: {re.escape(block_id)} -->\n\n```text\n(.*?)\n```"
        match = re.search(pattern, normalized, re.S)
        if match is not None:
            blocks[block_id] = match.group(1)
    return blocks


def prompt_entries(library_text: str) -> list[tuple[str, str, str]]:
    """Every ``(prompt_id, status, body)`` in document order.

    The body is the single fenced ``text`` block that must immediately follow the marker; a marker
    with no following fence yields an empty body so the caller reports it rather than crashing.
    """
    normalized = normalize_newlines(library_text)
    entries: list[tuple[str, str, str]] = []
    for match in PROMPT_MARKER_RE.finditer(normalized):
        remainder = normalized[match.end() :]
        body_match = re.match(r"\n\n```text\n(.*?)\n```", remainder, re.S)
        entries.append((match.group(1), match.group(2), body_match.group(1) if body_match else ""))
    return entries


def _str_list(value: object) -> list[str] | None:
    if not isinstance(value, list):
        return None
    items = cast(list[object], value)
    if not all(isinstance(item, str) for item in items):
        return None
    return cast(list[str], items)


def verify_parity_manifest(payload: object) -> list[str]:
    """Structural and identity checks on the repo-neutral parity manifest.

    Pure so the malformed shapes can be tested without a repository: the manifest is copied between
    repositories, and a copy that lost its schema version, its ordering or this repository's entry
    must fail loudly rather than degrade into an unchecked file.
    """
    if not isinstance(payload, dict):
        return ["prompt-parity.json: top level must be a string-keyed object"]
    mapping = cast(dict[object, object], payload)
    if not all(isinstance(key, str) for key in mapping):
        return ["prompt-parity.json: top level must be a string-keyed object"]
    manifest = cast(dict[str, object], mapping)
    failures: list[str] = []
    if manifest.get("manifest_schema_version") != 1:
        failures.append("prompt-parity.json: manifest_schema_version must be 1")
    common = _str_list(manifest.get("common_prompt_ids"))
    if common is None or tuple(common) != COMMON_PROMPT_IDS:
        failures.append(
            "prompt-parity.json: common_prompt_ids must equal the code-pinned common IDs, in order"
        )
    continuous = _str_list(manifest.get("continuous_prompt_ids"))
    if continuous is None or CONTINUOUS_PROMPT_ID not in continuous:
        failures.append(
            f"prompt-parity.json: continuous_prompt_ids must include {CONTINUOUS_PROMPT_ID}"
        )
    blocks_raw = manifest.get("shared_blocks")
    if not isinstance(blocks_raw, list):
        failures.append("prompt-parity.json: shared_blocks must be a list of {id, sha256} objects")
    else:
        block_ids: list[str] = []
        for entry_raw in cast(list[object], blocks_raw):
            if not isinstance(entry_raw, dict):
                failures.append("prompt-parity.json: each shared_blocks entry must be an object")
                continue
            entry = cast(dict[str, object], entry_raw)
            block_id = entry.get("id")
            digest = entry.get("sha256")
            if not isinstance(block_id, str) or not isinstance(digest, str):
                failures.append(
                    "prompt-parity.json: each shared_blocks entry needs string id and sha256"
                )
                continue
            block_ids.append(block_id)
        if tuple(block_ids) != SHARED_BLOCK_IDS:
            failures.append(
                "prompt-parity.json: shared_blocks must declare the code-pinned block IDs, in order"
            )
    failures.extend(_verify_manifest_repository_entry(manifest))
    return failures


def _verify_manifest_repository_entry(manifest: dict[str, object]) -> list[str]:
    repositories_raw = manifest.get("repositories")
    if not isinstance(repositories_raw, list):
        return ["prompt-parity.json: repositories must be a list containing both repositories"]
    expected_repositories = {
        "Chris0Jeky/developer-lens": ("product", PRODUCT_EXTENSION_PROMPT_IDS),
        LAB_REPOSITORY_SLUG: ("lab", LAB_EXTENSION_PROMPT_IDS),
    }
    failures: list[str] = []
    seen: set[str] = set()
    for entry_raw in cast(list[object], repositories_raw):
        if not isinstance(entry_raw, dict):
            failures.append("prompt-parity.json: each repositories entry must be an object")
            continue
        entry = cast(dict[str, object], entry_raw)
        slug = entry.get("slug")
        if not isinstance(slug, str) or slug not in expected_repositories:
            failures.append("prompt-parity.json: repositories contains an unsupported slug")
            continue
        if slug in seen:
            failures.append(f"prompt-parity.json: repositories must contain {slug} exactly once")
        seen.add(slug)
        role, expected_extensions = expected_repositories[slug]
        if entry.get("role") != role:
            failures.append(f"prompt-parity.json: {slug} role must be {role!r}")
        extensions = _str_list(entry.get("extension_prompt_ids"))
        if extensions is None or tuple(extensions) != expected_extensions:
            failures.append(
                f"prompt-parity.json: {role} extension_prompt_ids must equal the code-pinned "
                f"{role} extension IDs, in order"
            )
        for key, expected in (
            ("prompt_library", PROMPT_LIBRARY),
            ("continuous_work_protocol", CONTINUOUS_WORK_PROTOCOL),
            ("friction_log", "docs/agent-system/FRICTION_LOG.md"),
        ):
            if entry.get(key) != expected:
                failures.append(f"prompt-parity.json: {role} {key} must be {expected!r}")
    for slug in sorted(expected_repositories.keys() - seen):
        failures.append(f"prompt-parity.json: repositories must contain an entry for {slug}")
    return failures


def verify_prompt_library(library_text: str, digests: dict[str, str]) -> list[str]:
    """Every structural and content rule the library itself must satisfy.

    ``digests`` maps shared-block ID to the manifest's declared SHA-256. Pure on text so each
    failure mode (drifted digest, duplicated marker, missing runtime clause, bare human ref) can be
    tested directly.
    """
    normalized = normalize_newlines(library_text)
    expected_ids = COMMON_PROMPT_IDS + LAB_EXTENSION_PROMPT_IDS
    failures: list[str] = []

    blocks = shared_blocks_in(normalized)
    for block_id in SHARED_BLOCK_IDS:
        body = blocks.get(block_id)
        if body is None:
            failures.append(f"{PROMPT_LIBRARY}: missing shared block {block_id}")
            continue
        expected_digest = digests.get(block_id)
        actual = shared_block_digest(body)
        if expected_digest is not None and actual != expected_digest:
            failures.append(
                f"{PROMPT_LIBRARY}: shared block {block_id} digest {actual} does not match the "
                f"manifest digest {expected_digest}; the block has drifted from the product side"
            )

    entries = prompt_entries(normalized)
    found_ids = [prompt_id for prompt_id, _, _ in entries]
    duplicates = sorted({pid for pid in found_ids if found_ids.count(pid) > 1})
    if duplicates:
        failures.append(f"{PROMPT_LIBRARY}: duplicate prompt markers: {duplicates}")
    if tuple(found_ids) != expected_ids:
        missing = [pid for pid in expected_ids if pid not in found_ids]
        extra = [pid for pid in found_ids if pid not in expected_ids]
        failures.append(
            f"{PROMPT_LIBRARY}: prompt markers must equal the code-pinned IDs in manifest order; "
            f"missing: {missing}; unexpected: {extra}"
        )

    # One fence per shared block plus one per prompt. A stray or duplicated fence means a prompt
    # body is ambiguous, which is exactly when a pasted prompt silently loses half its rules.
    expected_fences = len(SHARED_BLOCK_IDS) + len(entries)
    actual_fences = len(TEXT_FENCE_RE.findall(normalized))
    if actual_fences != expected_fences:
        failures.append(
            f"{PROMPT_LIBRARY}: expected exactly {expected_fences} text fences "
            f"(one per shared block and one per prompt), found {actual_fences}"
        )

    for prompt_id, status, body in entries:
        # The vocabulary is closed: every code-pinned ID must stay active, so a mistyped or retired
        # status is a failure instead of silently skipping that prompt's body checks.
        if status != PROMPT_STATUS_ACTIVE:
            failures.append(
                f"{PROMPT_LIBRARY}: {prompt_id} status must be {PROMPT_STATUS_ACTIVE!r}, "
                f"not {status!r}"
            )
            continue
        if not body:
            failures.append(f"{PROMPT_LIBRARY}: {prompt_id} has no fenced text body")
            continue
        failures.extend(_verify_active_body(prompt_id, body, blocks))
    return failures


def _verify_active_body(prompt_id: str, body: str, blocks: dict[str, str]) -> list[str]:
    failures: list[str] = []
    # Clause tokens are checked against the body with the shared blocks REMOVED. Several tokens
    # ("CLAUDE.md", "AGENTS.md", "Sol/Terra/Luna") also occur inside runtime-bootstrap-v1, so
    # checking the whole body would let the shared spine alone satisfy the check and a prompt
    # carrying no lab routing clause at all would pass.
    outside = body
    for block_id, block_body in blocks.items():
        count = body.count(block_body)
        if count != 1:
            failures.append(
                f"{PROMPT_LIBRARY}: {prompt_id} must carry exactly one copy of shared block "
                f"{block_id}, found {count}"
            )
        outside = outside.replace(block_body, "")
    for token in REQUIRED_CLAUDE_CLAUSE:
        if token not in outside:
            failures.append(
                f"{PROMPT_LIBRARY}: {prompt_id} is missing Claude runtime clause token {token!r}"
            )
    for token in REQUIRED_CODEX_CLAUSE:
        if token not in outside:
            failures.append(
                f"{PROMPT_LIBRARY}: {prompt_id} is missing the Codex runtime clause token {token!r}"
            )
    bare = len(BARE_HUMAN_REF_RE.findall(body))
    qualified = len(QUALIFIED_HUMAN_REF_RE.findall(body))
    if bare != qualified:
        failures.append(
            f"{PROMPT_LIBRARY}: {prompt_id} cites {bare - qualified} unqualified human ref(s); use "
            "<owner>/<repo>::HUMAN_TODO.md::q-N, because product q-8 and lab q-8 differ"
        )
    if prompt_id == CONTINUOUS_PROMPT_ID:
        previous_position = -1
        for clause in P03_DELIVERY_CONTRACT_CLAUSES:
            count = outside.count(clause)
            if count != 1:
                failures.append(
                    f"{PROMPT_LIBRARY}: {prompt_id} must carry exactly one delivery contract "
                    f"clause {clause!r}, found {count}"
                )
                continue
            position = outside.find(clause)
            if position <= previous_position:
                failures.append(
                    f"{PROMPT_LIBRARY}: {prompt_id} delivery contract clauses must be in declared "
                    "order"
                )
            previous_position = position
    return failures


def verify_continuous_protocol(text: str) -> list[str]:
    """Each marker pair appears exactly once and in order.

    Reversed or duplicated markers are checked explicitly: a duplicated pair would let a reader (or
    a future extractor) see only the first region and miss a second, divergent one.
    """
    normalized = normalize_newlines(text)
    failures: list[str] = []
    for start_marker, end_marker in CONTINUOUS_MARKER_PAIRS:
        if normalized.count(start_marker) != 1 or normalized.count(end_marker) != 1:
            failures.append(
                f"{CONTINUOUS_WORK_PROTOCOL}: expected exactly one {start_marker} / {end_marker} "
                "marker pair"
            )
            continue
        if normalized.find(end_marker) <= normalized.find(start_marker):
            failures.append(
                f"{CONTINUOUS_WORK_PROTOCOL}: {start_marker} / {end_marker} are out of order"
            )
    return failures


def _ends_lazy_quote(line: str) -> bool:
    """A blank or new block can end a quoted paragraph's lazy continuation."""
    return (
        not line.strip()
        or re.match(r" {0,3}(?:#{1,6}(?:[ \t]|$)|`{3,}|~{3,}|<!--)", line) is not None
        or re.fullmatch(r" {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})", line)
        is not None
    )


def _prompt_document_parts(text: str) -> tuple[list[str], bool]:
    """Return document lines and whether a top-level plain-text fence opens as a prompt.

    Fenced, indented, and quoted examples are not document metadata. Closing fences must use
    the opening character and at least its run length, so nested Markdown examples stay inert.
    """
    document: list[str] = []
    fence: str | None = None
    plain_text = False
    body: list[str] = []
    has_prompt_fence = False
    quoted_paragraph = False
    quoted_fence: str | None = None
    for line in normalize_newlines(text).splitlines():
        if fence is not None:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", line):
                has_prompt_fence |= plain_text and bool(
                    PROMPT_OPENING_RE.match("\n".join(body).lstrip())
                )
                fence = None
            elif plain_text:
                body.append(line)
            continue
        # Markdown tabs advance to four-column stops, including a tab after 1-3 spaces.
        expanded = line.expandtabs(4)
        if not expanded.strip():
            quoted_paragraph = False
            quoted_fence = None
            document.append(line)
            continue
        if expanded.startswith("    "):
            continue
        quoted = re.match(r" {0,3}> ?(.*)", expanded)
        if quoted is not None:
            content = quoted.group(1)
            # Openers and closers must see the same content beneath nested quote prefixes.
            while (nested := re.match(r" {0,3}> ?(.*)", content)) is not None:
                content = nested.group(1)
            if quoted_fence is not None:
                if re.fullmatch(
                    rf" {{0,3}}{re.escape(quoted_fence[0])}{{{len(quoted_fence)},}}[ \t]*",
                    content,
                ):
                    quoted_fence = None
                quoted_paragraph = False
                continue
            # A Setext underline turns the preceding paragraph into a heading. Without that
            # paragraph, an equals run is ordinary quoted text and can continue lazily.
            setext_heading = (
                quoted_paragraph and re.fullmatch(r" {0,3}(?:=+|-+)[ \t]*", content) is not None
            )
            quoted_opening = MARKDOWN_FENCE_RE.fullmatch(content)
            if quoted_opening is not None:
                marker, info = quoted_opening.groups()
                if marker[0] != "`" or "`" not in info:
                    quoted_fence = marker
            quoted_paragraph = (
                not setext_heading
                and not content.startswith("    ")
                and not _ends_lazy_quote(content)
            )
            continue
        # A missing quote marker can continue only a paragraph, never a quoted code fence.
        quoted_fence = None
        if quoted_paragraph and not _ends_lazy_quote(expanded):
            continue
        quoted_paragraph = False
        opening = MARKDOWN_FENCE_RE.fullmatch(line)
        if opening is not None:
            marker, info = opening.groups()
            if marker[0] != "`" or "`" not in info:
                fence = marker
                plain_text = info.strip().lower() in {"", "text", "plaintext"}
                body = []
                continue
        document.append(line)
    if fence is not None:
        has_prompt_fence |= plain_text and bool(PROMPT_OPENING_RE.match("\n".join(body).lstrip()))
    return document, has_prompt_fence


def _is_named_prompt(relative: Path, document: list[str]) -> bool:
    """Recognize explicit artifact names, not discussion of prompts in ordinary prose."""
    if re.search(r"(?:^|[-_.])prompts?$", relative.stem, re.I) or any(
        part.lower() == "prompts" for part in relative.parts[:-1]
    ):
        return True
    # Only the document title counts; a guide's 'Example prompt' subsection does not rename it.
    for line in document:
        heading = re.fullmatch(r" {0,3}#[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*", line)
        if heading is not None:
            title = heading.group(1)
            return bool(re.search(r"\bprompts?$|^prompts?:", title, re.I))
    return False


def verify_prompt_classifications(root: Path) -> list[str]:
    """Classify explicit prompt artifacts outside the sole registered executable library.

    Discovery uses unfenced prompt metadata, or a prompt name/title plus a role/bootstrap
    opening in prose or a plain-text fence. It deliberately does not infer arbitrary imperatives.
    """
    failures: list[str] = []
    for path in _markdown_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"broken/unreadable file in {path.relative_to(root)}: {exc}")
            continue
        relative = path.relative_to(root)
        document, has_prompt_fence = _prompt_document_parts(text)
        declarations = 0
        valid_classifications = 0
        prompt_metadata = False
        for line in document:
            metadata = PROMPT_METADATA_RE.match(line)
            if metadata is None:
                continue
            if metadata.group(1).lower() != "prompt-classification":
                prompt_metadata = True
                continue
            declarations += 1
            marker = PROMPT_CLASSIFICATION_RE.fullmatch(line.strip())
            if marker is None:
                failures.append(f"{relative}: malformed prompt-classification marker")
                continue
            classification = marker.group(1)
            if classification not in ALLOWED_PROMPT_CLASSIFICATIONS:
                failures.append(
                    f"{relative}: prompt-classification {classification!r} must be "
                    f"one of {list(ALLOWED_PROMPT_CLASSIFICATIONS)}"
                )
            else:
                valid_classifications += 1
        if declarations > 1:
            failures.append(f"{relative}: duplicate prompt-classification markers")
        prose = "\n".join(
            line for line in document if not re.match(r" {0,3}(?:#|<!--)", line)
        ).lstrip()
        named_prompt = _is_named_prompt(relative, document) and (
            has_prompt_fence or bool(PROMPT_OPENING_RE.match(prose))
        )
        if (
            relative.as_posix() != PROMPT_LIBRARY
            and (prompt_metadata or named_prompt)
            and valid_classifications != 1
        ):
            failures.append(
                f"{relative}: prompt-shaped document requires one prompt-classification "
                "marker: redirect or historical"
            )
    return failures


def verify_prompt_parity(root: Path) -> list[str]:
    manifest_path = root / PROMPT_PARITY_MANIFEST
    library_path = root / PROMPT_LIBRARY
    continuous_path = root / CONTINUOUS_WORK_PROTOCOL
    try:
        manifest_payload: object = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid {PROMPT_PARITY_MANIFEST}: {exc}"]
    failures = verify_parity_manifest(manifest_payload)

    digests: dict[str, str] = {}
    if isinstance(manifest_payload, dict):
        blocks_raw = cast(dict[str, object], manifest_payload).get("shared_blocks")
        if isinstance(blocks_raw, list):
            for entry_raw in cast(list[object], blocks_raw):
                if not isinstance(entry_raw, dict):
                    continue
                entry = cast(dict[str, object], entry_raw)
                block_id = entry.get("id")
                digest = entry.get("sha256")
                if isinstance(block_id, str) and isinstance(digest, str):
                    digests[block_id] = digest
    try:
        library_text = library_path.read_text(encoding="utf-8")
    except OSError:
        return [*failures, f"missing required file: {PROMPT_LIBRARY}"]
    failures.extend(verify_prompt_library(library_text, digests))
    try:
        continuous_text = continuous_path.read_text(encoding="utf-8")
    except OSError:
        return [*failures, f"missing required file: {CONTINUOUS_WORK_PROTOCOL}"]
    failures.extend(verify_continuous_protocol(continuous_text))
    failures.extend(verify_prompt_classifications(root))
    return failures


CONTEXT_BUDGET_FILES = ("AGENTS.md", "CLAUDE.md")
CHARS_PER_TOKEN = 4  # standard ~4-chars/token English heuristic; a deterministic estimate, not an exact count  # noqa: E501


def verify_context_budget(root: Path) -> list[str]:
    path = root / ".agent-harness" / "tier.json"
    try:
        payload_raw: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(payload_raw, dict):
        return []
    payload = cast("dict[str, object]", payload_raw)
    # Distinguish an absent budgets key (legitimately unenforced) from a present-but-malformed
    # container. A non-object budgets (string/list/null/number/bool) silently disabled the check
    # before, the same "nothing enforces it" gap the present-but-invalid-value branch below closes.
    # _verify_tier validates only top-level keys, not the budgets container type, so this is the
    # sole reporter of a malformed container.
    if "budgets" not in payload:
        return []
    budgets_raw = payload["budgets"]
    if not isinstance(budgets_raw, dict):
        return ["tier.json budgets must be an object to declare a standing-context budget"]
    budgets = cast("dict[str, object]", budgets_raw)
    if "standing_context_tokens" not in budgets:
        return []
    # A declared-but-unusable budget must fail loudly, not silently disable the check;
    # a corrupted value would otherwise revert to the "nothing enforces it" gap. _verify_tier
    # validates only top-level keys, so the value itself is validated here.
    budget = budgets["standing_context_tokens"]
    if isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
        return [
            "tier.json budgets.standing_context_tokens must be a positive integer to enforce "
            "the standing-context budget"
        ]
    total_chars = 0
    for name in CONTEXT_BUDGET_FILES:
        candidate = root / name
        if candidate.is_file():
            total_chars += len(candidate.read_text(encoding="utf-8"))
    estimate = math.ceil(total_chars / CHARS_PER_TOKEN)
    if estimate > budget:
        return [
            f"standing context (AGENTS.md+CLAUDE.md) ~{estimate} tokens exceeds the declared "
            f"standing_context_tokens budget of {budget}"
        ]
    return []


def verify_settings_deny(payload: object) -> list[str]:
    deny_rules: set[str] = set()
    if isinstance(payload, dict):
        permissions = cast("dict[str, object]", payload).get("permissions")
        if isinstance(permissions, dict):
            deny = cast("dict[str, object]", permissions).get("deny")
            if isinstance(deny, list):
                deny_rules = {rule for rule in cast("list[object]", deny) if isinstance(rule, str)}
    return [
        f'committed .claude/settings.json must deny "{rule}" so the protected-data rule is '
        "harness-enforced (docs/DATA_POLICY.md)"
        for rule in REQUIRED_SETTINGS_READ_DENY
        if rule not in deny_rules
    ]


def verify_repository(root: Path) -> VerificationReport:
    root = root.resolve()
    failures = [
        f"missing required file: {path}" for path in REQUIRED_FILES if not (root / path).is_file()
    ]
    for cold_start_name in ("AGENTS.md", "CLAUDE.md"):
        cold_start = root / cold_start_name
        if cold_start.is_file() and len(cold_start.read_text(encoding="utf-8").splitlines()) > 100:
            failures.append(f"{cold_start_name} exceeds the 100-line cold-start budget")
    adapter = root / "AGENTS.md"
    if adapter.is_file() and "CLAUDE.md" not in adapter.read_text(encoding="utf-8"):
        failures.append("AGENTS.md must name CLAUDE.md as the shared canon")
    canon = root / "CLAUDE.md"
    if canon.is_file() and "## Protected-data rule" not in canon.read_text(encoding="utf-8"):
        failures.append("CLAUDE.md must carry the protected-data rule section")
    settings = root / ".claude" / "settings.json"
    if settings.is_file():
        try:
            settings_payload: object = json.loads(settings.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            failures.append(f".claude/settings.json is not valid JSON: {exc}")
        else:
            if "bypassPermissions" in json.dumps(settings_payload):
                failures.append(
                    "committed .claude/settings.json must not carry bypassPermissions; "
                    "it belongs in gitignored .claude/settings.local.json"
                )
            failures.extend(verify_settings_deny(settings_payload))
    try:
        tracked_local = subprocess.run(
            ["git", "ls-files", "--cached", "--", ".claude/settings.local.json"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        failures.append(
            "git trust probe unavailable: git ls-files could not run, so "
            ".claude/settings.local.json cannot be verified as untracked"
        )
    else:
        if tracked_local.returncode == 0 and tracked_local.stdout.strip():
            failures.append(
                ".claude/settings.local.json is tracked; machine-local trust settings must stay "
                "gitignored"
            )
    current = root / "docs" / "CURRENT_STATE.md"
    if current.is_file():
        text = current.read_text(encoding="utf-8")
        if text.count("exact_resume_point:") != 1:
            failures.append("CURRENT_STATE.md must contain exactly one exact_resume_point")
        if "live git and ci outrank this file" not in text.lower():
            failures.append("CURRENT_STATE.md must state the live-evidence precedence rule")
    policy_failures = [*_verify_tier(root), *verify_governor(root)]
    failures.extend(policy_failures)
    failures.extend(verify_current_state_yaml(root, verified_bootstrap_policy=not policy_failures))
    if (root / "developer_lens_lab_bootstrap_agent_prompt.md").exists():
        failures.append("the commissioning prompt must not become a competing repo authority")
    failures.extend(verify_skill_parity(root))
    failures.extend(verify_agent_friction_parity(root))
    failures.extend(verify_prompt_parity(root))
    failures.extend(verify_context_budget(root))
    failures.extend(verify_markdown_links(root))
    if (root / "tools" / "cards.py").is_file():
        failures.extend(_verify_cards(root))
    failures.extend(check_schemas(root))
    return VerificationReport(tuple(failures))
