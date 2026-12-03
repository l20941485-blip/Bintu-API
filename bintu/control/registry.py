"""Load and validate the JSON-backed Control Plane registries."""

import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

from bintu.control.config import DATA_DIR, REGISTRY_FILES
from bintu.control.errors import RegistryValidationError, UnknownToolError

_REQUIRED_ROLES = {
    "viewer",
    "contributor",
    "reviewer",
    "administrator",
    "auditor",
}
_SEVERITIES = {"info", "warning", "error", "critical"}
_TOOL_LIFECYCLES = {"enabled", "planned", "disabled", "deprecated"}
_FEATURE_STATES = {"enabled", "disabled", "planned", "experimental"}
_CAPABILITY_NAMES = {
    "conversational_assistance",
    "url_ingestion",
    "document_upload",
    "batch_ingestion",
    "knowledge_retrieval",
    "knowledge_assistance",
    "exact_source_citations",
}
_REQUIRED_ERROR_CODES = {
    "invalid_request",
    "unauthorized",
    "forbidden",
    "not_found",
    "conflict",
    "rate_limited",
    "url_safety_rejected",
    "unsupported_url_scheme",
    "invalid_url",
    "ingestion_failed",
    "knowledge_unavailable",
    "contract_violation",
    "feature_disabled",
    "tool_unavailable",
    "internal_error",
}
_SEMVER_PATTERN = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
_IDENTIFIER_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")
_TOOL_FIELDS = {
    "name",
    "tool_id",
    "public_name",
    "title",
    "description",
    "aliases",
    "version",
    "contract_version",
    "status",
    "owner",
    "availability",
    "advertised",
    "call_authorized",
    "feature_flag",
    "requires_auth",
    "audit",
    "input_schema_ref",
    "output_schema_ref",
    "capabilities",
    "deprecation",
    "enabled",
    "planned_capabilities",
    "required_permissions",
    "error_codes",
    "documentation_path",
}


def _read_registry(name: str, data_dir: str | Path | None = None) -> Any:
    directory = Path(data_dir) if data_dir is not None else DATA_DIR
    filename = REGISTRY_FILES[name]
    path = directory / filename
    try:
        with path.open(encoding="utf-8") as registry_file:
            return json.load(registry_file)
    except FileNotFoundError as error:
        raise RegistryValidationError(
            f"Registry file '{path}' is missing."
        ) from error
    except json.JSONDecodeError as error:
        raise RegistryValidationError(
            f"Registry file '{path}' contains invalid JSON: {error.msg} "
            f"at line {error.lineno}, column {error.colno}."
        ) from error
    except OSError as error:
        raise RegistryValidationError(
            f"Unable to read registry file '{path}': {error}."
        ) from error


def _require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RegistryValidationError(f"{label} must be a JSON object.")
    return value


def _require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise RegistryValidationError(f"{label} must be a JSON array.")
    return value


def _require_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RegistryValidationError(f"{label} must be a non-empty string.")
    return value


def _require_boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise RegistryValidationError(f"{label} must be a boolean.")
    return value


def _require_semver(value: Any, label: str) -> str:
    version = _require_string(value, label)
    if not _SEMVER_PATTERN.fullmatch(version):
        raise RegistryValidationError(
            f"{label} must be a valid semantic version (MAJOR.MINOR.PATCH)."
        )
    return version


def _require_identifier(value: Any, label: str) -> str:
    identifier = _require_string(value, label)
    if not _IDENTIFIER_PATTERN.fullmatch(identifier):
        raise RegistryValidationError(
            f"{label} must use lowercase identifier characters "
            "(letters, digits, dots, underscores, or hyphens)."
        )
    return identifier


