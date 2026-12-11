from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from core.application import Application

logger = logging.getLogger("core.deployment.profiles")


class DeploymentProfile(str, Enum):
    BASIC = "basic"
    BASIC_PLUS = "basic_plus"
    ADVANCED = "advanced"
    ULTIMATE = "ultimate"


class RestartSyncMode(str, Enum):
    LOCAL = "local"
    REDIS_PUBSUB = "redis_pubsub"
    SUPERVISOR = "supervisor"
    CLUSTER = "cluster"


PROFILE_ORDER: Dict[str, int] = {
    DeploymentProfile.BASIC.value: 1,
    DeploymentProfile.BASIC_PLUS.value: 2,
    DeploymentProfile.ADVANCED.value: 3,
    DeploymentProfile.ULTIMATE.value: 4,
}


PROFILE_SPECS: Dict[str, Dict[str, Any]] = {
    DeploymentProfile.BASIC.value: {
        "id": DeploymentProfile.BASIC.value,
        "order": 1,
        "name": "Basique",
        "subtitle": "1 instance unique, déploiement autonome",
        "description": (
            "Adapté aux petites organisations ou environnements de développement. "
            "Une seule instance, stockage local autorisé, aucun cache externe requis."
        ),
        "icon": "computer",
        "badge_class": "ds-badge-secondary",
        "min_workers": 1,
        "requires_postgres": False,
        "requires_distributed_cache": False,
        "allows_local_storage": True,
        "requires_env_secrets": False,
        "requires_external_tasks": False,
        "requires_restart_sync": False,
        "immutable_runtime": False,
        "requirements_summary": [
            "1 instance / worker minimum",
            "SQLite ou PostgreSQL",
            "Cache mémoire, fichier ou Redis",
            "Stockage local autorisé",
        ],
    },
    DeploymentProfile.BASIC_PLUS.value: {
        "id": DeploymentProfile.BASIC_PLUS.value,
        "order": 2,
        "name": "Basique Plus",
        "subtitle": "Multi-instances sur un nœud avec cache partagé",
        "description": (
            "Pour monter en charge sur un serveur avec au moins 2 instances/workers. "
            "Impose PostgreSQL et un cache distribué (ex. Redis). Le stockage local reste autorisé."
        ),
        "icon": "layers",
        "badge_class": "ds-badge-info",
        "min_workers": 2,
        "requires_postgres": True,
        "requires_distributed_cache": True,
        "allows_local_storage": True,
        "requires_env_secrets": False,
        "requires_external_tasks": False,
        "requires_restart_sync": False,
        "immutable_runtime": False,
        "requirements_summary": [
            "Au moins 2 instances / workers",
            "PostgreSQL obligatoire",
            "Cache distribué obligatoire (Redis ou module distribué)",
            "Stockage local encore autorisé",
        ],
    },
    DeploymentProfile.ADVANCED.value: {
        "id": DeploymentProfile.ADVANCED.value,
        "order": 3,
        "name": "Avancé",
        "subtitle": "Multi-nœuds, stockage distant et restarts synchronisés",
        "description": (
            "Architecture distribuée sur plusieurs serveurs exécutant chacun plusieurs instances. "
            "Stockage local interdit (module de stockage distant requis), cache distribué, secrets ENV "
            "et synchronisation des redémarrages (Superviseur externe ou Redis Pub/Sub)."
        ),
        "icon": "hub",
        "badge_class": "ds-badge-warning",
        "min_workers": 2,
        "requires_postgres": True,
        "requires_distributed_cache": True,
        "allows_local_storage": False,
        "requires_env_secrets": True,
        "requires_external_tasks": False,
        "requires_restart_sync": True,
        "immutable_runtime": False,
        "requirements_summary": [
            "Au moins 2 instances / workers par nœud",
            "PostgreSQL + Cache distribué (Redis) obligatoires",
            "Stockage local interdit (module de stockage externe requis)",
            "Secrets via variables d'environnement (MELODI_SECRET_KEY, MELODI_JWT_SECRET_KEY)",
            "Synchronisation des restarts obligatoire (Superviseur ou Redis Pub/Sub)",
        ],
    },
    DeploymentProfile.ULTIMATE.value: {
        "id": DeploymentProfile.ULTIMATE.value,
        "order": 4,
        "name": "Ultime (Cluster)",
        "subtitle": "Cluster haute disponibilité, immuable et workers dédiés",
        "description": (
            "Déploiement cluster orchestré (Kubernetes / Docker Swarm / Nomad). "
            "Images immuables (aucune modification disque à chaud), workers asynchrones dédiés "
            "obligatoires, stockage distant, cache distribué et redémarrages pilotés par l'orchestrateur."
        ),
        "icon": "cloud_done",
        "badge_class": "ds-badge-primary",
        "min_workers": 2,
        "requires_postgres": True,
        "requires_distributed_cache": True,
        "allows_local_storage": False,
        "requires_env_secrets": True,
        "requires_external_tasks": True,
        "requires_restart_sync": False,
        "immutable_runtime": True,
        "requirements_summary": [
            "Tous les prérequis du mode Avancé",
            "Workers asynchrones dédiés obligatoires (broker externe, 'internal' interdit)",
            "Runtime immuable (installation ZIP / pip à chaud désactivés)",
            "Redémarrages et rolling-updates délégués à l'orchestrateur cluster",
            "Probes /healthz et /readyz actives",
        ],
    },
}


