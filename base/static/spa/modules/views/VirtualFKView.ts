// @ts-nocheck

export const VirtualFKView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      searchQuery: '',
      actionFilter: 'ALL',
      selectedModule: '',
      loading: false,
    };
  },

  computed: {
    graphData() {
      return (
        this.$store.state.virtualFksGraph || {
          nodes: [],
          edges: [],
          stats: {
            total_relations: 0,
            total_modules: 0,
            restrict_count: 0,
            set_null_count: 0,
            cascade_count: 0,
          },
        }
      );
    },

    stats() {
      return (
        this.graphData.stats || {
          total_relations: 0,
          total_modules: 0,
          restrict_count: 0,
          set_null_count: 0,
          cascade_count: 0,
        }
      );
    },

    filteredEdges() {
      const edges = this.graphData.edges || [];
      const q = (this.searchQuery || '').toLowerCase().trim();
      const action = this.actionFilter || 'ALL';
      const sel = this.selectedModule || '';

      return edges.filter((edge) => {
        if (action !== 'ALL' && edge.on_delete !== action) return false;
        if (sel && edge.source_module !== sel && edge.target_module !== sel) {
          return false;
        }
        if (q) {
          const hay = `${edge.source_module} ${edge.source_table} ${edge.source_column} ${edge.target_module} ${edge.target_table} ${edge.target_column} ${edge.description || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
    },

    svgLayout() {
      const nodes = this.graphData.nodes || [];
      const edges = this.filteredEdges || [];
      const width = 760;
      const height = 420;
      const cx = width / 2;
      const cy = height / 2;

      if (nodes.length === 0) {
        return { width, height, nodes: [], edges: [] };
      }

      const radius = nodes.length === 1 ? 0 : Math.min(width, height) * 0.34;
      const nodePositions = {};
      const positionedNodes = nodes.map((node, index) => {
        const angle = (2 * Math.PI * index) / nodes.length - Math.PI / 2;
        const x = cx + radius * Math.cos(angle);
        const y = cy + radius * Math.sin(angle);
        nodePositions[node.id] = { x, y };
        return {
          ...node,
          x: Math.round(x),
          y: Math.round(y),
          isSelected: this.selectedModule === node.id,
        };
      });

      const pairCounts = {};
      const positionedEdges = edges
        .map((edge) => {
          const src = nodePositions[edge.source_module];
          const dst = nodePositions[edge.target_module];
          if (!src || !dst) return null;

          const pairKey = [edge.source_module, edge.target_module].sort().join('::');
          pairCounts[pairKey] = (pairCounts[pairKey] || 0) + 1;
          const offsetIndex = pairCounts[pairKey] - 1;

          const dx = dst.x - src.x;
          const dy = dst.y - src.y;
          const dist = Math.hypot(dx, dy) || 1;
          const ux = dx / dist;
          const uy = dy / dist;

          // Décalage pour ne pas superposer les flèches entre la même paire de modules
          const pad = 34;
          const startX = src.x + ux * pad;
          const startY = src.y + uy * pad;
          const endX = dst.x - ux * (pad + 6);
          const endY = dst.y - uy * (pad + 6);

          const nx = -uy;
          const ny = ux;
          const curveOffset = (offsetIndex % 2 === 0 ? 1 : -1) * Math.ceil(offsetIndex / 2) * 26;
          const ctrlX = (startX + endX) / 2 + nx * curveOffset;
          const ctrlY = (startY + endY) / 2 + ny * curveOffset;

          const path =
            curveOffset === 0
              ? `M ${Math.round(startX)} ${Math.round(startY)} L ${Math.round(endX)} ${Math.round(endY)}`
              : `M ${Math.round(startX)} ${Math.round(startY)} Q ${Math.round(ctrlX)} ${Math.round(ctrlY)} ${Math.round(endX)} ${Math.round(endY)}`;

          const color =
            edge.on_delete === 'CASCADE'
              ? '#2563eb'
              : edge.on_delete === 'SET_NULL'
              ? '#d97706'
              : '#dc2626';

          const marker =
            edge.on_delete === 'CASCADE'
              ? 'url(#vfk-arrow-cascade)'
              : edge.on_delete === 'SET_NULL'
              ? 'url(#vfk-arrow-setnull)'
              : 'url(#vfk-arrow-restrict)';

          return {
            ...edge,
            path,
            color,
            marker,
            labelX: Math.round(ctrlX),
            labelY: Math.round(ctrlY - 6),
          };
        })
        .filter(Boolean);

      return {
        width,
        height,
        nodes: positionedNodes,
        edges: positionedEdges,
      };
    },
  },

  methods: {
    async refresh() {
      this.loading = true;
      try {
        await this.$store.dispatch('fetchVirtualFks');
      } finally {
        this.loading = false;
      }
    },

    goBack() {
      this.$router.push('/list');
    },

    selectNode(moduleId) {
      this.selectedModule = this.selectedModule === moduleId ? '' : moduleId;
    },

    clearSelection() {
      this.selectedModule = '';
      this.searchQuery = '';
      this.actionFilter = 'ALL';
    },

    badgeClass(onDelete) {
      if (onDelete === 'CASCADE') return 'ds-badge ds-badge-info';
      if (onDelete === 'SET_NULL') return 'ds-badge ds-badge-warning';
      return 'ds-badge ds-badge-danger';
    },
  },

  mounted() {
    this.refresh();
  },

  hooks: {
    mounted() {
      this.refresh();
    },
  },

  template: { el: '#tpl-modules-relations' },
};
