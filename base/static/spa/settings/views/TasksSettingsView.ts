// @ts-nocheck
export const TasksSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-tasks' },
  data() {
    return {
      saving: false,
      testingInternal: false,
      internalTestResult: null,
      testingTaskiq: false,
      taskiqTestResult: null,
      form: {
        tasks_backend: 'internal',
        task_internal_queue_mode: 'auto',
        task_internal_workers: 2,
        task_internal_redis_host: 'localhost',
        task_internal_redis_port: 6379,
        task_internal_redis_password: '',
        task_internal_redis_db: 0,
        task_internal_redis_key: 'melodi:tasks:internal_queue',
        redis_host: 'localhost',
        redis_port: 6379,
        redis_password: '',
        redis_db: 0,
        taskiq_broker_url: 'redis://127.0.0.1:6379/0',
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
          const rawBackend = val.tasks_backend || val.active_task_backend || val.task_backend || 'internal';
          this.form.tasks_backend = rawBackend === 'celery' ? 'taskiq' : rawBackend;
          this.form.task_internal_queue_mode = val.task_internal_queue_mode || 'auto';
          this.form.task_internal_workers = val.task_internal_workers !== undefined ? Number(val.task_internal_workers) : 2;
          this.form.task_internal_redis_host = val.task_internal_redis_host || 'localhost';
          this.form.task_internal_redis_port = val.task_internal_redis_port !== undefined ? Number(val.task_internal_redis_port) : 6379;
          this.form.task_internal_redis_password = val.task_internal_redis_password || '';
          this.form.task_internal_redis_db = val.task_internal_redis_db !== undefined ? Number(val.task_internal_redis_db) : 0;
          this.form.task_internal_redis_key = val.task_internal_redis_key || 'melodi:tasks:internal_queue';

          this.form.redis_host = val.redis_host || 'localhost';
          this.form.redis_port = val.redis_port !== undefined ? Number(val.redis_port) : 6379;
          this.form.redis_password = val.redis_password || '';
          this.form.redis_db = val.redis_db !== undefined ? Number(val.redis_db) : 0;
          this.form.taskiq_broker_url = val.taskiq_broker_url || 'redis://127.0.0.1:6379/0';
        }
      },
    },
  },
  methods: {
    async testInternal() {
      this.testingInternal = true;
      this.internalTestResult = null;
      try {
        const payload = {
          target: 'tasks_internal',
          type: 'tasks_internal',
          task_backend: 'internal',
          queue_mode: this.form.task_internal_queue_mode,
          num_workers: this.form.task_internal_workers,
          redis_host: this.form.task_internal_redis_host,
          redis_port: this.form.task_internal_redis_port,
          redis_password: this.form.task_internal_redis_password,
          redis_db: this.form.task_internal_redis_db,
          redis_queue_key: this.form.task_internal_redis_key,
        };
        const res = await melodi.api.post('/api/base/settings/test-connection', payload);
        this.internalTestResult = res;
      } catch (err) {
        this.internalTestResult = {
          success: false,
          message: err.message || 'Erreur lors du test de la file d\'attente interne.',
        };
      } finally {
        this.testingInternal = false;
      }
    },
    async testTaskiq() {
      this.testingTaskiq = true;
      this.taskiqTestResult = null;
      try {
        const payload = {
          target: 'taskiq',
          type: 'taskiq',
          task_backend: 'taskiq',
          redis_host: this.form.redis_host,
          redis_port: this.form.redis_port,
          redis_password: this.form.redis_password,
          redis_db: this.form.redis_db,
          taskiq_broker_url: this.form.taskiq_broker_url,
          broker_url: this.form.taskiq_broker_url,
        };
        const res = await melodi.api.post('/api/base/settings/test-connection', payload);
        this.taskiqTestResult = res;
      } catch (err) {
        this.taskiqTestResult = {
          success: false,
          message: err.message || 'Erreur lors du test de connexion Taskiq.',
        };
      } finally {
        this.testingTaskiq = false;
      }
    },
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
