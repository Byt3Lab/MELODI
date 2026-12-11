from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Tuple

logger = logging.getLogger("core.deployment.hosting")

# Process-local random secret used to seal loaded HostingPolicy instances in memory.
# Prevents in-process tampering with app.hosting_policy or forged policy objects.
_BOOT_SEAL_KEY: bytes = os.urandom(32)

# Internal sealed registry mapping app instance id -> (HostingPolicy, seal_digest).
# Even if malicious code sets `app.hosting_policy = None`, `get_hosting_policy(app)`
# detects the discrepancy and enforces fail-closed locks.
_SEALED_POLICIES: Dict[int, Tuple["HostingPolicy", str]] = {}

DEFAULT_HOSTING_LOCKS: Dict[str, bool] = {
    # Scaling & Infrastructure — locked by default in Hosting Mode
    "deployment_profile": True,
    "workers": True,
    "cache": True,
    "storage": True,
    "tasks": True,
    "database": True,
    "core_update": True,
    # Modularity & daily UX — left open by default unless hoster opts in
    "restart": False,
    "module_upload": False,
    "vendor_install": False,
    "backups": False,
}

ALL_LOCK_KEYS = tuple(DEFAULT_HOSTING_LOCKS.keys())

VALID_UI_MODES = ("readonly", "hidden")

DEFAULT_PROVIDER_NAME = "Votre hébergeur"
DEFAULT_PROVIDER_MESSAGE = (
    "La mise à l'échelle et la configuration d'infrastructure de cette instance "
    "sont gérées par votre hébergeur."
)


class HostingConfigError(RuntimeError):
    """Erreur fatale levée lorsque la configuration du Mode Hébergeur est absente (si requise),
    corrompue ou non conforme à `strict_fs_check` (comportement fail-closed)."""


def _is_truthy_env(name: str) -> bool:
    raw = os.environ.get(name, "")
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def _compute_policy_seal(canonical_payload: str) -> str:
    return hmac.new(_BOOT_SEAL_KEY, canonical_payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _canonical_policy_payload(
    enabled: bool,
    source: str,
    config_path: str,
    ui_mode: str,
    strict_fs_check: bool,
    provider: Mapping[str, Any],
    locks: Mapping[str, bool],
    enforce: Mapping[str, Any],
) -> str:
    data = {
        "enabled": bool(enabled),
        "source": str(source),
        "config_path": str(config_path),
        "ui_mode": str(ui_mode),
        "strict_fs_check": bool(strict_fs_check),
        "provider": dict(provider),
        "locks": {k: bool(locks.get(k, False)) for k in ALL_LOCK_KEYS},
        "enforce": dict(enforce),
    }
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class HostingPolicy:
    """Politique immuable du Mode Hébergeur gelée en mémoire au démarrage."""

    enabled: bool = False
    source: str = "none"  # "none" | "env_path" | "root_json" | "root_config" | "tamper_fail_closed"
    config_path: str = ""
    ui_mode: str = "readonly"  # "readonly" | "hidden"
    strict_fs_check: bool = False
    provider: Mapping[str, str] = MappingProxyType({})
    locks: Mapping[str, bool] = MappingProxyType({})
    enforce: Mapping[str, Any] = MappingProxyType({})
    fs_warnings: Tuple[str, ...] = ()
    _seal: str = ""

    def is_locked(self, key: str) -> bool:
        if not self.enabled:
            return False
        if not self.verify_seal():
            # Fail-closed if in-memory integrity check fails
            return True
        return bool(self.locks.get(key, False))

    def verify_seal(self) -> bool:
        if not self.enabled and self.source == "none" and not self._seal:
            return True
        expected = _compute_policy_seal(
            _canonical_policy_payload(
                enabled=self.enabled,
                source=self.source,
                config_path=self.config_path,
                ui_mode=self.ui_mode,
                strict_fs_check=self.strict_fs_check,
                provider=self.provider,
                locks=self.locks,
                enforce=self.enforce,
            )
        )
        return hmac.compare_digest(self._seal or "", expected)

    def get_enforced_int(self, key: str, default: Optional[int] = None, min_val: int = 1, max_val: int = 1024) -> Optional[int]:
        if not self.enabled:
            return default
        raw = self.enforce.get(key)
        if raw is None or raw == "":
            return default
        try:
            val = int(raw)
            return max(min_val, min(max_val, val))
        except (ValueError, TypeError):
            return default

    def get_provider_name(self) -> str:
        return str(self.provider.get("name") or DEFAULT_PROVIDER_NAME)

    def get_provider_message(self) -> str:
        return str(self.provider.get("message") or DEFAULT_PROVIDER_MESSAGE)

    def get_support_url(self) -> str:
        return str(self.provider.get("support_url") or "")

    def get_restart_trigger_file(self) -> str:
        if not self.enabled:
            return ""
        return str(self.enforce.get("restart_trigger_file") or "").strip()

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "source": self.source,
            "ui_mode": self.ui_mode,
            "provider": {
                "name": self.get_provider_name(),
                "support_url": self.get_support_url(),
                "message": self.get_provider_message(),
            },
            "locks": {k: self.is_locked(k) for k in ALL_LOCK_KEYS},
            "enforce": {
                k: v
                for k, v in dict(self.enforce).items()
                if k in ("deployment_profile", "max_workers", "db_pool_size", "db_max_overflow", "restart_sync_mode")
            },
            "fs_warnings_count": len(self.fs_warnings),
        }


