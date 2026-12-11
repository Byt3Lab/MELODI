#!/usr/bin/env python3
"""
MELODI ERP — Runner de Plan de Test Complet & Interactif
Usage :
  python3 run.py --s test_suite
  python3 run.py --s test_suite --all
  python3 run.py --s test_suite --suite profiles,api,regression,frontend
  python3 run.py --s test_suite --suite live,load --url http://127.0.0.1:3000 --requests 200 --concurrency 20
"""
from __future__ import annotations

import argparse
import asyncio
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "storage" / "test_reports"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.test_report_generator import write_reports


REGRESSION_TEST_FILES = [
    "tests/test_base_modules_spa.py",
    "tests/test_base_settings_spa.py",
    "tests/test_cache.py",
    "tests/test_config_utils.py",
    "tests/test_jwt_auth.py",
    "tests/test_routing.py",
    "tests/test_restart_messages.py",
    "tests/test_hot_reload_and_supervisor.py",
    "tests/test_virtual_fk.py",
]


def _run_subprocess(cmd: List[str], timeout: int = 180) -> tuple[int, str, float]:
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, time.perf_counter() - start
    except subprocess.TimeoutExpired as exc:
        return 124, f"TIMEOUT après {timeout}s:\n{exc.stdout or ''}", time.perf_counter() - start
    except Exception as exc:
        return 1, f"Erreur d'exécution: {exc}", time.perf_counter() - start


def run_profiles_suite() -> Dict[str, Any]:
    print("\n▶ [1] Exécution des tests Profils de Déploiement (4 niveaux)...")
    code, out, dur = _run_subprocess([sys.executable, "-m", "unittest", "tests/test_deployment_profiles.py", "-v"])
    status = "PASS" if code == 0 else "FAIL"
    print(f"  -> {status} ({dur:.2f}s)")
    return {
        "id": "profiles",
        "name": "Profils de Déploiement & Garde-fous (4 niveaux)",
        "status": status,
        "duration_s": dur,
        "summary": "Validation matrice basic/basic_plus/advanced/ultimate, boot gate, Redis Pub/Sub, create_all, JWT, probes.",
        "output": out,
    }


def run_api_suite() -> Dict[str, Any]:
    print("\n▶ [2] Exécution des tests Intégration API & Parité SPA/i18n...")
    code, out, dur = _run_subprocess([sys.executable, "-m", "unittest", "tests/test_deployment_api_integration.py", "-v"])
    status = "PASS" if code == 0 else "FAIL"
    print(f"  -> {status} ({dur:.2f}s)")
    return {
        "id": "api",
        "name": "Intégration API Déploiement (200/422/409) & Parité SPA/i18n",
        "status": status,
        "duration_s": dur,
        "summary": "Endpoints /api/base/settings/deployment-profile*, garde-fous save_settings/workers, clear_cache, FR/EN i18n.",
        "output": out,
    }


def run_regression_suite() -> Dict[str, Any]:
    print("\n▶ [3] Exécution de la suite de non-régression Core & Base...")
    existing = [f for f in REGRESSION_TEST_FILES if (PROJECT_ROOT / f).is_file()]
    cmd = [sys.executable, "-m", "unittest", *existing, "-v"]
    code, out, dur = _run_subprocess(cmd, timeout=240)
    status = "PASS" if code == 0 else "FAIL"
    print(f"  -> {status} ({len(existing)} fichiers, {dur:.2f}s)")
    return {
        "id": "regression",
        "name": "Non-régression Core & Base",
        "status": status,
        "duration_s": dur,
        "summary": f"{len(existing)} fichiers de tests core/base exécutés.",
        "output": out,
    }


def run_frontend_suite() -> Dict[str, Any]:
    print("\n▶ [4] Vérification TypeScript & Compilation SCSS (npm run build:check)...")
    code, out, dur = _run_subprocess(["npm", "run", "build:check"], timeout=180)
    status = "PASS" if code == 0 else "FAIL"
    print(f"  -> {status} ({dur:.2f}s)")
    return {
        "id": "frontend",
        "name": "Build & Vérification Frontend (TypeScript + SCSS)",
        "status": status,
        "duration_s": dur,
        "summary": "tsc --noEmit && build TS/SCSS co-localisé.",
        "output": out,
    }