def normalize_profile(value: Optional[str]) -> DeploymentProfile:
    if not value:
        return DeploymentProfile.BASIC
    raw = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "basique": DeploymentProfile.BASIC.value,
        "basic": DeploymentProfile.BASIC.value,
        "1": DeploymentProfile.BASIC.value,
        "basique_plus": DeploymentProfile.BASIC_PLUS.value,
        "basic_plus": DeploymentProfile.BASIC_PLUS.value,
        "basic+": DeploymentProfile.BASIC_PLUS.value,
        "2": DeploymentProfile.BASIC_PLUS.value,
        "avance": DeploymentProfile.ADVANCED.value,
        "avancé": DeploymentProfile.ADVANCED.value,
        "advanced": DeploymentProfile.ADVANCED.value,
        "3": DeploymentProfile.ADVANCED.value,
        "ultime": DeploymentProfile.ULTIMATE.value,
        "ultimate": DeploymentProfile.ULTIMATE.value,
        "cluster": DeploymentProfile.ULTIMATE.value,
        "4": DeploymentProfile.ULTIMATE.value,
    }
    resolved = aliases.get(raw, DeploymentProfile.BASIC.value)
    return DeploymentProfile(resolved)


def normalize_restart_sync_mode(value: Optional[str], profile: DeploymentProfile) -> RestartSyncMode:
    if profile == DeploymentProfile.ULTIMATE:
        return RestartSyncMode.CLUSTER
    if not value:
        if profile == DeploymentProfile.ADVANCED:
            return RestartSyncMode.REDIS_PUBSUB
        return RestartSyncMode.LOCAL
    raw = str(value).strip().lower().replace("-", "_")
    for mode in RestartSyncMode:
        if mode.value == raw:
            return mode
    if raw in ("redis", "pubsub"):
        return RestartSyncMode.REDIS_PUBSUB
    if raw in ("external", "process_manager", "melodi_supervisor"):
        return RestartSyncMode.SUPERVISOR
    return RestartSyncMode.LOCAL


@dataclass
class CheckResult:
    code: str
    label: str
    passed: bool
    severity: str = "error"  # "error" | "warning" | "info"
    current_value: str = ""
    required_value: str = ""
    remediation_route: str = ""
    details: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "label": self.label,
            "passed": self.passed,
            "severity": self.severity,
            "current_value": self.current_value,
            "required_value": self.required_value,
            "remediation_route": self.remediation_route,
            "details": self.details,
        }