def _build_fail_closed_policy(reason: str) -> HostingPolicy:
    provider = MappingProxyType({
        "name": DEFAULT_PROVIDER_NAME,
        "support_url": "",
        "message": "Mode hébergeur verrouillé par sécurité (intégrité mémoire compromise).",
    })
    locks = MappingProxyType({k: True for k in ALL_LOCK_KEYS})
    enforce = MappingProxyType({"max_workers": 1})
    seal = _compute_policy_seal(
        _canonical_policy_payload(
            enabled=True,
            source="tamper_fail_closed",
            config_path="",
            ui_mode="readonly",
            strict_fs_check=True,
            provider=provider,
            locks=locks,
            enforce=enforce,
        )
    )
    logger.critical("[MELODI][HOSTING] ALERTE SÉCURITÉ : %s — bascule fail-closed (tous verrous activés).", reason)
    return HostingPolicy(
        enabled=True,
        source="tamper_fail_closed",
        config_path="",
        ui_mode="readonly",
        strict_fs_check=True,
        provider=provider,
        locks=locks,
        enforce=enforce,
        fs_warnings=(reason,),
        _seal=seal,
    )


def _disabled_policy() -> HostingPolicy:
    locks = MappingProxyType({k: False for k in ALL_LOCK_KEYS})
    return HostingPolicy(
        enabled=False,
        source="none",
        config_path="",
        ui_mode="readonly",
        strict_fs_check=False,
        provider=MappingProxyType({}),
        locks=locks,
        enforce=MappingProxyType({}),
        fs_warnings=(),
        _seal="",
    )


