from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


MANUAL_CHECKLIST_ITEMS = [
    {
        "id": "ui_desktop_mobile",
        "title": "Affichage responsive de /admin/settings#/deployment (Mobile & Desktop)",
        "details": "Vérifier l'empilement vertical des 4 cartes de niveaux sur mobile et la grille 2×2 sur desktop.",
    },
    {
        "id": "ui_strict_button",
        "title": "Blocage strict du bouton d'application en cas de prérequis manquant",
        "details": "Cliquer sur 'Avancé' ou 'Ultime' sans module de stockage distant : le bouton Appliquer doit être désactivé et les boutons 'Configurer' doivent rediriger vers les bons onglets.",
    },
    {
        "id": "boot_prod_gate",
        "title": "Refus de démarrage en prod si profil non conforme",
        "details": "Lancer avec MELODI_ENV=prod MELODI_DEPLOYMENT_PROFILE=advanced sans stockage distant -> doit échouer proprement, puis démarrer avec MELODI_SKIP_PROFILE_CHECK=1.",
    },
    {
        "id": "live_probes",
        "title": "Validation des probes GET /healthz et GET /readyz",
        "details": "Vérifier HTTP 200 sur /healthz et /readyz (et HTTP 503 si la DB ou Redis est coupé).",
    },
    {
        "id": "redis_restart_sync",
        "title": "Synchronisation des redémarrages multi-nœuds (Avancé + Redis Pub/Sub)",
        "details": "Démarrer 2 nœuds en mode advanced/redis_pubsub, déclencher un restart sur le nœud A et vérifier la réception + rolling restart sur le nœud B.",
    },
]