def _validate_features(data_dir: str | Path | None = None) -> dict[str, Any]:
    data = _require_object(_read_registry("features", data_dir), "features")
    chunking = _require_object(data.get("chunking"), "features.chunking")
    _require_boolean(chunking.get("enabled"), "features.chunking.enabled")
    chunk_size = chunking.get("default_chunk_size")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise RegistryValidationError(
            "features.chunking.default_chunk_size must be a positive integer."
        )
    overlap = chunking.get("default_chunk_overlap")
    if isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0:
        raise RegistryValidationError(
            "features.chunking.default_chunk_overlap must be a non-negative integer."
        )
    if overlap >= chunk_size:
        raise RegistryValidationError(
            "features.chunking.default_chunk_overlap must be less than "
            "features.chunking.default_chunk_size."
        )
    strategies = _require_list(
        chunking.get("allowed_strategies"),
        "features.chunking.allowed_strategies",
    )
    if not strategies or any(
        not isinstance(item, str) or not item.strip() for item in strategies
    ):
        raise RegistryValidationError(
            "features.chunking.allowed_strategies must contain non-empty strings."
        )
    if len(set(strategies)) != len(strategies):
        raise RegistryValidationError(
            "features.chunking.allowed_strategies must not contain duplicates."
        )

    ingestion = _require_object(data.get("ingestion"), "features.ingestion")
    url = _require_object(ingestion.get("url"), "features.ingestion.url")
    _require_boolean(url.get("enabled"), "features.ingestion.url.enabled")
    schemes = _require_list(
        url.get("allowed_schemes"),
        "features.ingestion.url.allowed_schemes",
    )
    if not schemes or any(not isinstance(item, str) or not item for item in schemes):
        raise RegistryValidationError(
            "features.ingestion.url.allowed_schemes must contain non-empty strings."
        )
    for capability in ("document", "batch"):
        item = _require_object(
            ingestion.get(capability),
            f"features.ingestion.{capability}",
        )
        _require_boolean(
            item.get("enabled"),
            f"features.ingestion.{capability}.enabled",
        )
        _require_string(item.get("status"), f"features.ingestion.{capability}.status")

    mobile = _require_object(data.get("mobile_access"), "features.mobile_access")
    _require_boolean(mobile.get("enabled"), "features.mobile_access.enabled")
    citations = _require_object(data.get("citations"), "features.citations")
    _require_boolean(citations.get("enabled"), "features.citations.enabled")
    _require_boolean(
        citations.get("exact_source_spans_required"),
        "features.citations.exact_source_spans_required",
    )
    feature_flags = _require_object(
        data.get("feature_flags"),
        "features.feature_flags",
    )
    for flag_name, raw_flag in feature_flags.items():
        _require_identifier(flag_name, "features.feature_flags name")
        flag = _require_object(
            raw_flag,
            f"features.feature_flags.{flag_name}",
        )
        state = _require_string(
            flag.get("state"),
            f"features.feature_flags.{flag_name}.state",
        )
        if state not in _FEATURE_STATES:
            raise RegistryValidationError(
                f"features.feature_flags.{flag_name}.state must be one of "
                f"{sorted(_FEATURE_STATES)}."
            )
        default = _require_string(
            flag.get("default"),
            f"features.feature_flags.{flag_name}.default",
        )
        if default not in _FEATURE_STATES:
            raise RegistryValidationError(
                f"features.feature_flags.{flag_name}.default must be one of "
                f"{sorted(_FEATURE_STATES)}."
            )
        if default == "enabled" and state != "enabled":
            raise RegistryValidationError(
                f"features.feature_flags.{flag_name}.default='enabled' "
                "requires state='enabled'."
            )
    return data