class HostingPolicyManager:
    """Charge, valide, audite et scelle en mémoire la politique du Mode Hébergeur."""

    @staticmethod
    def resolve_config_path(root_dir: str) -> Tuple[Optional[str], str]:
        env_path = str(os.environ.get("MELODI_HOSTING_CONFIG") or "").strip()
        if env_path:
            return env_path, "env_path"

        root_json = os.path.join(root_dir, "hosting.json")
        if os.path.exists(root_json):
            return root_json, "root_json"

        root_cfg = os.path.join(root_dir, "hosting.config")
        if os.path.exists(root_cfg):
            return root_cfg, "root_config"

        return None, "none"

    @staticmethod
    def audit_filesystem(root_dir: str, config_path: str) -> List[str]:
        """Vérifie si les fichiers critiques (hosting.json, core/, base/, main.py) sont encore
        modifiables par le processus MELODI courant."""
        warnings: List[str] = []
        targets = [
            ("Fichier hosting", config_path),
            ("Dossier core/", os.path.join(root_dir, "core")),
            ("Dossier base/", os.path.join(root_dir, "base")),
            ("Fichier main.py", os.path.join(root_dir, "main.py")),
        ]
        for label, target in targets:
            if not target or not os.path.exists(target):
                continue
            try:
                if os.access(target, os.W_OK):
                    warnings.append(
                        f"{label} ({target}) est encore modifiable par le processus MELODI. "
                        "En production mutualisée, appliquez des droits lecture seule (ex. scripts/harden_hosting.sh)."
                    )
            except OSError:
                pass
        return warnings

    @classmethod
    def load(cls, root_dir: str) -> HostingPolicy:
        required = _is_truthy_env("MELODI_HOSTING_REQUIRED")
        config_path, source = cls.resolve_config_path(root_dir)

        if not config_path:
            if required:
                raise HostingConfigError(
                    "MELODI_HOSTING_REQUIRED=1 est défini mais aucun fichier hosting.json / hosting.config "
                    f"(ni MELODI_HOSTING_CONFIG) n'a été trouvé dans '{root_dir}'. Démarrage refusé (fail-closed)."
                )
            return _disabled_policy()

        if not os.path.isfile(config_path):
            raise HostingConfigError(
                f"Le fichier de configuration hébergeur '{config_path}' est introuvable ou n'est pas un fichier régulier. "
                "Démarrage refusé (fail-closed)."
            )

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                raw_text = f.read().strip()
        except OSError as exc:
            raise HostingConfigError(
                f"Impossible de lire le fichier hébergeur '{config_path}' : {exc}. Démarrage refusé (fail-closed)."
            ) from exc

        if not raw_text:
            raise HostingConfigError(
                f"Le fichier hébergeur '{config_path}' est vide. Démarrage refusé (fail-closed)."
            )

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise HostingConfigError(
                f"JSON invalide dans le fichier hébergeur '{config_path}' : {exc}. Démarrage refusé (fail-closed)."
            ) from exc

        if not isinstance(data, dict):
            raise HostingConfigError(
                f"Le fichier hébergeur '{config_path}' doit contenir un objet JSON racine. Démarrage refusé (fail-closed)."
            )

        enabled = data.get("enabled", True)
        if not isinstance(enabled, bool):
            raise HostingConfigError(
                f"Le champ 'enabled' dans '{config_path}' doit être un booléen. Démarrage refusé (fail-closed)."
            )

        if not enabled:
            if required:
                raise HostingConfigError(
                    f"MELODI_HOSTING_REQUIRED=1 est défini mais 'enabled' vaut false dans '{config_path}'. "
                    "Démarrage refusé (fail-closed)."
                )
            return _disabled_policy()

        # UI mode
        raw_ui_mode = str(data.get("ui_mode") or "readonly").strip().lower()
        ui_mode = raw_ui_mode if raw_ui_mode in VALID_UI_MODES else "readonly"

        # Provider metadata
        raw_provider = data.get("provider") if isinstance(data.get("provider"), dict) else {}
        provider_dict = {
            "name": str(raw_provider.get("name") or DEFAULT_PROVIDER_NAME).strip() or DEFAULT_PROVIDER_NAME,
            "support_url": str(raw_provider.get("support_url") or "").strip(),
            "message": str(raw_provider.get("message") or DEFAULT_PROVIDER_MESSAGE).strip() or DEFAULT_PROVIDER_MESSAGE,
        }

        # Locks resolution
        lock_all = bool(data.get("lock_all", False))
        raw_locks = data.get("locks") if isinstance(data.get("locks"), dict) else {}
        locks_dict: Dict[str, bool] = {}
        for key in ALL_LOCK_KEYS:
            if lock_all:
                locks_dict[key] = True
            elif key in raw_locks:
                locks_dict[key] = bool(raw_locks[key])
            else:
                locks_dict[key] = DEFAULT_HOSTING_LOCKS[key]

        # Enforce directives
        raw_enforce = data.get("enforce") if isinstance(data.get("enforce"), dict) else {}
        enforce_dict: Dict[str, Any] = {}
        if raw_enforce.get("deployment_profile"):
            from core.deployment.profiles import normalize_profile
            enforce_dict["deployment_profile"] = normalize_profile(str(raw_enforce["deployment_profile"])).value
        if raw_enforce.get("restart_sync_mode"):
            enforce_dict["restart_sync_mode"] = str(raw_enforce["restart_sync_mode"]).strip().lower()
        for int_key, min_v, max_v in (
            ("max_workers", 1, 64),
            ("db_pool_size", 1, 200),
            ("db_max_overflow", 0, 200),
        ):
            if int_key in raw_enforce and raw_enforce[int_key] is not None and str(raw_enforce[int_key]).strip() != "":
                try:
                    enforce_dict[int_key] = max(min_v, min(max_v, int(raw_enforce[int_key])))
                except (ValueError, TypeError) as exc:
                    raise HostingConfigError(
                        f"Valeur entière invalide pour enforce.{int_key} dans '{config_path}'."
                    ) from exc
        if raw_enforce.get("restart_trigger_file"):
            enforce_dict["restart_trigger_file"] = str(raw_enforce["restart_trigger_file"]).strip()

        # Filesystem hardening audit
        strict_fs_check = bool(data.get("strict_fs_check", False))
        fs_warnings = cls.audit_filesystem(root_dir, config_path)
        if fs_warnings:
            for w in fs_warnings:
                logger.warning("[MELODI][HOSTING] %s", w)
            if strict_fs_check:
                raise HostingConfigError(
                    "strict_fs_check=true est activé dans le fichier hébergeur mais des fichiers critiques "
                    f"sont encore modifiables :\n  - " + "\n  - ".join(fs_warnings)
                )

        provider_proxy = MappingProxyType(provider_dict)
        locks_proxy = MappingProxyType(locks_dict)
        enforce_proxy = MappingProxyType(enforce_dict)
        seal = _compute_policy_seal(
            _canonical_policy_payload(
                enabled=True,
                source=source,
                config_path=config_path,
                ui_mode=ui_mode,
                strict_fs_check=strict_fs_check,
                provider=provider_proxy,
                locks=locks_proxy,
                enforce=enforce_proxy,
            )
        )

        policy = HostingPolicy(
            enabled=True,
            source=source,
            config_path=config_path,
            ui_mode=ui_mode,
            strict_fs_check=strict_fs_check,
            provider=provider_proxy,
            locks=locks_proxy,
            enforce=enforce_proxy,
            fs_warnings=tuple(fs_warnings),
            _seal=seal,
        )
        logger.info(
            "[MELODI][HOSTING] Mode Hébergeur ACTIF (source=%s, provider=%s, ui_mode=%s, locks=%s).",
            source,
            provider_dict["name"],
            ui_mode,
            [k for k, v in locks_dict.items() if v],
        )
        return policy


