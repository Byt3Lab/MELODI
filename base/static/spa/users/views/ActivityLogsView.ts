// @ts-nocheck
export const ActivityLogsView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      searchQuery: '',
      levelFilter: '',
    };
  },
  computed: {
    logs() {
      const all = this.$store.state.activityLogs || [];
      const q = (this.searchQuery || '').toLowerCase().trim();
      const lvl = this.levelFilter;
      return all.filter(l => {
        if (lvl && l.level !== lvl) return false;
        if (q && !(l.message || '').toLowerCase().includes(q) && !(l.action || '').toLowerCase().includes(q) && !(l.user || '').toLowerCase().includes(q)) return false;
        return true;
      });
    },
  },
  methods: {
    goBack() {
      this.$router.push('/list');
    },
  },
  mounted() {
    this.$store.dispatch('fetchActivityLogs');
  },
  template: { el: '#tpl-activity-logs' },
};