def generate_markdown_report(results: List[Dict[str, Any]], meta: Dict[str, Any], output_path: Path) -> Path:
    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    skipped = sum(1 for r in results if r["status"] == "SKIP")
    total_duration = sum(float(r.get("duration_s", 0.0)) for r in results)

    lines = [
        "# Rapport de Tests Complet — MELODI ERP",
        "",
        f"- **Date** : `{meta.get('generated_at', '')}`",
        f"- **Résumé** : **{passed}/{total} réussis**, **{failed} échoués**, **{skipped} ignorés** ({total_duration:.2f}s)",
        f"- **URL cible (tests live/charge)** : `{meta.get('target_url', 'N/A')}`",
        "",
        "## Résultats par suite",
        "",
        "| Suite | Statut | Durée (s) | Résumé |",
        "|---|---|---:|---|",
    ]

    for r in results:
        lines.append(
            f"| {r['name']} (`{r['id']}`) | **{r['status']}** | {float(r.get('duration_s', 0.0)):.2f} | {r.get('summary', '')} |"
        )

    load_metrics = meta.get("load_metrics")
    if load_metrics:
        lines.extend([
            "",
            "## Métriques Benchmark Charge HTTP",
            "",
            f"- **Endpoint** : `{load_metrics.get('endpoint')}`",
            f"- **Requêtes / Concurrence** : `{load_metrics.get('total_requests')}` / `{load_metrics.get('concurrency')}`",
            f"- **Débit (RPS)** : `{load_metrics.get('rps')} req/s`",
            f"- **Latences** : P50=`{load_metrics.get('p50_ms')}ms`, P95=`{load_metrics.get('p95_ms')}ms`, P99=`{load_metrics.get('p99_ms')}ms`, Max=`{load_metrics.get('max_ms')}ms`",
            f"- **Taux d'erreur** : `{load_metrics.get('error_rate_pct')}%`",
        ])

    lines.extend([
        "",
        "## Checklist de validation manuelle",
        "",
    ])
    for item in MANUAL_CHECKLIST_ITEMS:
        lines.append(f"- [ ] **{item['title']}** — {item['details']}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def generate_html_report(results: List[Dict[str, Any]], meta: Dict[str, Any], output_path: Path) -> Path:
    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    skipped = sum(1 for r in results if r["status"] == "SKIP")
    total_duration = sum(float(r.get("duration_s", 0.0)) for r in results)
    load_metrics = meta.get("load_metrics")

    cards_html = []
    for r in results:
        st = r["status"]
        badge_cls = "badge-pass" if st == "PASS" else ("badge-fail" if st == "FAIL" else "badge-skip")
        output_escaped = html.escape(r.get("output") or "(Aucune sortie)")
        summary_escaped = html.escape(r.get("summary") or "")
        name_escaped = html.escape(r["name"])
        sid_escaped = html.escape(r["id"])
        dur = float(r.get("duration_s", 0.0))
        cards_html.append(f"""
        <div class="suite-card" data-status="{st}" data-search="{name_escaped.lower()} {sid_escaped.lower()} {summary_escaped.lower()}">
          <div class="suite-header">
            <div>
              <div class="suite-title">{name_escaped} <span class="suite-id">{sid_escaped}</span></div>
              <div class="suite-summary">{summary_escaped}</div>
            </div>
            <div class="suite-meta">
              <span class="duration">{dur:.2f}s</span>
              <span class="badge {badge_cls}">{st}</span>
            </div>
          </div>
          <details>
            <summary>Afficher les logs détaillés</summary>
            <pre class="log-box">{output_escaped}</pre>
          </details>
        </div>
        """)

    load_section = ""
    if load_metrics:
        load_section = f"""
        <section class="panel">
          <h2>Benchmark Charge HTTP</h2>
          <div class="kpi-grid">
            <div class="kpi"><div class="kpi-label">Débit</div><div class="kpi-value">{load_metrics.get('rps')} req/s</div></div>
            <div class="kpi"><div class="kpi-label">Latence P50</div><div class="kpi-value">{load_metrics.get('p50_ms')} ms</div></div>
            <div class="kpi"><div class="kpi-label">Latence P95</div><div class="kpi-value">{load_metrics.get('p95_ms')} ms</div></div>
            <div class="kpi"><div class="kpi-label">Latence P99</div><div class="kpi-value">{load_metrics.get('p99_ms')} ms</div></div>
            <div class="kpi"><div class="kpi-label">Taux d'erreur</div><div class="kpi-value">{load_metrics.get('error_rate_pct')}%</div></div>
          </div>
        </section>
        """

    checklist_html = "\n".join(
        f"""
        <label class="check-item">
          <input type="checkbox" data-check-id="{html.escape(item['id'])}" />
          <div>
            <div class="check-title">{html.escape(item['title'])}</div>
            <div class="check-desc">{html.escape(item['details'])}</div>
          </div>
        </label>
        """
        for item in MANUAL_CHECKLIST_ITEMS
    )

    page = f"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MELODI ERP — Rapport de Tests Interactif</title>
  <style>
    :root {{
      --bg: #f8fafc; --surface: #ffffff; --text: #0f172a; --muted: #64748b;
      --border: #e2e8f0; --primary: #4f46e5; --pass: #16a34a; --fail: #dc2626; --skip: #d97706;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 1.25rem; }}
    .container {{ max-width: 1100px; margin: 0 auto; }}
    header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 1rem; margin-bottom: 1.5rem; }}
    h1 {{ margin: 0; font-size: 1.5rem; }}
    h2 {{ margin: 0 0 1rem; font-size: 1.15rem; }}
    .muted {{ color: var(--muted); font-size: 0.9rem; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 0.75rem; margin-bottom: 1.5rem; }}
    .kpi {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 1rem; }}
    .kpi-label {{ font-size: 0.8rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-value {{ font-size: 1.4rem; font-weight: 700; margin-top: 0.25rem; }}
    .panel {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.25rem; margin-bottom: 1.25rem; }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; justify-content: space-between; margin-bottom: 1rem; }}
    .btn-group {{ display: flex; flex-wrap: wrap; gap: 0.4rem; }}
    button.filter-btn {{ border: 1px solid var(--border); background: var(--surface); padding: 0.45rem 0.85rem; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 0.85rem; }}
    button.filter-btn.active {{ background: var(--primary); color: #fff; border-color: var(--primary); }}
    input.search {{ padding: 0.45rem 0.75rem; border: 1px solid var(--border); border-radius: 8px; min-width: 220px; }}
    .suite-card {{ border: 1px solid var(--border); border-radius: 12px; padding: 1rem; margin-bottom: 0.75rem; background: var(--surface); }}
    .suite-header {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.75rem; align-items: center; }}
    .suite-title {{ font-weight: 700; }}
    .suite-id {{ font-family: monospace; font-size: 0.8rem; color: var(--muted); background: #f1f5f9; padding: 0.1rem 0.4rem; border-radius: 6px; margin-left: 0.4rem; }}
    .suite-summary {{ color: var(--muted); font-size: 0.88rem; margin-top: 0.2rem; }}
    .suite-meta {{ display: flex; align-items: center; gap: 0.6rem; }}
    .duration {{ font-family: monospace; font-size: 0.85rem; color: var(--muted); }}
    .badge {{ padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 700; color: #fff; }}
    .badge-pass {{ background: var(--pass); }}
    .badge-fail {{ background: var(--fail); }}
    .badge-skip {{ background: var(--skip); }}
    details {{ margin-top: 0.75rem; }}
    summary {{ cursor: pointer; color: var(--primary); font-size: 0.85rem; font-weight: 600; }}
    pre.log-box {{ background: #0f172a; color: #e2e8f0; padding: 0.9rem; border-radius: 8px; overflow-x: auto; font-size: 0.8rem; max-height: 360px; }}
    .check-item {{ display: flex; gap: 0.75rem; align-items: flex-start; padding: 0.75rem; border: 1px solid var(--border); border-radius: 10px; margin-bottom: 0.5rem; cursor: pointer; }}
    .check-title {{ font-weight: 600; font-size: 0.92rem; }}
    .check-desc {{ font-size: 0.84rem; color: var(--muted); margin-top: 0.15rem; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>MELODI ERP — Rapport de Tests Interactif</h1>
        <div class="muted">Généré le {html.escape(meta.get('generated_at', ''))}</div>
      </div>
      <div class="muted">Durée totale : <strong>{total_duration:.2f}s</strong></div>
    </header>

    <div class="kpi-grid">
      <div class="kpi"><div class="kpi-label">Suites exécutées</div><div class="kpi-value">{total}</div></div>
      <div class="kpi"><div class="kpi-label">Réussies</div><div class="kpi-value" style="color: var(--pass);">{passed}</div></div>
      <div class="kpi"><div class="kpi-label">Échouées</div><div class="kpi-value" style="color: var(--fail);">{failed}</div></div>
      <div class="kpi"><div class="kpi-label">Ignorées</div><div class="kpi-value" style="color: var(--skip);">{skipped}</div></div>
    </div>

    {load_section}

    <section class="panel">
      <div class="toolbar">
        <div class="btn-group">
          <button class="filter-btn active" data-filter="ALL">Tous ({total})</button>
          <button class="filter-btn" data-filter="PASS">Réussis ({passed})</button>
          <button class="filter-btn" data-filter="FAIL">Échoués ({failed})</button>
          <button class="filter-btn" data-filter="SKIP">Ignorés ({skipped})</button>
        </div>
        <input class="search" type="search" id="searchInput" placeholder="Filtrer par nom ou mot-clé..." />
      </div>
      <div id="suitesList">
        {''.join(cards_html)}
      </div>
    </section>

    <section class="panel">
      <h2>Checklist de Validation Manuelle (sauvegardée localement)</h2>
      <div id="manualChecklist">
        {checklist_html}
      </div>
    </section>
  </div>

  <script>
    (function () {{
      let activeFilter = 'ALL';
      const buttons = document.querySelectorAll('.filter-btn');
      const searchInput = document.getElementById('searchInput');
      const cards = document.querySelectorAll('.suite-card');

      function applyFilters() {{
        const q = (searchInput.value || '').trim().toLowerCase();
        cards.forEach((card) => {{
          const st = card.getAttribute('data-status');
          const txt = card.getAttribute('data-search') || '';
          const matchStatus = activeFilter === 'ALL' || st === activeFilter;
          const matchQuery = !q || txt.includes(q);
          card.style.display = (matchStatus && matchQuery) ? '' : 'none';
        }});
      }}

      buttons.forEach((btn) => {{
        btn.addEventListener('click', () => {{
          buttons.forEach((b) => b.classList.remove('active'));
          btn.classList.add('active');
          activeFilter = btn.getAttribute('data-filter');
          applyFilters();
        }});
      }});
      searchInput.addEventListener('input', applyFilters);

      const storageKey = 'melodi_manual_test_checklist_v1';
      let saved = {{}};
      try {{ saved = JSON.parse(localStorage.getItem(storageKey) || '{{}}'); }} catch (e) {{}}
      document.querySelectorAll('[data-check-id]').forEach((cb) => {{
        const id = cb.getAttribute('data-check-id');
        cb.checked = !!saved[id];
        cb.addEventListener('change', () => {{
          saved[id] = cb.checked;
          try {{ localStorage.setItem(storageKey, JSON.stringify(saved)); }} catch (e) {{}}
        }});
      }});
    }})();
  </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(page, encoding="utf-8")
    return output_path


def write_reports(
    results: List[Dict[str, Any]],
    reports_dir: Path,
    target_url: str = "",
    load_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Path]:
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d_%H%M%S")
    meta = {
        "generated_at": now.isoformat(),
        "target_url": target_url or "N/A",
        "load_metrics": load_metrics,
    }
    html_path = generate_html_report(results, meta, reports_dir / f"report_{stamp}.html")
    md_path = generate_markdown_report(results, meta, reports_dir / f"report_{stamp}.md")
    return {"html": html_path, "markdown": md_path}
