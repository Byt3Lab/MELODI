/**
 * MELODI ERP — Admin Shell Controller (Mobile-First & WCAG 2.1 AA)
 * Gère : sidebar desktop, flyouts accessibles clavier/souris, menu mobile,
 * filtre d'agences et statut de synchronisation serveur local via melodi.api.
 */

export {};

interface SyncStatusResponse {
  online?: boolean;
  pending_count?: number;
  pushed?: number;
  message?: string;
}

type MelodiAdminGlobal = {
  api?: {
    get: (url: string) => Promise<SyncStatusResponse>;
    post: (url: string, body?: unknown) => Promise<SyncStatusResponse>;
  };
  toast?: (message: string, type?: string) => void;
  announce?: (message: string, politeness?: 'polite' | 'assertive') => void;
  Offcanvas?: {
    getInstance: (el: Element) => { hide: () => void } | null;
  };
};

function getMelodi(): MelodiAdminGlobal | undefined {
  return (window as unknown as { melodi?: MelodiAdminGlobal }).melodi;
}

function initDesktopSidebar(): void {
  const btn = document.getElementById('sidebarToggle') as HTMLButtonElement | null;
  const sidebar = document.getElementById('admin-sidebar') as HTMLElement | null;
  const body = document.body;
  const iconOpen = btn?.querySelector('.icon-open') as HTMLElement | null;
  const iconClosed = btn?.querySelector('.icon-closed') as HTMLElement | null;

  function applyCollapsed(collapsed: boolean): void {
    body.classList.toggle('sidebar-collapsed', collapsed);
    if (iconOpen) iconOpen.style.display = collapsed ? 'none' : 'block';
    if (iconClosed) iconClosed.style.display = collapsed ? 'block' : 'none';
    if (btn) {
      btn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    }
  }

  applyCollapsed(localStorage.getItem('sidebar-collapsed') === 'true');

  // Auto-expand parent menu items for active links
  const activeLinks = document.querySelectorAll('#admin-sidebar .nav-link.active, #mobileSidebar .nav-link.active');
  activeLinks.forEach((link) => {
    let parent = link.closest('.collapse');
    while (parent) {
      parent.classList.add('show');
      const toggleBtn = document.querySelector(`[href="#${parent.id}"]`);
      if (toggleBtn) {
        toggleBtn.classList.remove('collapsed');
        toggleBtn.setAttribute('aria-expanded', 'true');
      }
      parent = parent.parentElement?.closest('.collapse') || null;
    }
  });

  if (btn) {
    btn.addEventListener('click', () => {
      const nowCollapsed = !body.classList.contains('sidebar-collapsed');
      applyCollapsed(nowCollapsed);
      localStorage.setItem('sidebar-collapsed', String(nowCollapsed));
    });
  }

  if (!sidebar) return;

  // Hover & keyboard flyouts
  const activeFlyouts: Record<number, HTMLElement> = {};
  const hideTimers: Record<number, number> = {};

  function closeFlyoutsFromDepth(depth: number): void {
    Object.keys(activeFlyouts).forEach((key) => {
      const d = Number(key);
      if (d >= depth && activeFlyouts[d]) {
        activeFlyouts[d].classList.remove('show');
        delete activeFlyouts[d];
      }
    });
  }

  const allFlyoutItems = sidebar.querySelectorAll('.has-flyout');
  allFlyoutItems.forEach((item) => {
    const flyout = item.querySelector(':scope > .sidebar-flyout-tooltip') as HTMLElement | null;
    if (!flyout) return;
    const triggerBtn = (item.querySelector(':scope > a') || item) as HTMLElement;

    let depth = 0;
    let parent = item.parentElement?.closest('.sidebar-flyout-tooltip') || null;
    while (parent) {
      depth++;
      parent = parent.parentElement?.closest('.sidebar-flyout-tooltip') || null;
    }

    function showFlyout(e?: Event): void {
      if (e) e.stopPropagation();
      if (hideTimers[depth]) window.clearTimeout(hideTimers[depth]);
      closeFlyoutsFromDepth(depth);

      if (flyout!.parentElement !== document.body) {
        document.body.appendChild(flyout!);
      }

      const btnRect = triggerBtn.getBoundingClientRect();
      const parentFlyout = item.closest('.sidebar-flyout-tooltip');
      const anchorRect = parentFlyout ? parentFlyout.getBoundingClientRect() : sidebar!.getBoundingClientRect();

      flyout!.style.position = 'fixed';
      flyout!.style.left = `${anchorRect.right + 2}px`;
      flyout!.style.top = `${btnRect.top}px`;
      flyout!.style.zIndex = String(99999 + depth);

      flyout!.classList.add('show');
      activeFlyouts[depth] = flyout!;

      const flyoutRect = flyout!.getBoundingClientRect();
      const windowHeight = window.innerHeight;
      if (flyoutRect.bottom > windowHeight - 10) {
        const overflow = flyoutRect.bottom - (windowHeight - 10);
        flyout!.style.top = `${Math.max(10, btnRect.top - overflow)}px`;
      }
    }

    function scheduleHide(e?: Event): void {
      if (e) e.stopPropagation();
      hideTimers[depth] = window.setTimeout(() => {
        closeFlyoutsFromDepth(depth);
      }, 150);
    }

    triggerBtn.addEventListener('mouseenter', showFlyout);
    triggerBtn.addEventListener('mouseleave', scheduleHide);
    triggerBtn.addEventListener('click', () => closeFlyoutsFromDepth(0));

    flyout.addEventListener('mouseenter', (e) => {
      e.stopPropagation();
      for (let d = 0; d <= depth; d++) {
        if (hideTimers[d]) window.clearTimeout(hideTimers[d]);
      }
    });
    flyout.addEventListener('mouseleave', scheduleHide);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeFlyoutsFromDepth(0);
    }
  });

  const menuContainer = sidebar.querySelector('.sidebar-menu');
  menuContainer?.addEventListener('scroll', () => closeFlyoutsFromDepth(0));
  window.addEventListener('resize', () => closeFlyoutsFromDepth(0));
}

