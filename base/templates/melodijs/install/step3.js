import { RenderURLTemplate } from '/static/base/melodiJS/render_url_template.js'
import { RenderURLAPI } from '/static/base/melodiJS/render_url_api.js'

const getUrlTemplate = new RenderURLTemplate("base")
const getUrlAPI = new RenderURLAPI("base")

export default {
    template: { url: getUrlTemplate("install/step3") },
    data() {
        return {
            loading: false,
            error: null,
            distribution: 'cloud',
            country: '',
            lang: 'fr',
            currency: 'XAF',
            time_zone: 'UTC',
            prefix_table: 'ml_',
            countries: [],
            languages: [],
            allTimezones: {},
            allCurrencies: {},
            // Local mode specific fields (preparing the ground)
            connectedToCentral: false,
            loading_agencies: false,
            selected_branch_id: '',
            central_branches: []
        }
    },
    computed: {
        db_config() {
            return this.$store.state.db_config;
        },
        admin_user() {
            return this.$store.state.admin_user;
        },
        app_config() {
            return this.$store.state.app_config || {};
        },
        selectedCountryTimezones() {
            if (!this.country || !this.allTimezones) return ['UTC'];
            return this.allTimezones[this.country] || ['UTC'];
        },
        selectedCountryCurrencies() {
            const countryObj = this.countries.find(c => c.country_code === this.country);
            if (countryObj && countryObj.currencies) {
                return countryObj.currencies;
            }
            return [];
        }
    },
    hooks: {
        mounted() {
            const app_cfg = this.$store.state.app_config || {}
            this.distribution = app_cfg.type_distribution || 'cloud'
            this.country = app_cfg.country || ''
            this.lang = app_cfg.lang || 'fr'
            this.currency = app_cfg.currency || 'XAF'
            this.time_zone = app_cfg.time_zone || 'UTC'
            this.prefix_table = app_cfg.prefix_table || 'ml_'

            this.loading = true;
            fetch(getUrlAPI("install/init-data"))
                .then(res => res.json())
                .then(data => {
                    this.countries = data.countries || []
                    this.languages = data.languages || []
                    this.allTimezones = data.timezones || {}
                    this.allCurrencies = data.currencies || {}

                    // Default country selection or initial refresh
                    if (!this.country && this.countries.length > 0) {
                        const hasCM = this.countries.some(c => c.country_code === 'CM')
                        this.country = hasCM ? 'CM' : this.countries[0].country_code
                    }
                    this.onCountryChange()
                    this.loading = false;
                })
                .catch(e => {
                    console.error("Error loading init-data:", e)
                    this.error = "Erreur lors du chargement des données de configuration."
                    this.loading = false;
                })
        }
    },
    methods: {
        connectToCentralServer() {
            this.loading_agencies = true;
            this.error = null;
            
            // Mock network latency to central server
            setTimeout(() => {
                this.central_branches = [
                    { id: "branch_douala", name: "Agence Littoral - Douala", city: "Douala" },
                    { id: "branch_yaounde", name: "Agence Centre - Yaoundé", city: "Yaoundé" },
                    { id: "branch_bafoussam", name: "Agence Ouest - Bafoussam", city: "Bafoussam" }
                ];
                this.connectedToCentral = true;
                this.loading_agencies = false;
            }, 1200);
        },
        goBack() {
            if (this.distribution === 'local') {
                this.$router.push('/');
            } else {
                this.$router.push('/step2');
            }
        },
        onCountryChange() {
            const countryObj = this.countries.find(c => c.country_code === this.country)
            if (countryObj) {
                // Auto-select currency
                if (countryObj.currencies && countryObj.currencies.length > 0) {
                    const newCurrency = countryObj.currencies[0]
                    this.currency = ''
                    setTimeout(() => { this.currency = newCurrency }, 10)
                }
                // Auto-select language
                if (countryObj.languages && countryObj.languages.length > 0) {
                    const newLang = countryObj.languages[0].code
                    this.lang = ''
                    setTimeout(() => { this.lang = newLang }, 10)
                }
                // Auto-select timezone
                const tzs = this.allTimezones[this.country]
                if (tzs && tzs.length > 0) {
                    const newTz = tzs[0]
                    this.time_zone = ''
                    setTimeout(() => { this.time_zone = newTz }, 10)
                }
            }
        },
        async finish() {
            this.loading = true;
            this.error = null;

            try {
                // For local mode, we validate selected_branch_id
                if (this.distribution === 'local' && !this.selected_branch_id) {
                    this.error = "Veuillez vous connecter au serveur central et associer une agence.";
                    this.loading = false;
                    return;
                }

                // Update store with app settings
                this.$store.dispatch('updateAppConfig', {
                    type_distribution: this.distribution,
                    country: this.country,
                    lang: this.lang,
                    currency: this.currency,
                    time_zone: this.time_zone,
                    prefix_table: this.prefix_table,
                    selected_branch_id: this.selected_branch_id
                })

                // Combine data
                const payload = {
                    "db_config": this.db_config,
                    "admin_user": this.admin_user,
                    "app_config": this.$store.state.app_config
                };

                const res = await fetch(getUrlAPI("install"), {
                    method: "post",
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(payload)
                })

                const data = await res.json()

                if (res.status === 200) {
                    this.$store.dispatch('setInstallationStatus', 'success');
                    this.$router.push('/finish');
                } else {
                    this.error = data.message || "Une erreur est survenue lors de l'installation.";
                }
            } catch (e) {
                console.error(e);
                this.error = "Erreur de communication avec le serveur.";
            } finally {
                this.loading = false;
            }
        }
    }
}