async def _run_live_checks_async(base_url: str) -> Dict[str, Any]:
    import httpx

    base = base_url.rstrip("/")
    endpoints = [
        ("GET", f"{base}/healthz", {200}),
        ("GET", f"{base}/readyz", {200}),
        ("GET", f"{base}/api/base/ping", {200}),
    ]
    start = time.perf_counter()
    logs: List[str] = []
    all_ok = True

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            for method, url, expected in endpoints:
                t0 = time.perf_counter()
                try:
                    resp = await client.request(method, url)
                    ms = (time.perf_counter() - t0) * 1000
                    ok = resp.status_code in expected
                    if not ok:
                        all_ok = False
                    logs.append(f"[{'OK' if ok else 'FAIL'}] {method} {url} -> HTTP {resp.status_code} ({ms:.1f}ms) | {resp.text[:220]}")
                except Exception as exc:
                    all_ok = False
                    logs.append(f"[FAIL] {method} {url} -> Erreur connexion: {exc}")
    except Exception as exc:
        all_ok = False
        logs.append(f"[FAIL] Erreur client httpx: {exc}")

    dur = time.perf_counter() - start
    status = "PASS" if all_ok else "FAIL"
    return {
        "id": "live",
        "name": f"Tests Live Instance ({base})",
        "status": status,
        "duration_s": dur,
        "summary": f"Vérification /healthz, /readyz, /api/base/ping sur {base}.",
        "output": "\n".join(logs),
    }


def run_live_suite(base_url: str) -> Dict[str, Any]:
    print(f"\n▶ [5] Tests Live sur {base_url}...")
    res = asyncio.run(_run_live_checks_async(base_url))
    print(f"  -> {res['status']} ({res['duration_s']:.2f}s)")
    return res


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = max(0, min(len(sorted_vals) - 1, math.ceil((p / 100.0) * len(sorted_vals)) - 1))
    return sorted_vals[idx]


async def _run_load_benchmark_async(base_url: str, total_requests: int, concurrency: int) -> tuple[Dict[str, Any], Dict[str, Any]]:
    import httpx

    endpoint = f"{base_url.rstrip('/')}/healthz"
    sem = asyncio.Semaphore(max(1, concurrency))
    latencies_ms: List[float] = []
    errors = 0

    t_start = time.perf_counter()
    async with httpx.AsyncClient(timeout=10.0) as client:
        async def _one():
            nonlocal errors
            async with sem:
                t0 = time.perf_counter()
                try:
                    r = await client.get(endpoint)
                    if r.status_code >= 400:
                        errors += 1
                    latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                except Exception:
                    errors += 1

        await asyncio.gather(*[_one() for _ in range(max(1, total_requests))])

    elapsed = max(0.001, time.perf_counter() - t_start)
    latencies_ms.sort()
    rps = round(total_requests / elapsed, 2)
    err_pct = round((errors / max(1, total_requests)) * 100.0, 2)
    metrics = {
        "endpoint": endpoint,
        "total_requests": total_requests,
        "concurrency": concurrency,
        "elapsed_s": round(elapsed, 2),
        "rps": rps,
        "min_ms": round(latencies_ms[0], 2) if latencies_ms else 0.0,
        "p50_ms": round(_percentile(latencies_ms, 50), 2),
        "p95_ms": round(_percentile(latencies_ms, 95), 2),
        "p99_ms": round(_percentile(latencies_ms, 99), 2),
        "max_ms": round(latencies_ms[-1], 2) if latencies_ms else 0.0,
        "errors": errors,
        "error_rate_pct": err_pct,
    }
    status = "PASS" if err_pct < 1.0 else "FAIL"
    output = (
        f"Endpoint: {endpoint}\n"
        f"Requêtes: {total_requests} | Concurrence: {concurrency} | Durée: {metrics['elapsed_s']}s\n"
        f"RPS: {rps} req/s | Erreurs: {errors} ({err_pct}%)\n"
        f"Latences (ms): min={metrics['min_ms']} | P50={metrics['p50_ms']} | P95={metrics['p95_ms']} | P99={metrics['p99_ms']} | max={metrics['max_ms']}"
    )
    res = {
        "id": "load",
        "name": f"Benchmark Charge HTTP ({total_requests} reqs / c={concurrency})",
        "status": status,
        "duration_s": elapsed,
        "summary": f"{rps} req/s | P50={metrics['p50_ms']}ms | P95={metrics['p95_ms']}ms | Erreurs={err_pct}%",
        "output": output,
    }
    return res, metrics


def run_load_suite(base_url: str, total_requests: int, concurrency: int) -> tuple[Dict[str, Any], Dict[str, Any]]:
    print(f"\n▶ [6] Benchmark Charge HTTP sur {base_url} ({total_requests} reqs, concurrence={concurrency})...")
    res, metrics = asyncio.run(_run_load_benchmark_async(base_url, total_requests, concurrency))
    print(f"  -> {res['status']} | {res['summary']}")
    return res, metrics