@dataclass
class ProfileValidationReport:
    profile: str
    is_valid: bool
    checks: List[CheckResult] = field(default_factory=list)
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def errors(self) -> List[CheckResult]:
        return [c for c in self.checks if not c.passed and c.severity == "error"]

    @property
    def warnings(self) -> List[CheckResult]:
        return [c for c in self.checks if not c.passed and c.severity == "warning"]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile": self.profile,
            "is_valid": self.is_valid,
            "checked_at": self.checked_at,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": [c.to_dict() for c in self.errors],
            "warnings": [c.to_dict() for c in self.warnings],
            "checks": [c.to_dict() for c in self.checks],
        }

    def format_text(self) -> str:
        lines = [f"[MELODI] Validation du profil de déploiement '{self.profile}' : {'VALIDE' if self.is_valid else 'NON CONFORME'}"]
        for c in self.checks:
            status = "OK" if c.passed else c.severity.upper()
            detail = f" — {c.details}" if c.details else ""
            lines.append(f"  - [{status}] {c.label} (actuel: {c.current_value} | requis: {c.required_value}){detail}")
        return "\n".join(lines)


class DeploymentProfileManager:
    """
    Évalue et fait respecter les exigences minimales des 4 profils de déploiement MELODI :
    basic, basic_plus, advanced, ultimate.
    """

    LOCAL_CACHE_BACKENDS = {"", "memory", "local_memory", "file", "local_file"}
    LOCAL_STORAGE_BACKENDS = {"", "local"}
    INTERNAL_TASK_BACKENDS = {"", "internal"}

    @staticmethod
    def get_specs() -> List[Dict[str, Any]]:
        return sorted(PROFILE_SPECS.values(), key=lambda x: x["order"])

    @staticmethod
    def get_spec(profile: DeploymentProfile | str) -> Dict[str, Any]:
        p = normalize_profile(profile.value if isinstance(profile, DeploymentProfile) else profile)
        return PROFILE_SPECS[p.value]

    @staticmethod
    async def _ping_redis_async(host: str, port: int, password: Optional[str], db: int) -> tuple[bool, str]:
        try:
            import redis.asyncio as aioredis
        except Exception as exc:
            return False, f"Client redis.asyncio indisponible: {exc}"

        client = None
        try:
            client = aioredis.Redis(
                host=host or "localhost",
                port=int(port or 6379),
                password=password or None,
                db=int(db or 0),
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
            pong = await client.ping()
            return bool(pong), "Connexion Redis opérationnelle (PONG)."
        except Exception as exc:
            return False, f"Échec de connexion Redis ({host}:{port}/{db}) : {exc}"
        finally:
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass

    @classmethod
    async def _collect_effective_state(
        cls,
        app: Optional[Application],
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        cfg = getattr(app, "config", None) if app is not None else None
        running_cfg = getattr(app, "running_config", None) if app is not None else None
        db_settings: Dict[str, Any] = {}

        if app is not None and getattr(app, "db", None) is not None and getattr(app.db, "engine", None) is not None:
            try:
                from base.repositories.setting_repository import SettingRepository
                base_mod = getattr(getattr(app, "module_manager", None), "modules", {}).get("base")
                repo = SettingRepository(base_mod or app)
                db_settings = await repo.get_all_settings() or {}
            except Exception:
                db_settings = {}

        ov = overrides or {}

        def _pick(key: str, *fallbacks: Any, default: Any = "") -> Any:
            if key in ov and ov[key] is not None:
                return ov[key]
            for fb in fallbacks:
                if fb is not None and str(fb).strip() != "":
                    return fb
            return default

        # Workers
        raw_workers = _pick(
            "num_workers",
            os.environ.get("MELODI_WORKERS"),
            db_settings.get("num_workers"),
            (running_cfg or {}).get("workers") if isinstance(running_cfg, dict) else None,
            default=1,
        )
        try:
            num_workers = max(1, int(str(raw_workers).strip()))
        except (ValueError, TypeError):
            num_workers = 1

        # Database provider
        server_mode = str(getattr(cfg, "SERVER_MODE", "central") or "central").strip().lower()
        db_provider = str(
            _pick(
                "db_provider",
                "sqlite" if server_mode == "local" else None,
                getattr(cfg, "DB_PROVIDER", None),
                default="postgresql",
            )
        ).strip().lower()

        # Cache backend
        cache_backend = str(
            _pick(
                "mode_cache",
                ov.get("cache_backend"),
                db_settings.get("active_cache_backend"),
                db_settings.get("mode_cache"),
                db_settings.get("cache_backend"),
                getattr(cfg, "MODE_CACHE", None),
                default="local_memory",
            )
        ).strip().lower()

        redis_host = str(
            _pick("redis_host", os.environ.get("MELODI_REDIS_HOST"), db_settings.get("redis_host"), getattr(cfg, "REDIS_HOST", None), default="localhost")
        ).strip()
        redis_port_raw = _pick("redis_port", os.environ.get("MELODI_REDIS_PORT"), db_settings.get("redis_port"), getattr(cfg, "REDIS_PORT", None), default="6379")
        try:
            redis_port = int(str(redis_port_raw).strip())
        except (ValueError, TypeError):
            redis_port = 6379
        redis_password = str(
            _pick("redis_password", os.environ.get("MELODI_REDIS_PASSWORD"), db_settings.get("redis_password"), getattr(cfg, "REDIS_PASSWORD", None), default="")
        ).strip()
        redis_db_raw = _pick("redis_db", os.environ.get("MELODI_REDIS_DB"), db_settings.get("redis_db"), getattr(cfg, "REDIS_DB", None), default="0")
        try:
            redis_db = int(str(redis_db_raw).strip())
        except (ValueError, TypeError):
            redis_db = 0

        # Storage backend (agnostic: any non-local storage backend or custom storage module)
        storage_backend = str(
            _pick(
                "mode_storage",
                ov.get("active_storage_backend"),
                db_settings.get("active_storage_backend"),
                db_settings.get("mode_storage"),
                getattr(cfg, "TYPE_STORAGE", None),
                default="local",
            )
        ).strip().lower()

        # Secrets from ENV
        secret_from_env = bool(
            ov.get("secret_key_from_env")
            if "secret_key_from_env" in ov
            else (bool(os.environ.get("MELODI_SECRET_KEY", "").strip()) or bool(getattr(cfg, "SECRET_KEY_FROM_ENV", False)))
        )
        jwt_secret_from_env = bool(
            ov.get("jwt_secret_key_from_env")
            if "jwt_secret_key_from_env" in ov
            else (bool(os.environ.get("MELODI_JWT_SECRET_KEY", "").strip()) or bool(getattr(cfg, "JWT_SECRET_KEY_FROM_ENV", False)))
        )

        # Task backend
        task_backend = str(
            _pick(
                "task_backend",
                ov.get("tasks_backend"),
                ov.get("active_task_backend"),
                db_settings.get("active_task_backend"),
                db_settings.get("task_backend"),
                db_settings.get("tasks_backend"),
                getattr(cfg, "TASK_BACKEND", None),
                default="internal",
            )
        ).strip().lower()

        # Process manager / Supervisor
        pm_backend = str(
            _pick(
                "active_process_manager_backend",
                ov.get("process_manager_mode"),
                db_settings.get("active_process_manager_backend"),
                db_settings.get("process_manager_mode"),
                getattr(cfg, "PROCESS_MANAGER_MODE", None),
                default="native",
            )
        ).strip().lower()

        # Restart sync mode
        restart_sync_raw = _pick(
            "restart_sync_mode",
            os.environ.get("MELODI_RESTART_SYNC_MODE"),
            db_settings.get("restart_sync_mode"),
            getattr(cfg, "RESTART_SYNC_MODE", None),
            default="",
        )

        # Active profile
        current_profile = normalize_profile(
            _pick(
                "deployment_profile",
                os.environ.get("MELODI_DEPLOYMENT_PROFILE"),
                db_settings.get("deployment_profile"),
                getattr(cfg, "DEPLOYMENT_PROFILE", None),
                default="basic",
            )
        )

        return {
            "deployment_profile": current_profile,
            "num_workers": num_workers,
            "db_provider": db_provider,
            "cache_backend": cache_backend,
            "redis_host": redis_host,
            "redis_port": redis_port,
            "redis_password": redis_password,
            "redis_db": redis_db,
            "storage_backend": storage_backend,
            "secret_from_env": secret_from_env,
            "jwt_secret_from_env": jwt_secret_from_env,
            "task_backend": task_backend,
            "pm_backend": pm_backend,
            "restart_sync_raw": restart_sync_raw,
        }

    @classmethod
    async def validate(
        cls,
        app: Optional[Application],
        target_profile: Optional[DeploymentProfile | str] = None,
        overrides: Optional[Dict[str, Any]] = None,
        check_live: bool = True,
    ) -> ProfileValidationReport:
        state = await cls._collect_effective_state(app, overrides=overrides)
        profile = normalize_profile(
            target_profile.value if isinstance(target_profile, DeploymentProfile) else (target_profile or state["deployment_profile"].value)
        )
        spec = cls.get_spec(profile)
        checks: List[CheckResult] = []

        # 1. Nombre d'instances / workers
        min_workers = spec["min_workers"]
        workers_ok = state["num_workers"] >= min_workers
        checks.append(
            CheckResult(
                code="workers_count",
                label="Nombre d'instances / workers",
                passed=workers_ok,
                severity="error",
                current_value=str(state["num_workers"]),
                required_value=f">= {min_workers}",
                remediation_route="#/services",
                details="" if workers_ok else f"Le mode '{spec['name']}' requiert au moins {min_workers} workers/instances.",
            )
        )

        # 2. Base de données
        if spec["requires_postgres"]:
            db_ok = state["db_provider"] in ("postgresql", "postgres")
            checks.append(
                CheckResult(
                    code="database_provider",
                    label="Base de données partagée (PostgreSQL)",
                    passed=db_ok,
                    severity="error",
                    current_value=state["db_provider"],
                    required_value="postgresql",
                    remediation_route="#/general",
                    details="" if db_ok else "SQLite ne supporte pas le multi-instances ; PostgreSQL est obligatoire.",
                )
            )
        else:
            checks.append(
                CheckResult(
                    code="database_provider",
                    label="Base de données",
                    passed=True,
                    severity="info",
                    current_value=state["db_provider"],
                    required_value="sqlite ou postgresql",
                )
            )

        # 3. Cache distribué
        redis_live_ok: Optional[bool] = None
        redis_live_msg: str = ""
        is_local_cache = state["cache_backend"] in cls.LOCAL_CACHE_BACKENDS
        if spec["requires_distributed_cache"]:
            cache_ok = not is_local_cache
            cache_details = ""
            if not cache_ok:
                cache_details = "Le cache local (mémoire/fichier) ne se partage pas entre instances. Configurez Redis ou un module de cache distribué."
            elif check_live and state["cache_backend"] == "redis":
                redis_live_ok, redis_live_msg = await cls._ping_redis_async(
                    state["redis_host"], state["redis_port"], state["redis_password"], state["redis_db"]
                )
                cache_ok = redis_live_ok
                cache_details = redis_live_msg
            checks.append(
                CheckResult(
                    code="distributed_cache",
                    label="Cache distribué (Redis ou module externe)",
                    passed=cache_ok,
                    severity="error",
                    current_value=state["cache_backend"] or "local_memory",
                    required_value="redis (ou module distribué)",
                    remediation_route="#/cache",
                    details=cache_details,
                )
            )
        else:
            checks.append(
                CheckResult(
                    code="distributed_cache",
                    label="Système de cache",
                    passed=True,
                    severity="info",
                    current_value=state["cache_backend"] or "local_memory",
                    required_value="libre (local autorisé)",
                )
            )

        # 4. Stockage fichiers (agnostique : aucun code S3/GCS dans base, tout backend non-local est accepté)
        is_local_storage = state["storage_backend"] in cls.LOCAL_STORAGE_BACKENDS
        if not spec["allows_local_storage"]:
            storage_ok = not is_local_storage
            storage_details = ""
            if not storage_ok:
                storage_details = (
                    "Le stockage local est interdit en multi-nœuds. Activez un module de stockage externe "
                    "(objet / distant) enregistré dans le registre de stockage."
                )
            checks.append(
                CheckResult(
                    code="remote_storage",
                    label="Stockage partagé / distant (hors disque local)",
                    passed=storage_ok,
                    severity="error",
                    current_value=state["storage_backend"] or "local",
                    required_value="module de stockage externe (non local)",
                    remediation_route="#/services",
                    details=storage_details,
                )
            )
        else:
            checks.append(
                CheckResult(
                    code="remote_storage",
                    label="Stockage fichiers",
                    passed=True,
                    severity="info",
                    current_value=state["storage_backend"] or "local",
                    required_value="local ou distant",
                )
            )

        # 5. Secrets via variables d'environnement
        both_env = state["secret_from_env"] and state["jwt_secret_from_env"]
        if spec["requires_env_secrets"]:
            missing_vars = []
            if not state["secret_from_env"]:
                missing_vars.append("MELODI_SECRET_KEY")
            if not state["jwt_secret_from_env"]:
                missing_vars.append("MELODI_JWT_SECRET_KEY")
            checks.append(
                CheckResult(
                    code="env_secrets",
                    label="Clés secrètes via variables d'environnement",
                    passed=both_env,
                    severity="error",
                    current_value="ENV" if both_env else f"Manquant: {', '.join(missing_vars)}",
                    required_value="MELODI_SECRET_KEY + MELODI_JWT_SECRET_KEY",
                    remediation_route="#/deployment",
                    details="" if both_env else "Les nœuds doivent partager les mêmes secrets via l'environnement (aucune génération locale).",
                )
            )
        elif profile == DeploymentProfile.BASIC_PLUS and not both_env:
            checks.append(
                CheckResult(
                    code="env_secrets",
                    label="Clés secrètes partagées",
                    passed=False,
                    severity="warning",
                    current_value="fichier local",
                    required_value="ENV recommandé",
                    remediation_route="#/deployment",
                    details="Définir MELODI_SECRET_KEY et MELODI_JWT_SECRET_KEY en ENV est recommandé dès Basique Plus.",
                )
            )

        # 6. Synchronisation des redémarrages (Avancé) ou Orchestrateur (Ultime)
        restart_mode = normalize_restart_sync_mode(state["restart_sync_raw"], profile)
        if spec["requires_restart_sync"]:
            if restart_mode == RestartSyncMode.SUPERVISOR:
                sup_ok = state["pm_backend"] not in ("", "native")
                checks.append(
                    CheckResult(
                        code="restart_sync",
                        label="Synchronisation des redémarrages (Superviseur externe)",
                        passed=sup_ok,
                        severity="error",
                        current_value=f"supervisor ({state['pm_backend']})",
                        required_value="superviseur externe actif (ex. melodi_supervisor)",
                        remediation_route="#/services",
                        details="" if sup_ok else "Aucun superviseur externe actif dans ProcessManagerServiceRegistry. Activez un module superviseur ou basculez sur 'redis_pubsub'.",
                    )
                )
            elif restart_mode == RestartSyncMode.REDIS_PUBSUB:
                if redis_live_ok is None and check_live:
                    redis_live_ok, redis_live_msg = await cls._ping_redis_async(
                        state["redis_host"], state["redis_port"], state["redis_password"], state["redis_db"]
                    )
                pubsub_ok = (redis_live_ok is not False) if check_live else True
                checks.append(
                    CheckResult(
                        code="restart_sync",
                        label="Synchronisation des redémarrages (Redis Pub/Sub natif)",
                        passed=pubsub_ok,
                        severity="error",
                        current_value="redis_pubsub",
                        required_value="Redis joignable (ou superviseur externe)",
                        remediation_route="#/cache",
                        details=redis_live_msg if not pubsub_ok else "Coordination distribuée des redémarrages via canal Redis Pub/Sub.",
                    )
                )
            else:
                checks.append(
                    CheckResult(
                        code="restart_sync",
                        label="Synchronisation des redémarrages multi-nœuds",
                        passed=False,
                        severity="error",
                        current_value=restart_mode.value,
                        required_value="supervisor ou redis_pubsub",
                        remediation_route="#/deployment",
                        details="En mode Avancé, sélectionnez 'Superviseur externe' ou 'Redis Pub/Sub natif' pour synchroniser les redémarrages.",
                    )
                )
        elif profile == DeploymentProfile.ULTIMATE:
            checks.append(
                CheckResult(
                    code="restart_sync",
                    label="Orchestration des redémarrages (Cluster)",
                    passed=True,
                    severity="info",
                    current_value="cluster",
                    required_value="cluster (Kubernetes / Swarm / Nomad)",
                    details="Les redémarrages sont délégués à l'orchestrateur ; le flag disque local .restart_requested est désactivé.",
                )
            )

        # 7. Tâches asynchrones / Workers dédiés
        is_internal_tasks = state["task_backend"] in cls.INTERNAL_TASK_BACKENDS
        if spec["requires_external_tasks"]:
            tasks_ok = not is_internal_tasks
            checks.append(
                CheckResult(
                    code="external_tasks",
                    label="Workers asynchrones dédiés (broker externe)",
                    passed=tasks_ok,
                    severity="error",
                    current_value=state["task_backend"] or "internal",
                    required_value="taskiq (ou module broker externe)",
                    remediation_route="#/tasks",
                    details="" if tasks_ok else "En mode Ultime (Cluster), le backend 'internal' in-process est interdit. Utilisez des workers dédiés (ex. Taskiq).",
                )
            )
        elif profile == DeploymentProfile.ADVANCED and is_internal_tasks:
            checks.append(
                CheckResult(
                    code="external_tasks",
                    label="Workers asynchrones dédiés",
                    passed=False,
                    severity="warning",
                    current_value=state["task_backend"] or "internal",
                    required_value="taskiq recommandé",
                    remediation_route="#/tasks",
                    details="En mode Avancé, déporter les tâches lourdes vers des workers dédiés (Taskiq) est fortement recommandé.",
                )
            )

        # 8. Runtime immuable (Ultime)
        if spec["immutable_runtime"]:
            checks.append(
                CheckResult(
                    code="immutable_runtime",
                    label="Mode runtime immuable (images conteneurs)",
                    passed=True,
                    severity="info",
                    current_value="activé",
                    required_value="activé",
                    details="Installation ZIP de modules et pip install à chaud automatiquement verrouillés.",
                )
            )

        has_errors = any((not c.passed and c.severity == "error") for c in checks)
        return ProfileValidationReport(
            profile=profile.value,
            is_valid=not has_errors,
            checks=checks,
        )

    @classmethod
    async def validate_setting_change(
        cls,
        app: Optional[Application],
        overrides: Dict[str, Any],
        check_live: bool = False,
    ) -> ProfileValidationReport:
        """
        Vérifie qu'une modification de paramètre (cache, stockage, workers, tâches...)
        ne viole pas les exigences minimales du profil de déploiement actuellement actif.
        """
        return await cls.validate(app, target_profile=None, overrides=overrides, check_live=check_live)
