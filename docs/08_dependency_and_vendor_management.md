# 08. Central Vendor and Dependency Management

## Overview

MELODI features a centralized, hybrid dependency management architecture implemented by `CentralVendorManager` (`core/module/vendor_manager.py`). This system allows business modules to declare third-party Python requirements without polluting the host environment, breaking the core framework, or succumbing to "dependency hell" when two modules require conflicting library versions.

---

## 1. Specification in `infos.json`

Modules declare their third-party Python packages using the `"depends_python"` list in `infos.json`:

```json
{
  "name": "melodi_barcode",
  "version": "1.0.0",
  "title": "Module Codes-Barres & Étiquettes",
  "depends": ["base"],
  "depends_python": [
    "pillow<11.0.0",
    "qrcode>=7.4.2"
  ]
}
```

Every requirement string must follow the standard PEP-508 specification (e.g. `package>=1.0.0,<2.0.0`).

---

## 2. Directory Architecture (`/vendor/`)

All third-party libraries installed by modules reside in the project-level `/vendor/` directory, which is **strictly ignored by Git**:

```text
/vendor/
├── manifest.json              # Registry tracking all shared packages and isolated overrides
├── fpdf2/                     # Shared library (used by melodi_pdf)
├── PIL/                       # Shared transitive library (Pillow 13.0.0 used by fpdf2)
├── fonttools/                 # Shared transitive library (used by fpdf2)
└── isolated/
    └── melodi_barcode/        # Private isolated environment for conflicting packages
        ├── PIL/               # Isolated Pillow 10.4.0 for melodi_barcode
        └── pillow.libs/       # Shared C-extensions and binaries
```

---

## 3. Resolution Strategy: Hybrid Shared by Default, Isolated on Conflict

When a module is activated or its dependencies are resolved:

```text
                  Module declares Python dependency (e.g. pillow<11.0.0)
                                      │
                                      ▼
               Is package already present in /vendor/ or host environment?
                                      │
                     ┌────────────────┴────────────────┐
                     ▼                                 ▼
                    NO                                YES
                     │                                 │
                     ▼                                 ▼
            Install into /vendor/             Is installed version
             (Shared Pool by default)          compatible with specifier?
                                                       │
                                      ┌────────────────┴────────────────┐
                                      ▼                                 ▼
                                     YES                               NO (CONFLICT)
                                      │                                 │
                                      ▼                                 ▼
                             Reuse Shared Copy             Isolate into Private Folder
                             (Register as consumer)        (/vendor/isolated/<module>/)
```

1. **Shared Pool (`/vendor/`)**: If the package is not yet installed, or if the requested version specification is compatible with the already installed version, it is placed in `/vendor/`. All modules requiring that package share the single copy.
2. **Conflict Isolation (`/vendor/isolated/<module>/`)**: If a module requests a version conflicting with the version already present in `/vendor/` or the virtualenv (for example, `pillow<11.0.0` when `pillow 13.0.0` is already shared), the package is installed into `/vendor/isolated/<module_name>/`.
3. **No Global Pollution**: The host virtual environment (`site-packages`) remains untouched and pristine.

---

## 4. Transitive Dependency Graph & Metadata Parsing

Modern Python packages depend on sub-dependencies (e.g. `fpdf2` depends on `fonttools` and `pillow`). 

### The Problem of Transitive Orphan Mislabeling
In simple package managers, sub-dependencies installed automatically by `pip` are not listed in `manifest.json`. Consequently, garbage collectors or UI dashboards might mislabel `fonttools` or `pillow` as "orphaned" (unused), leading to accidental deletion and runtime crashes.

### MELODI's Solution: PEP-566 Metadata Inspection
`CentralVendorManager` automatically scans all `*.dist-info/METADATA` directories inside `/vendor/` and parses their `Requires-Dist` entries:

```python
# Extract dependencies from METADATA
req = Requirement(req_str)
if not req.marker or req.marker.evaluate():
    direct_graph[dist_name].add(clean_name)
    reverse_graph[clean_name].add(dist_name)
```

