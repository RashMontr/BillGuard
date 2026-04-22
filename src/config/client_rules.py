"""Load client-specific validation rules from repository config."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path


CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "client_profiles.json"


@dataclass(frozen=True)
class ClientRules:
    """Business-rule switches and tolerances for one client profile."""

    profile_name: str
    label: str
    description: str
    rate_tolerance: float = 0.0
    hours_tolerance: float = 0.0
    amount_tolerance: float = 0.0
    enforce_worked_hours_limit: bool = True
    enforce_billed_hours_limit: bool = True


def _load_raw_config(config_path: str | Path | None = None) -> dict:
    path = Path(config_path) if config_path else CONFIG_PATH

    if not path.exists():
        raise FileNotFoundError(f"Client profile config file was not found: {path}")

    return json.loads(path.read_text(encoding="utf-8"))


def _coerce_float(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def list_client_profiles(config_path: str | Path | None = None) -> dict[str, dict[str, str]]:
    """Return lightweight metadata for all configured profiles."""
    config = _load_raw_config(config_path)
    profiles = config.get("profiles", {})

    return {
        name: {
            "label": str(profile.get("label", name)),
            "description": str(profile.get("description", "")).strip(),
        }
        for name, profile in profiles.items()
    }


def load_client_rules(
    profile_name: str | None = None,
    config_path: str | Path | None = None,
) -> ClientRules:
    """Load one client profile and normalize values used by detection logic."""
    config = _load_raw_config(config_path)
    profiles = config.get("profiles", {})

    selected_profile = (profile_name or config.get("default_profile") or "default").strip()
    raw_profile = profiles.get(selected_profile)

    if raw_profile is None:
        available_profiles = ", ".join(sorted(profiles))
        raise ValueError(
            f"Unknown client profile '{selected_profile}'. "
            f"Available profiles: {available_profiles}"
        )

    return ClientRules(
        profile_name=selected_profile,
        label=str(raw_profile.get("label", selected_profile)),
        description=str(raw_profile.get("description", "")).strip(),
        rate_tolerance=_coerce_float(raw_profile.get("rate_tolerance", 0)),
        hours_tolerance=_coerce_float(raw_profile.get("hours_tolerance", 0)),
        amount_tolerance=_coerce_float(raw_profile.get("amount_tolerance", 0)),
        enforce_worked_hours_limit=bool(
            raw_profile.get("enforce_worked_hours_limit", True)
        ),
        enforce_billed_hours_limit=bool(
            raw_profile.get("enforce_billed_hours_limit", True)
        ),
    )
