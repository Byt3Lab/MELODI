import type { ComponentDef } from '/static/base/melodiJS/melodijs.js';
import type { MediaItem, MediaUpdatePayload } from '../types.js';

export const MediaDetailView: ComponentDef = {
  delimiters: ['[[', ']]'] as [string, string],
  data() {
    return {
      media: null as MediaItem | null,
      loading: true,
      saving: false,
      form: {
        title: '',
        alt_text: '',
        caption: '',
        description: '',
      },
      copied: false,
    };
  },

  computed: {
    mediaId(this: any): string {
      const route = this.$router.currentRoute ? this.$router.currentRoute() : '';
      const parts = route.split('/view/');
      return parts.length > 1 ? parts[1].split('?')[0] : '';
    },
  },

  methods: {
    async loadMedia(this: any) {
      const id = this.mediaId;
      if (!id) {
        this.loading = false;
        return;
      }
      this.loading = true;
      try {
        const res = await (window as any).melodi.api.get(`/api/base/media/${id}`);
        if (res && res.success && res.data) {
          this.media = res.data;
          this.form = {
            title: res.data.title || '',
            alt_text: res.data.alt_text || '',
            caption: res.data.caption || '',
            description: res.data.description || '',
          };
        } else {
          this.$store.commit('SET_ERROR', res?.error || 'Média non trouvé');
        }
      } catch (err: any) {
        this.$store.commit('SET_ERROR', err.message || 'Erreur réseau');
      } finally {
        this.loading = false;
      }
    },

    async saveMetadata(this: any) {
      if (!this.media) return;
      const mediaId = this.media.media_id || this.media.id;
      if (!mediaId) return;
      this.saving = true;
      const payload: MediaUpdatePayload = {
        title: this.form.title,
        alt_text: this.form.alt_text,
        caption: this.form.caption,
        description: this.form.description,
      };
      const res = await this.$store.dispatch('updateMetadata', {
        mediaId: mediaId,
        metadata: payload,
      });
      this.saving = false;
      if (res && res.success) {
        this.media.title = this.form.title;
        this.media.alt_text = this.form.alt_text;
        this.media.caption = this.form.caption;
        this.media.description = this.form.description;
      }
    },

    async deleteMedia(this: any) {
      if (!this.media) return;
      const mediaId = this.media.media_id || this.media.id;
      if (!mediaId) return;
      const res = await this.$store.dispatch('deleteMedia', mediaId);
      if (res && res.success) {
        this.goBack();
      }
    },

    goBack(this: any) {
      this.$router.push('/library');
    },

    copyUrl(this: any) {
      if (!this.media) return;
      const fullUrl = this.media.url.startsWith('http')
        ? this.media.url
        : window.location.origin + this.media.url;
      navigator.clipboard.writeText(fullUrl).then(() => {
        this.copied = true;
        setTimeout(() => {
          this.copied = false;
        }, 1800);
      }).catch(() => {
        alert('URL copiée : ' + fullUrl);
      });
    },
  },

  mounted(this: any) {
    this.loadMedia();
  },

  template: { el: '#tpl-media-detail' },
};