function initMobileSidebarSearch(): void {
  const mobileSidebar = document.getElementById('mobileSidebar');
  const mobileSearch = document.getElementById('mobileMenuSearch') as HTMLInputElement | null;
  if (!mobileSidebar) return;

  if (mobileSearch) {
    mobileSearch.addEventListener('input', () => {
      const q = mobileSearch.value.toLowerCase().trim();
      const items = mobileSidebar.querySelectorAll('.sidebar-menu > ul > li.nav-item');
      let visibleCount = 0;
      items.forEach((item) => {
        const el = item as HTMLElement;
        const text = (el.textContent || '').toLowerCase();
        if (!q || text.includes(q)) {
          el.style.display = '';
          visibleCount++;
          if (q) {
            el.querySelectorAll('.collapse').forEach((c) => c.classList.add('show'));
          }
        } else {
          el.style.display = 'none';
        }
      });
      if (q && getMelodi()?.announce) {
        getMelodi()?.announce?.(`${visibleCount} résultat(s)`);
      }
    });
  }

  mobileSidebar.addEventListener('click', (e) => {
    const target = e.target as HTMLElement | null;
    const link = target?.closest('a.nav-link:not([data-bs-toggle="collapse"])');
    const href = link?.getAttribute('href');
    if (link && href && href !== '#') {
      const inst = getMelodi()?.Offcanvas?.getInstance(mobileSidebar);
      inst?.hide();
    }
  });
}

function initBranchSearch(): void {
  const input = document.getElementById('branchSearchInput') as HTMLInputElement | null;
  if (!input) return;
  input.addEventListener('input', () => {
    const query = input.value.toLowerCase().trim();
    const items = document.querySelectorAll('#branchesListGroup .branch-item');
    items.forEach((item) => {
      const el = item as HTMLElement;
      const name = el.getAttribute('data-name') || '';
      const code = el.getAttribute('data-code') || '';
      const country = el.getAttribute('data-country') || '';
      const city = el.getAttribute('data-city') || '';
      const matches = name.includes(query) || code.includes(query) || country.includes(query) || city.includes(query);
      el.style.display = matches ? 'block' : 'none';
    });
  });
}

function initLocalSyncStatus(): void {
  const dot = document.getElementById('sync-dot') as HTMLElement | null;
  const txt = document.getElementById('sync-text') as HTMLElement | null;
  const btn = document.getElementById('local-sync-btn') as HTMLButtonElement | null;
  if (!dot || !txt) return;

  const labelOnlineSynced = btn?.dataset.labelSynced || 'En ligne';
  const labelPending = btn?.dataset.labelPending || 'en attente';
  const labelOffline = btn?.dataset.labelOffline || 'Hors-ligne';
  const labelSyncing = btn?.dataset.labelSyncing || 'Synchronisation...';
  const labelError = btn?.dataset.labelError || 'Erreur de synchro';

  async function checkSync(): Promise<void> {
    try {
      const melodi = getMelodi();
      const data = melodi?.api
        ? await melodi.api.get('/api/admin/base/local/sync/status')
        : ((await (await fetch('/api/admin/base/local/sync/status')).json()) as SyncStatusResponse);

      if (data.online) {
        dot!.style.background = 'var(--ds-color-success, #10b981)';
        txt!.textContent = (data.pending_count || 0) > 0
          ? `${data.pending_count} ${labelPending}`
          : labelOnlineSynced;
      } else {
        dot!.style.background = 'var(--ds-color-warning, #f59e0b)';
        txt!.textContent = (data.pending_count || 0) > 0
          ? `${labelOffline} (${data.pending_count})`
          : labelOffline;
      }
    } catch {
      dot!.style.background = 'var(--ds-color-danger, #ef4444)';
      txt!.textContent = labelOffline;
    }
  }

  void checkSync();
  window.setInterval(() => {
    void checkSync();
  }, 30000);

  if (btn) {
    btn.addEventListener('click', async () => {
      txt.textContent = labelSyncing;
      const melodi = getMelodi();
      try {
        const d = melodi?.api
          ? await melodi.api.post('/api/admin/base/local/sync/trigger')
          : ((await (await fetch('/api/admin/base/local/sync/trigger', { method: 'POST' })).json()) as SyncStatusResponse);
        const msg = d.pushed !== undefined ? `${d.pushed} op.` : (d.message || labelOnlineSynced);
        melodi?.toast?.(msg, 'success');
      } catch {
        melodi?.toast?.(labelError, 'danger');
        txt.textContent = labelError;
      }
      window.setTimeout(() => {
        void checkSync();
      }, 2500);
    });
  }
}

document.addEventListener('DOMContentLoaded', () => {
  initDesktopSidebar();
  initMobileSidebarSearch();
  initBranchSearch();
  initLocalSyncStatus();
});