def _validate_tools(data_dir: str | Path | None = None) -> dict[str, Any]:
    data = _require_object(_read_registry("tools", data_dir), "tools")
    _require_semver(data.get("schema_version"), "tools.schema_version")
    tools = _require_list(data.get("tools"), "tools.tools")
    tool_ids: set[str] = set()
    public_names: set[str] = set()
    registered_aliases: set[str] = set()
    replacement_ids: set[str] = set()
    all_aliases: set[str] = set()
    all_public_names: set[str] = set()

    for pre_index, pre_value in enumerate(tools):
        pre_label = f"tools.tools[{pre_index}]"
        pre_tool = _require_object(pre_value, pre_label)
        pre_tool_id = _require_identifier(
            pre_tool.get("tool_id"),
            f"{pre_label}.tool_id",
        )
        pre_public_name = _require_identifier(
            pre_tool.get("public_name"),
            f"{pre_label}.public_name",
        )
        pre_aliases = _require_list(
            pre_tool.get("aliases"),
            f"{pre_label}.aliases",
        )
        if pre_tool_id in all_public_names:
            raise RegistryValidationError(
                f"Duplicate tool_id '{pre_tool_id}'."
            )
        all_public_names.add(pre_tool_id)
        all_public_names.add(pre_public_name)
        for pre_alias in pre_aliases:
            pre_alias = _require_identifier(
                pre_alias,
                f"{pre_label}.aliases",
            )
            if pre_alias in all_aliases:
                raise RegistryValidationError(
                    f"Duplicate tool alias '{pre_alias}'."
                )
            all_aliases.add(pre_alias)
    collisions = all_aliases.intersection(all_public_names)
    if collisions:
        raise RegistryValidationError(
            f"Tool public_name/tool_id collides with alias: {sorted(collisions)}."
        )

    for index, value in enumerate(tools):
        label = f"tools.tools[{index}]"
        tool = _require_object(value, label)
        unknown_fields = set(tool).difference(_TOOL_FIELDS)
        if unknown_fields:
            raise RegistryValidationError(
                f"{label} contains unknown fields: {sorted(unknown_fields)}."
            )

        tool_id = _require_identifier(tool.get("tool_id"), f"{label}.tool_id")
        public_name = _require_identifier(
            tool.get("public_name"),
            f"{label}.public_name",
        )
        name = _require_identifier(tool.get("name"), f"{label}.name")
        if name != tool_id:
            raise RegistryValidationError(
                f"{label}.name must match {label}.tool_id for backward compatibility."
            )

        _require_string(tool.get("title"), f"{label}.title")
        _require_string(
            tool.get("description"),
            f"{label}.description",
        )
        status = _require_string(tool.get("status"), f"{label}.status")
        if status not in _TOOL_LIFECYCLES:
            raise RegistryValidationError(
                f"{label}.status must be one of {sorted(_TOOL_LIFECYCLES)}."
            )
        alias_list = _require_list(tool.get("aliases"), f"{label}.aliases")
        if any(not isinstance(alias, str) or not alias.strip() for alias in alias_list):
            raise RegistryValidationError(
                f"{label}.aliases must contain non-empty strings."
            )
        for alias in alias_list:
            _require_identifier(alias, f"{label}.aliases")
        if len(set(alias_list)) != len(alias_list):
            raise RegistryValidationError(
                f"{label}.aliases must not contain duplicates."
            )
        _require_semver(tool.get("version"), f"{label}.version")
        _require_semver(
            tool.get("contract_version"),
            f"{label}.contract_version",
        )
        _require_identifier(tool.get("owner"), f"{label}.owner")
        _require_boolean(tool.get("enabled"), f"{label}.enabled")
        _require_boolean(tool.get("requires_auth"), f"{label}.requires_auth")
        _require_boolean(tool.get("audit"), f"{label}.audit")

        availability = _require_identifier(
            tool.get("availability"),
            f"{label}.availability",
        )
        if availability not in _TOOL_LIFECYCLES:
            raise RegistryValidationError(
                f"{label}.availability must be one of {sorted(_TOOL_LIFECYCLES)}."
            )
        _require_boolean(tool.get("advertised"), f"{label}.advertised")
        _require_boolean(tool.get("call_authorized"), f"{label}.call_authorized")
        _require_identifier(tool.get("feature_flag"), f"{label}.feature_flag")

        if tool_id in tool_ids:
            raise RegistryValidationError(f"Duplicate tool_id '{tool_id}'.")
        if public_name in public_names:
            raise RegistryValidationError(
                f"Duplicate public_name '{public_name}'."
            )
        if public_name in alias_list or public_name in registered_aliases:
            raise RegistryValidationError(
                f"public_name '{public_name}' collides with a tool alias."
            )
        if public_name != tool_id:
            raise RegistryValidationError(
                f"{label}.public_name must match {label}.tool_id "
                "unless a documented compatibility mapping is required."
            )
        for tool_alias in alias_list:
            if tool_alias in registered_aliases:
                raise RegistryValidationError(
                    f"Duplicate tool alias '{tool_alias}'."
                )
            if tool_alias in public_names:
                raise RegistryValidationError(
                    f"Tool alias '{tool_alias}' collides with a public_name."
                )
        tool_ids.add(tool_id)
        public_names.add(public_name)
        registered_aliases.update(alias_list)

        capabilities = _require_list(
            tool.get("capabilities"),
            f"{label}.capabilities",
        )
        if any(not isinstance(item, str) or not item.strip() for item in capabilities):
            raise RegistryValidationError(
                f"{label}.capabilities must contain non-empty strings."
            )
        unknown_capabilities = set(capabilities).difference(_CAPABILITY_NAMES)
        if unknown_capabilities:
            raise RegistryValidationError(
                f"{label}.capabilities contains invalid names: "
                f"{sorted(unknown_capabilities)}."
            )
        if len(set(capabilities)) != len(capabilities):
            raise RegistryValidationError(
                f"{label}.capabilities must not contain duplicates."
            )
        planned_capabilities = _require_list(
            tool.get("planned_capabilities"),
            f"{label}.planned_capabilities",
        )
        if any(
            not isinstance(item, str) or not item.strip()
            for item in planned_capabilities
        ):
            raise RegistryValidationError(
                f"{label}.planned_capabilities must contain non-empty strings."
            )
        unknown_planned = set(planned_capabilities).difference(_CAPABILITY_NAMES)
        if unknown_planned:
            raise RegistryValidationError(
                f"{label}.planned_capabilities contains invalid names: "
                f"{sorted(unknown_planned)}."
            )
        if len(set(planned_capabilities)) != len(planned_capabilities):
            raise RegistryValidationError(
                f"{label}.planned_capabilities must not contain duplicates."
            )
        if set(capabilities).intersection(planned_capabilities):
            raise RegistryValidationError(
                f"{label}.capabilities and {label}.planned_capabilities "
                "must not overlap."
            )
        if tool_id == "ingest" and (
            set(capabilities) != {"url_ingestion"}
            or set(planned_capabilities)
            != {"document_upload", "batch_ingestion"}
        ):
            raise RegistryValidationError(
                "ingest must expose only url_ingestion; document_upload and "
                "batch_ingestion must remain planned."
            )

        for field in ("required_permissions", "error_codes"):
            values = _require_list(tool.get(field), f"{label}.{field}")
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise RegistryValidationError(
                    f"{label}.{field} must contain non-empty strings."
                )
        _require_string(tool.get("input_schema_ref"), f"{label}.input_schema_ref")
        _require_string(tool.get("output_schema_ref"), f"{label}.output_schema_ref")
        _require_string(tool.get("documentation_path"), f"{label}.documentation_path")

        deprecation = _require_object(
            tool.get("deprecation"),
            f"{label}.deprecation",
        )
        deprecated = _require_boolean(
            deprecation.get("deprecated"),
            f"{label}.deprecation.deprecated",
        )
        replacement = deprecation.get("replacement_tool_id")
        if replacement is not None:
            _require_identifier(
                replacement,
                f"{label}.deprecation.replacement_tool_id",
            )
        if status == "deprecated" or deprecated:
            if replacement is None:
                raise RegistryValidationError(
                    f"{label}.deprecation.replacement_tool_id is required "
                    "for deprecated tools."
                )
            _require_string(
                deprecation.get("message"),
                f"{label}.deprecation.message",
            )
            replacement_ids.add(replacement)

        if status == "enabled":
            if not (
                tool["enabled"]
                and availability == "enabled"
                and tool["advertised"]
                and tool["call_authorized"]
            ):
                raise RegistryValidationError(
                    f"{label} enabled state requires enabled availability, "
                    "advertisement, and call authorization."
                )
        elif status == "deprecated":
            configured_callable = (
                deprecated
                and tool["enabled"]
                and availability == "deprecated"
                and tool["advertised"]
                and tool["call_authorized"]
            )
            if any(
                (tool["enabled"], tool["advertised"], tool["call_authorized"])
            ) and not configured_callable:
                raise RegistryValidationError(
                    f"{label} deprecated callability must be explicitly "
                    "configured in deprecation metadata and availability."
                )
        elif tool["enabled"] or tool["advertised"] or tool["call_authorized"]:
            raise RegistryValidationError(
                f"{label} in lifecycle state '{status}' cannot be enabled, "
                "advertised, or call-authorized."
            )

    feature_flags = _validate_features(data_dir)["feature_flags"]
    missing_replacements = replacement_ids.difference(tool_ids)
    if missing_replacements:
        raise RegistryValidationError(
            "Deprecated tools reference unknown replacement tool IDs: "
            f"{sorted(missing_replacements)}."
        )
    for tool in tools:
        flag = feature_flags.get(tool["feature_flag"])
        if flag is None:
            raise RegistryValidationError(
                f"Tool '{tool['tool_id']}' references unknown feature flag "
                f"'{tool['feature_flag']}'."
            )
        if tool["status"] == "enabled" and flag["state"] != "enabled":
            raise RegistryValidationError(
                f"Enabled tool '{tool['tool_id']}' requires feature flag "
                f"'{tool['feature_flag']}' to be enabled."
            )
    return data