1. **Dependency Graph Construction**: Builds both direct (`package -> required sub-packages`) and reverse (`sub-package -> dependent parent packages`) graphs.
2. **Transitive Consumer Resolution**: `CentralVendorManager.get_modules_using_package(pkg)` traverses the reverse graph recursively:
   - If `melodi_pdf` uses `fpdf2`, and `fpdf2` requires `pillow`, then `pillow` is automatically marked as `used_by: ["melodi_pdf"]` with `is_transitive: True`.
3. **Accurate Orphan Detection**: A package is only considered an orphan if **neither** a module directly declares it **nor** any installed shared package requires it.

---

## 5. Dual-Version Runtime Execution (`ScopedVendorImporter`)

Python's standard import machinery caches loaded modules inside `sys.modules`. Once `import PIL` loads Pillow `13.0.0`, all subsequent `import PIL` calls anywhere in the Python process return the cached `13.0.0` instance. Standard `sys.meta_path` hooks cannot bypass this cache because Python checks `sys.modules` *before* invoking `sys.meta_path`.

To solve this, MELODI implements `ScopedVendorImporter`:

### How It Works
1. **Dynamic Call Stack Detection**: Whenever an `import` statement is executed, `ScopedVendorImporter` inspects the calling frame stack (`sys._getframe(2)`).
2. **Context Matching**: If the caller originates from `modules/<module_name>/` or `vendor/isolated/<module_name>/`, and that module has isolated dependencies registered in `manifest["isolated"]`:
   - It saves any existing shared module references in `sys.modules`.
   - It inserts the module's private isolated directory at index `0` of `sys.path`.
   - It injects any previously cached isolated instances for that module.
   - It performs the import using Python's standard loader.
   - It restores the original shared modules into `sys.modules` and cleans up `sys.path`.
3. **Infinite Recursion Prevention**: Path checks avoid internal `pathlib` re-entries by utilizing low-level string and `os.path` operations, guarded by re-entrancy flags (`self._in_scoped_import`).

### Tested and Verified Live: `melodi_pdf` vs `melodi_barcode`
In our test verification, the same Python process simultaneously runs:
- **`melodi_pdf` & Global Scope**:
  - `PIL.__version__`: **`13.0.0`**
  - Path: `/vendor/PIL/__init__.py`
- **`melodi_barcode`**:
  - `PIL.__version__`: **`10.4.0`**
  - Path: `/vendor/isolated/melodi_barcode/PIL/__init__.py`

Both modules execute concurrently without collision, performance degradation, or state corruption.

---

## 6. Portability, Containers & OS Compatibility

### Docker Containers
- **Stateless Image Footprint**: Docker images only need to bundle the minimal core runtime (`core/` and `base/`). 
- **Dynamic Module Volumes**: Business modules and their `/vendor/` dependencies can be mounted as volumes or installed at container startup without rebuilding Docker images.
- **Resource Efficiency**: Multiple modules requiring `httpx`, `requests`, or `pydantic` share one physical folder on disk, keeping container memory usage low.

### Cross-Platform Support (Linux, macOS, Windows)
`CentralVendorManager` handles platform variations:
- Normalized path comparisons using `os.path.normpath` and `os.sep`.
- Pip wheel compatibility: binary packages with C-extensions (like Pillow) are resolved via pre-compiled `manylinux` or Windows wheels without requiring local C compilers.

---

## 7. Lifecycle and Management CLI

Central vendor dependencies can be inspected, installed, or cleaned via the CLI helper:

```bash
# Check vendor status, shared packages, transitive dependencies, and isolated modules
python scripts/install_module_dependencies.py --status

# Resolve and install dependencies for a specific module
python scripts/install_module_dependencies.py --module melodi_barcode

# Clean orphaned packages no longer referenced directly or transitively
python scripts/install_module_dependencies.py --clean
```

---

## 8. REST API & Admin Supervision

The `base` module provides administrative endpoints to supervise the vendor state:

- **`GET /api/base/modules/vendor/status`**: Returns the complete dependency matrix, including:
  - `shared_packages`: version, required-by packages, consumers, transitive flag.
  - `isolated_modules`: mapping of modules with their isolated library versions.
  - `orphans`: list of packages safe to uninstall.
- **`POST /api/base/modules/vendor/clean-orphans`**: Triggers atomic deletion of unreferenced packages.
- **`POST /api/base/modules/vendor/uninstall`**: Uninstalls a specific package with safety checks preventing removal of packages required by active modules or parent packages.
