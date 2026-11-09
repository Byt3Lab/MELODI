// @ts-nocheck
export const TasksSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-tasks' },
  data() {
    return {
      saving: false,
      form: {
        tasks_backend: 'internal',
        celery_broker_url: 'redis://127.0.0.1:6379/1',
        celery_result_backend: 'redis://127.0.0.1:6379/2',
        taskiq_broker_url: 'redis://127.0.0.1:6379/3',
      },
    };
  },
  computed: {
    settings() {
      return this.$store.state.settings || {};
    },
  },
  watch: {
    settings: {
      immediate: true,
      handler(val) {
        if (val) {
          this.form.tasks_backend = val.tasks_backend || 'internal';
          this.form.celery_broker_url = val.celery_broker_url || 'redis://127.0.0.1:6379/1';
          this.form.celery_result_backend = val.celery_result_backend || 'redis://127.0.0.1:6379/2';
          this.form.taskiq_broker_url = val.taskiq_broker_url || 'redis://127.0.0.1:6379/3';
        }
      },
    },
  },
  methods: {
    async save() {
      this.saving = true;
      try {
        await this.$store.dispatch('saveSettings', this.form);
      } finally {
        this.saving = false;
      }
    },
  },
  mounted() {
    this.$store.dispatch('fetchSettings');
  },
};