def _validate_errors(data_dir: str | Path | None = None) -> dict[str, Any]:
    data = _require_object(_read_registry("errors", data_dir), "errors")
    errors = _require_list(data.get("errors"), "errors.errors")
    codes: set[str] = set()
    for index, value in enumerate(errors):
        label = f"errors.errors[{index}]"
        item = _require_object(value, label)
        code = _require_string(item.get("code"), f"{label}.code")
        _require_identifier(code, f"{label}.code")
        if code in codes:
            raise RegistryValidationError(f"Duplicate error code '{code}'.")
        codes.add(code)
        for field in ("user_message", "cause", "remediation"):
            _require_string(item.get(field), f"{label}.{field}")
        severity = _require_string(item.get("severity"), f"{label}.severity")
        if severity not in _SEVERITIES:
            raise RegistryValidationError(
                f"{label}.severity must be one of {sorted(_SEVERITIES)}."
            )
        rest_status = item.get("rest_status")
        if isinstance(rest_status, bool) or not isinstance(rest_status, int):
            raise RegistryValidationError(
                f"{label}.rest_status must be an HTTP status integer."
            )
        if rest_status < 400 or rest_status > 599:
            raise RegistryValidationError(
                f"{label}.rest_status must be an HTTP 4xx or 5xx status."
            )
        mcp_behavior = _require_string(
            item.get("mcp_behavior"),
            f"{label}.mcp_behavior",
        )
        if mcp_behavior not in {"tool_error", "result"}:
            raise RegistryValidationError(
                f"{label}.mcp_behavior must be 'tool_error' or 'result'."
            )
        _require_string(
            item.get("retry_guidance"),
            f"{label}.retry_guidance",
        )
        _require_boolean(
            item.get("client_correctable"),
            f"{label}.client_correctable",
        )
        _require_boolean(item.get("public_safe"), f"{label}.public_safe")
    missing = _REQUIRED_ERROR_CODES.difference(codes)
    if missing:
        raise RegistryValidationError(
            f"errors registry is missing required codes: {sorted(missing)}."
        )
    return data


