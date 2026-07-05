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
            // Cloud mode: headquarters branch info
            hq_name: '',
            hq_code: '',
            hq_email: '',
            hq_phone: '',
            hq_country: '',
            hq_city: '',
            hq_street: '',
            hq_zip_code: '',
            // Local mode specific fields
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

            // Pre-fill HQ fields from previously saved config or company_name
            this.hq_name = app_cfg.hq_name || app_cfg.company_name || ''
            this.hq_code = app_cfg.hq_code || ''
            this.hq_email = app_cfg.hq_email || ''
            this.hq_phone = app_cfg.hq_phone || ''
            this.hq_city = app_cfg.hq_city || ''
            this.hq_street = app_cfg.hq_street || ''
            this.hq_zip_code = app_cfg.hq_zip_code || ''
            this.hq_country = app_cfg.hq_country || app_cfg.country || ''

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

                // Validate required HQ fields for cloud mode BEFORE updating store
                if (this.distribution !== 'local') {
                    if (!this.hq_name || !this.hq_name.trim()) {
                        this.error = "Le nom social (siège) est obligatoire.";
                        this.loading = false;
                        return;
                    }
                    if (!this.hq_code || !this.hq_code.trim()) {
                        this.error = "Le code de l'agence siège est obligatoire.";
                        this.loading = false;
                        return;
                    }
                }

                // Build the HQ config object
                const hqConfig = {
                    type_distribution: this.distribution,
                    country: this.country,
                    lang: this.lang,
                    currency: this.currency,
                    time_zone: this.time_zone,
                    prefix_table: this.prefix_table,
                    selected_branch_id: this.selected_branch_id,
                    hq_name: this.hq_name,
                    hq_code: this.hq_code.trim().toUpperCase(),
                    hq_email: this.hq_email,
                    hq_phone: this.hq_phone,
                    hq_country: this.hq_country || this.country,
                    hq_city: this.hq_city,
                    hq_street: this.hq_street,
                    hq_zip_code: this.hq_zip_code
                };

                // Update store (merge with existing to keep company_name from step1)
                this.$store.dispatch('updateAppConfig', hqConfig)

                // Combine data — build payload from merged store state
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
                    // Clear install session state so a future reinstall starts clean
                    sessionStorage.removeItem('melodi_install_state');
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