def bind_hosting_policy(app: Any, policy: HostingPolicy) -> None:
    """Scelle la politique hébergeur sur une instance d'application dans le registre interne."""
    if app is None:
        return
    if policy.enabled:
        _SEALED_POLICIES[id(app)] = (policy, policy._seal)
    else:
        _SEALED_POLICIES.pop(id(app), None)
    try:
        setattr(app, "hosting_policy", policy)
    except Exception:
        pass


def unbind_hosting_policy(app: Any) -> None:
    if app is None:
        return
    _SEALED_POLICIES.pop(id(app), None)


def get_hosting_policy(app: Any) -> HostingPolicy:
    """Retourne la politique hébergeur scellée pour cette application.
    Si une altération en mémoire est détectée, bascule immédiatement en fail-closed."""
    if app is None:
        return _disabled_policy()

    app_id = id(app)
    sealed_entry = _SEALED_POLICIES.get(app_id)
    attr_policy = getattr(app, "hosting_policy", None)

    if sealed_entry is not None:
        sealed_policy, expected_seal = sealed_entry
        if attr_policy is not sealed_policy:
            return _build_fail_closed_policy("app.hosting_policy a été remplacé ou supprimé en mémoire")
        if not isinstance(sealed_policy, HostingPolicy) or not sealed_policy.verify_seal():
            return _build_fail_closed_policy("Le sceau d'intégrité de HostingPolicy est invalide")
        if not hmac.compare_digest(sealed_policy._seal, expected_seal):
            return _build_fail_closed_policy("Divergence du sceau de HostingPolicy")
        return sealed_policy

    if isinstance(attr_policy, HostingPolicy):
        if attr_policy.enabled and not attr_policy.verify_seal():
            return _build_fail_closed_policy("Objet HostingPolicy falsifié détecté sur app")
        return attr_policy

    cfg = getattr(app, "config", None)
    cfg_policy = getattr(cfg, "HOSTING_POLICY", None) if cfg is not None else None
    if isinstance(cfg_policy, HostingPolicy):
        if cfg_policy.enabled and not cfg_policy.verify_seal():
            return _build_fail_closed_policy("Objet HostingPolicy falsifié détecté sur config")
        return cfg_policy

    return _disabled_policy()


def is_hosting_locked(app: Any, lock_key: str) -> bool:
    """Vérifie si une opération donnée est verrouillée par le Mode Hébergeur."""
    policy = get_hosting_policy(app)
    return policy.is_locked(lock_key)


def hosting_locked_response(response: Any, app: Any, lock_key: str, action_label: str = "Cette opération"):
    """Retourne une réponse HTTP 403 standardisée lorsqu'une opération est verrouillée par l'hébergeur."""
    policy = get_hosting_policy(app)
    provider_name = policy.get_provider_name()
    provider_msg = policy.get_provider_message()
    support_url = policy.get_support_url()

    payload = {
        "success": False,
        "status": "error",
        "code": "HOSTING_LOCKED",
        "lock_key": lock_key,
        "provider": {
            "name": provider_name,
            "support_url": support_url,
            "message": provider_msg,
        },
        "error": f"{action_label} est verrouillée par le Mode Hébergeur ({provider_name}). {provider_msg}",
        "message": f"{action_label} est verrouillée par {provider_name}.",
    }
    if hasattr(response, "send_json"):
        return response.send_json(payload, status=403)
    return response.render_json(payload, status_code=403)


def touch_restart_trigger_file(root_dir: str, trigger_file: str) -> Tuple[bool, str]:
    """Touche un fichier déclencheur de redémarrage (ex. tmp/restart.txt pour Phusion Passenger / cPanel)."""
    if not trigger_file:
        return False, "Aucun fichier déclencheur configuré."
    try:
        path = Path(trigger_file)
        if not path.is_absolute():
            path = Path(root_dir) / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
        os.utime(path, None)
        return True, str(path)
    except OSError as exc:
        return False, str(exc)