def _validate_policies(data_dir: str | Path | None = None) -> dict[str, Any]:
    data = _require_object(_read_registry("policies", data_dir), "policies")
    permissions = _require_list(data.get("permissions"), "policies.permissions")
    if any(not isinstance(item, str) or not item.strip() for item in permissions):
        raise RegistryValidationError(
            "policies.permissions must contain non-empty strings."
        )
    if len(set(permissions)) != len(permissions):
        raise RegistryValidationError("policies.permissions must not contain duplicates.")
    known_permissions = set(permissions)

    roles = _require_object(data.get("roles"), "policies.roles")
    missing_roles = _REQUIRED_ROLES.difference(roles)
    if missing_roles:
        raise RegistryValidationError(
            f"policies.roles is missing required roles: {sorted(missing_roles)}."
        )
    for role, grants in roles.items():
        _require_string(role, "policies.roles role name")
        grants = _require_list(grants, f"policies.roles.{role}")
        if any(not isinstance(permission, str) for permission in grants):
            raise RegistryValidationError(
                f"policies.roles.{role} must contain permission strings."
            )
        if len(set(grants)) != len(grants):
            raise RegistryValidationError(
                f"policies.roles.{role} must not contain duplicate permissions."
            )
        unknown = set(grants).difference(known_permissions)
        if unknown:
            raise RegistryValidationError(
                f"policies.roles.{role} contains unknown permissions: "
                f"{sorted(unknown)}."
            )
    return data


