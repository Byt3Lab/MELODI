# 08. Central Vendor and Dependency Management

## Overview

MELODI features a centralized, hybrid dependency management architecture implemented by `CentralVendorManager` (`core/module/vendor_manager.py`). This system allows business modules to declare third-party Python requirements without polluting the root host environment or causing dependency hell when two modules require different package versions.

## 1. Specification in `infos.json`

Modules declare their third-party Python packages using the `"depends_python"` list in `infos.json`:

```json
{
  "name": "melodi_payment",
  "version": "1.0.0",
  "title": "Module Paiement",
  "depends": ["base", "melodi_currency"],
  "depends_python": [
    "stripe>=10.0.0,<11.0.0",
    "httpx>=0.25.0"
  ]
}
```

## 2. Directory Architecture (`/vendor/`)

All third-party libraries installed by modules reside in the project-level `/vendor/` directory, which is **strictly ignored by Git**:

```text
/vendor/
├── manifest.json              # Registry tracking all installed packages and module mappings
├── stripe/                    # Shared library folder (deduped across modules)
├── httpx/                     # Shared library folder
└── isolated/
    └── melodi_payment/        # Isolated packages in case of version conflicts
        └── stripe/            # Isolated package for melodi_payment
```

## 3. Resolution Strategy: Shared by Default, Isolated on Conflict

When a module is installed or dependencies are resolved:
1. **Shared Pool (`/vendor/`)**: If the package is not yet installed, or if the requested version specification is compatible with the already installed version, it is placed in `/vendor/`. All modules requiring that package share the single copy.
2. **Conflict Isolation (`/vendor/isolated/<module>/`)**: If a module requests a version conflicting with the version already present in `/vendor/`, the conflicting package is installed exclusively into `/vendor/isolated/<module>/`.

## 4. Scoped Dynamic Import Hook (`ScopedVendorImporter`)

Python standard imports resolve packages based on `sys.path`. To support different versions of the same package for different modules simultaneously, MELODI registers a custom PEP-302 `MetaPathFinder` hook (`ScopedVendorImporter`) at the head of `sys.meta_path`.

When Python encounters an `import stripe` statement:
1. `ScopedVendorImporter` inspects the calling frame stack (`inspect.stack()`) to determine which module is making the call.
2. If the calling module has an entry in the isolation map (`manifest["isolated"]`), the importer loads the package specification directly from `/vendor/isolated/<module_name>/`.
3. If no isolation exists for the calling module, the standard `/vendor/` shared directory or the environment's `site-packages` is used.

## 5. Lifecycle and Management CLI

Central vendor dependencies can be inspected, installed, or cleaned via the management script:

```bash
# Check vendor status, shared packages, and isolated modules
python scripts/install_module_dependencies.py --status

# Resolve and install dependencies for a specific module
python scripts/install_module_dependencies.py --module melodi_ws

# Clean orphaned packages no longer referenced by any installed module
python scripts/install_module_dependencies.py --clean
```

## 6. Zero Retro-Compatibility & Best Practices

- All third-party requirements must be valid PEP-508 requirement strings.
- Never write hardcoded paths or manually modify `/vendor/manifest.json`.
- The `/vendor/` folder is transient and will be populated dynamically in development and production environments.
