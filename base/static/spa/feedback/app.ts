import { createApp } from '/static/base/melodiJS/index.js';

interface ModuleOption {
  name: string;
  title: string;
}

function iconUrl(name: string, fill?: string): string {
  if (typeof window !== 'undefined' && typeof window._url === 'function') {
    const opts: Record<string, string> = { name };
    if (fill) opts.fill = fill;
    return window._url('icons', opts);
  }
  const q = new URLSearchParams({ name });
  if (fill) q.set('fill', fill);
  return `/static_base_icons?${q.toString()}`;
}

function notifyToast(message: string, variant: 'success' | 'danger' | 'info' = 'info'): void {
  if (typeof window !== 'undefined' && window.melodi?.Toast?.notify) {
    window.melodi.Toast.notify({ message, variant });
  }
}

function startFeedbackApp(): void {
  const mountEl = document.getElementById('feedback-app');
  if (!mountEl) return;

  const initialType = mountEl.dataset.type === 'bug' ? 'bug' : 'review';
  const initialMod = mountEl.dataset.mod || 'core';
  let modulesList: ModuleOption[] = [];
  try {
    modulesList = JSON.parse(mountEl.dataset.modules || '[]');
  } catch {
    modulesList = [];
  }

  const ratingLabels: Record<number, string> = {
    1: '1/5 — Médiocre',
    2: '2/5 — Passable',
    3: '3/5 — Moyen',
    4: '4/5 — Bon',
    5: '5/5 — Excellent',
  };

  const app = createApp({
    template: { el: '#tpl-base-feedback' },
    data() {
      return {
        activeTab: initialType as 'review' | 'bug',
        targetMod: initialMod,
        modules: modulesList,
        starsRange: [1, 2, 3, 4, 5],
        review: {
          author_name: '',
          author_role: '',
          author_company: '',
          rating: 5,
          content: '',
        },
        bug: {
          title: '',
          contact_email: '',
          description: '',
          log_extract: '',
        },
        submitting: false,
        errorMsg: '',
        submitted: false,
        successTitle: '',
        successMessage: '',
      };
    },
    computed: {
      selectedModLabel(): string {
        if (!this.targetMod || this.targetMod === 'core') {
          return 'MELODI Core ERP';
        }
        const found = (this.modules as ModuleOption[]).find((m) => m.name === this.targetMod);
        return found ? found.title : this.targetMod;
      },
      selectedModLogo(): string {
        if (!this.targetMod || this.targetMod === 'core') {
          return '/static/base/melodi.png';
        }
        return `/static_module_img?name=${encodeURIComponent(this.targetMod)}&target=icon`;
      },
      ratingLabel(): string {
        return ratingLabels[this.review.rating] || `${this.review.rating}/5`;
      },
    },
    methods: {
      iconUrl,
      setTab(tab: 'review' | 'bug') {
        this.activeTab = tab;
        this.errorMsg = '';
        this.syncUrl();
      },
      onModChange() {
        this.syncUrl();
      },
      syncUrl() {
        try {
          const url = new URL(window.location.href);
          url.searchParams.set('type', this.activeTab);
          url.searchParams.set('mod', this.targetMod || 'core');
          window.history.replaceState({}, '', url.toString());
        } catch {
          // ignore
        }
      },
      setRating(val: number) {
        this.review.rating = val;
      },
      starIcon(star: number): string {
        return star <= this.review.rating
          ? iconUrl('star', '#f59e0b')
          : iconUrl('star_border', '#94a3b8');
      },
      goBack() {
        if (window.history.length > 1) {
          window.history.back();
        } else {
          window.location.href = '/admin/base/modules';
        }
      },
      resetForm() {
        this.submitted = false;
        this.errorMsg = '';
        this.review.content = '';
        this.bug.title = '';
        this.bug.description = '';
        this.bug.log_extract = '';
      },
      async submitReview() {
        this.errorMsg = '';
        if (!this.review.author_name.trim() || !this.review.content.trim()) {
          this.errorMsg = 'Veuillez renseigner votre nom et votre avis.';
          return;
        }
        this.submitting = true;
        try {
          const res = await window.melodi.api.post(
            '/api/admin/base/hub/submit-testimonial',
            {
              author_name: this.review.author_name.trim(),
              author_role: this.review.author_role.trim(),
              author_company: this.review.author_company.trim(),
              rating: this.review.rating,
              content: this.review.content.trim(),
              module_slug: this.targetMod || 'core',
            },
            { notifyOnError: false }
          );
          if (res && (res.status === 'error' || res.success === false || res.error)) {
            this.errorMsg = res.error || "Erreur lors de l'envoi de l'avis.";
            notifyToast(this.errorMsg, 'danger');
            return;
          }
          this.successTitle = 'Avis transmis avec succès !';
          this.successMessage = res?.message || 'Votre avis sera publié sur le Hub après modération.';
          this.submitted = true;
          notifyToast(this.successTitle, 'success');
        } catch (err: unknown) {
          this.errorMsg = (err as Error)?.message || "Erreur lors de l'envoi de l'avis.";
          notifyToast(this.errorMsg, 'danger');
        } finally {
          this.submitting = false;
        }
      },
      async submitBug() {
        this.errorMsg = '';
        if (!this.bug.title.trim() || !this.bug.description.trim()) {
          this.errorMsg = 'Le titre et la description du bug sont obligatoires.';
          return;
        }
        this.submitting = true;
        try {
          const res = await window.melodi.api.post(
            '/api/admin/base/hub/report-bug',
            {
              title: this.bug.title.trim(),
              contact_email: this.bug.contact_email.trim(),
              description: this.bug.description.trim(),
              log_extract: this.bug.log_extract.trim(),
              module_slug: this.targetMod || 'core',
            },
            { notifyOnError: false }
          );
          if (res && (res.status === 'error' || res.success === false || res.error)) {
            this.errorMsg = res.error || "Erreur lors de l'envoi du rapport.";
            notifyToast(this.errorMsg, 'danger');
            return;
          }
          this.successTitle = 'Rapport de bug transmis !';
          this.successMessage = res?.message || 'Merci. Notre équipe examinera votre signalement rapidement.';
          this.submitted = true;
          notifyToast(this.successTitle, 'success');
        } catch (err: unknown) {
          this.errorMsg = (err as Error)?.message || "Erreur lors de l'envoi du rapport.";
          notifyToast(this.errorMsg, 'danger');
        } finally {
          this.submitting = false;
        }
      },
    },
  });

  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startFeedbackApp);
} else {
  setTimeout(startFeedbackApp, 0);
}