def _validate_documentation(data_dir: str | Path | None = None) -> dict[str, Any]:
    data = _require_object(
        _read_registry("documentation", data_dir),
        "documentation",
    )
    templates = _require_list(data.get("templates"), "documentation.templates")
    paths: set[str] = set()
    for index, value in enumerate(templates):
        label = f"documentation.templates[{index}]"
        item = _require_object(value, label)
        path = _require_string(item.get("path"), f"{label}.path")
        _require_string(item.get("purpose"), f"{label}.purpose")
        if path in paths:
            raise RegistryValidationError(
                f"Duplicate documentation template path '{path}'."
            )
        paths.add(path)
    return data


def _validate_releases(data_dir: str | Path | None = None) -> dict[str, Any]:
    data = _require_object(_read_registry("releases", data_dir), "releases")
    releases = _require_list(data.get("releases"), "releases.releases")
    for index, value in enumerate(releases):
        label = f"releases.releases[{index}]"
        item = _require_object(value, label)
        for field in ("version", "date", "summary"):
            _require_string(item.get(field), f"{label}.{field}")
    return data


def get_features(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Return validated feature configuration."""
    return _validate_features(data_dir)


def get_tools(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Return validated tool metadata."""
    return _validate_tools(data_dir)


def get_tool_metadata(
    tool_name: str,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Return metadata for an exact, case-sensitive tool name."""
    for tool in get_tools(data_dir)["tools"]:
        if tool["name"] == tool_name:
            return deepcopy(tool)
    raise UnknownToolError(
        f"Unknown Control Plane tool name '{tool_name}'."
    )


def resolve_tool_alias(
    alias: str,
    data_dir: str | Path | None = None,
) -> str | None:
    """Resolve an exact alias to its target tool name."""
    for tool in get_tools(data_dir)["tools"]:
        if alias in tool["aliases"]:
            return tool["name"]
    return None


def list_tools(data_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """Return all tool metadata in registry order."""
    return deepcopy(get_tools(data_dir)["tools"])


def list_aliases(
    data_dir: str | Path | None = None,
) -> dict[str, str]:
    """Return exact alias-to-tool-name mappings."""
    aliases: dict[str, str] = {}
    for tool in get_tools(data_dir)["tools"]:
        for alias in tool["aliases"]:
            aliases[alias] = tool["name"]
    return aliases


def is_tool_callable(
    tool_id: str,
    data_dir: str | Path | None = None,
) -> bool:
    """Return whether a registered tool is explicitly callable."""
    tool = next(
        (
            item
            for item in get_tools(data_dir)["tools"]
            if item["tool_id"] == tool_id
        ),
        None,
    )
    if tool is None:
        return False
    if tool["status"] not in {"enabled", "deprecated"}:
        return False
    feature_flags = get_features(data_dir).get("feature_flags", {})
    flag = feature_flags.get(tool["feature_flag"])
    if not isinstance(flag, dict) or flag.get("state") != "enabled":
        return False
    if tool["status"] == "deprecated":
        return bool(
            tool["deprecation"]["deprecated"]
            and tool["enabled"]
            and tool["availability"] == "deprecated"
            and tool["call_authorized"]
        )
    return bool(
        tool["enabled"]
        and tool["availability"] == "enabled"
        and tool["advertised"]
        and tool["call_authorized"]
    )


def get_error_catalog(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Return validated error metadata."""
    return _validate_errors(data_dir)


def get_public_error(
    code: str,
    data_dir: str | Path | None = None,
) -> dict[str, Any] | None:
    """Return stable public metadata for an exact error code."""
    for item in get_error_catalog(data_dir)["errors"]:
        if item["code"] == code:
            return deepcopy(item)
    return None


def get_policies(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Return validated permissions and role metadata."""
    return _validate_policies(data_dir)


def get_documentation(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Return validated documentation template metadata."""
    return _validate_documentation(data_dir)


def get_releases(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Return validated release metadata."""
    return _validate_releases(data_dir)


def validate_all_registries(data_dir: str | Path | None = None) -> None:
    """Validate every registry file without returning registry contents."""
    for validator in (
        _validate_features,
        _validate_tools,
        _validate_errors,
        _validate_policies,
        _validate_documentation,
        _validate_releases,
    ):
        validator(data_dir)
