const t={name:"MelodiGeoCascade",delimiters:["[[","]]"],props:{countryId:{type:String,default:""},regionId:{type:[String,Number],default:""},cityId:{type:String,default:""},zoneId:{type:[String,Number],default:""},disabled:{type:Boolean,default:!1}},data(){return{selectedCountry:this.countryId||"",selectedRegion:this.regionId||"",selectedCity:this.cityId||"",selectedZone:this.zoneId||"",countries:[],regions:[],cities:[],zones:[],loadingCountries:!1,loadingRegions:!1,loadingCities:!1,loadingZones:!1}},watch:{countryId(e){e!==this.selectedCountry&&(this.selectedCountry=e,this.loadRegions(e))},regionId(e){e!==this.selectedRegion&&(this.selectedRegion=e,this.loadCities(e))},cityId(e){this.selectedCity=e},zoneId(e){this.selectedZone=e}},methods:{async loadCountries(){this.loadingCountries=!0;try{const e=await window.melodi.api.get("/api/base/geo/countries");e&&e.data&&e.data.data&&(this.countries=e.data.data)}catch(e){console.warn("Erreur chargement pays",e)}finally{this.loadingCountries=!1}},async loadZones(){this.loadingZones=!0;try{const e=await window.melodi.api.get("/api/base/geo/zones");e&&e.data&&e.data.data&&(this.zones=e.data.data)}catch(e){console.warn("Erreur chargement zones",e)}finally{this.loadingZones=!1}},async loadRegions(e){if(this.regions=[],this.cities=[],!!e){this.loadingRegions=!0;try{const i=await window.melodi.api.get(`/api/base/geo/countries/${encodeURIComponent(e)}/regions`);i&&i.data&&i.data.data&&(this.regions=i.data.data)}catch(i){console.warn("Erreur chargement r\xE9gions",i)}finally{this.loadingRegions=!1}}},async loadCities(e){if(this.cities=[],!!e){this.loadingCities=!0;try{const i=await window.melodi.api.get(`/api/base/geo/regions/${encodeURIComponent(e)}/cities`);i&&i.data&&i.data.data&&(this.cities=i.data.data)}catch(i){console.warn("Erreur chargement villes",i)}finally{this.loadingCities=!1}}},onCountryChange(){this.selectedRegion="",this.selectedCity="",this.loadRegions(this.selectedCountry),this.emitChange()},onRegionChange(){this.selectedCity="",this.loadCities(this.selectedRegion),this.emitChange()},onCityChange(){this.emitChange()},onZoneChange(){this.emitChange()},emitChange(){const e={country_id:this.selectedCountry,region_id:this.selectedRegion,city_id:this.selectedCity,zone_id:this.selectedZone};typeof this.$emit=="function"&&this.$emit("change",e)}},mounted(){this.loadCountries(),this.loadZones(),this.selectedCountry&&this.loadRegions(this.selectedCountry),this.selectedRegion&&this.loadCities(this.selectedRegion)},template:`
    <div class="melodi-geo-cascade row g-3">
      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Pays</label>
        <select class="ds-input w-100" v-model="selectedCountry" :disabled="disabled || loadingCountries" @change="onCountryChange">
          <option value="">-- S\xE9lectionner un pays --</option>
          <option v-for="c in countries" :key="c.code_iso" :value="c.code_iso">
            [[ c.name ]] ([[ c.code_iso ]])
          </option>
        </select>
      </div>

      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">R\xE9gion</label>
        <select class="ds-input w-100" v-model="selectedRegion" :disabled="disabled || !selectedCountry || loadingRegions" @change="onRegionChange">
          <option value="">-- S\xE9lectionner une r\xE9gion --</option>
          <option v-for="r in regions" :key="r.id" :value="r.id">
            [[ r.name ]]
          </option>
        </select>
      </div>

      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Ville</label>
        <select class="ds-input w-100" v-model="selectedCity" :disabled="disabled || !selectedRegion || loadingCities" @change="onCityChange">
          <option value="">-- S\xE9lectionner une ville --</option>
          <option v-for="ci in cities" :key="ci.id" :value="ci.id">
            [[ ci.name ]]
          </option>
        </select>
      </div>

      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Zone Commerciale</label>
        <select class="ds-input w-100" v-model="selectedZone" :disabled="disabled || loadingZones" @change="onZoneChange">
          <option value="">-- Aucune zone --</option>
          <option v-for="z in zones" :key="z.id" :value="z.id">
            [[ z.name ]]
          </option>
        </select>
      </div>
    </div>
  `};export{t as MelodiGeoCascade};
//# sourceMappingURL=melodi-geo-cascade.js.map