def interactive_menu(default_url: str, default_requests: int, default_concurrency: int) -> int:
    session_results: List[Dict[str, Any]] = []
    session_load_metrics: Optional[Dict[str, Any]] = None
    target_url = default_url

    while True:
        print("\n" + "=" * 64)
        print(" MELODI ERP — PLAN DE TEST COMPLET & INTERACTIF")
        print("=" * 64)
        print(" [1] Profils de déploiement (4 niveaux, boot gate, Redis Pub/Sub)")
        print(" [2] Intégration API Déploiement (200/422/409) & Parité SPA/i18n")
        print(" [3] Non-régression Core & Base")
        print(" [4] Build & Validation Frontend (TypeScript + SCSS)")
        print(f" [5] Tests Live sur instance active ({target_url})")
        print(f" [6] Benchmark de charge HTTP ({default_requests} reqs / c={default_concurrency})")
        print(" [7] EXÉCUTER TOUT (offline: 1-4) + Générer les rapports HTML & MD")
        print(" [8] Générer les rapports HTML & MD de la session en cours")
        print(" [0] Quitter")
        print("-" * 64)

        try:
            choice = input("Votre choix [0-8] : ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nFin de session.")
            break

        if choice == "0":
            break
        elif choice == "1":
            session_results.append(run_profiles_suite())
        elif choice == "2":
            session_results.append(run_api_suite())
        elif choice == "3":
            session_results.append(run_regression_suite())
        elif choice == "4":
            session_results.append(run_frontend_suite())
        elif choice == "5":
            u = input(f"URL de l'instance [{target_url}] : ").strip()
            if u:
                target_url = u
            session_results.append(run_live_suite(target_url))
        elif choice == "6":
            u = input(f"URL de l'instance [{target_url}] : ").strip()
            if u:
                target_url = u
            r_in = input(f"Nombre de requêtes [{default_requests}] : ").strip()
            c_in = input(f"Concurrence [{default_concurrency}] : ").strip()
            reqs = int(r_in) if r_in.isdigit() else default_requests
            conc = int(c_in) if c_in.isdigit() else default_concurrency
            res, metrics = run_load_suite(target_url, reqs, conc)
            session_results.append(res)
            session_load_metrics = metrics
        elif choice == "7":
            session_results.extend([
                run_profiles_suite(),
                run_api_suite(),
                run_regression_suite(),
                run_frontend_suite(),
            ])
            paths = write_reports(session_results, REPORTS_DIR, target_url=target_url, load_metrics=session_load_metrics)
            print(f"\n✅ Rapport HTML interactif : {paths['html']}")
            print(f"✅ Rapport Markdown        : {paths['markdown']}")
        elif choice == "8":
            if not session_results:
                print("⚠️  Aucune suite exécutée dans cette session.")
            else:
                paths = write_reports(session_results, REPORTS_DIR, target_url=target_url, load_metrics=session_load_metrics)
                print(f"\n✅ Rapport HTML interactif : {paths['html']}")
                print(f"✅ Rapport Markdown        : {paths['markdown']}")
        else:
            print("❌ Choix invalide.")

    failed = any(r["status"] == "FAIL" for r in session_results)
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="MELODI ERP — Plan de Test Complet & Interactif")
    parser.add_argument("--all", action="store_true", help="Exécute toutes les suites offline (profiles, api, regression, frontend)")
    parser.add_argument("--suite", type=str, default="", help="Suites séparées par virgules: profiles,api,regression,frontend,live,load")
    parser.add_argument("--url", type=str, default="http://127.0.0.1:3000", help="URL de l'instance MELODI pour live/load")
    parser.add_argument("--requests", type=int, default=200, help="Nombre de requêtes pour le benchmark load")
    parser.add_argument("--concurrency", type=int, default=20, help="Concurrence pour le benchmark load")
    parser.add_argument("--no-report", action="store_true", help="Ne pas générer de rapport HTML/Markdown")
    args = parser.parse_args()

    if not args.all and not args.suite:
        return interactive_menu(args.url, args.requests, args.concurrency)

    selected = ["profiles", "api", "regression", "frontend"] if args.all else [s.strip().lower() for s in args.suite.split(",") if s.strip()]
    results: List[Dict[str, Any]] = []
    load_metrics: Optional[Dict[str, Any]] = None

    for s in selected:
        if s == "profiles":
            results.append(run_profiles_suite())
        elif s == "api":
            results.append(run_api_suite())
        elif s == "regression":
            results.append(run_regression_suite())
        elif s == "frontend":
            results.append(run_frontend_suite())
        elif s == "live":
            results.append(run_live_suite(args.url))
        elif s == "load":
            res, load_metrics = run_load_suite(args.url, args.requests, args.concurrency)
            results.append(res)
        else:
            print(f"⚠️  Suite inconnue ignorée: {s}")

    if results and not args.no_report:
        paths = write_reports(results, REPORTS_DIR, target_url=args.url, load_metrics=load_metrics)
        print(f"\n✅ Rapport HTML interactif : {paths['html']}")
        print(f"✅ Rapport Markdown        : {paths['markdown']}")

    failed = [r for r in results if r["status"] == "FAIL"]
    print(f"\nRésumé final : {len(results) - len(failed)}/{len(results)} suite(s) réussie(s).")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
