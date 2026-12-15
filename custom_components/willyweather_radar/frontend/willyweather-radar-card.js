/**
 * WillyWeather Radar Card
 */

import { LitElement, html, css } from "https://unpkg.com/lit@3.1.0/index.js?module";

const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
// Esri basemaps are keyless and allow embedding; OSM blocks most embedded use.
const BASE_MAPS = {
  esri: { url: `${ESRI}/World_Street_Map/MapServer/tile/{z}/{y}/{x}`, attribution: "Tiles © Esri", maxZoom: 19 },
  esri_topo: { url: `${ESRI}/World_Topo_Map/MapServer/tile/{z}/{y}/{x}`, attribution: "Tiles © Esri", maxZoom: 19 },
  esri_gray: { url: `${ESRI}/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`, attribution: "Tiles © Esri", maxZoom: 16 },
  satellite: { url: `${ESRI}/World_Imagery/MapServer/tile/{z}/{y}/{x}`, attribution: "Tiles © Esri", maxZoom: 19 },
  osm: { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", attribution: "© OpenStreetMap contributors", subdomains: "abc", maxZoom: 19 },
};

class WillyWeatherRadarCard extends LitElement {
  constructor() {
    super();
    // Initialize state early
    this._isVisible = true;
    this._currentFrame = 0;
    this._timestamps = [];
    this._loading = false;
    this._currentMapType = null;
    this._frameCache = []; // Cache for preloaded radar frames
  }

  static getStubConfig() {
    return {
      zoom: 8,
      frames: 5,
      base_map: 'esri',
      latitude: null,
      longitude: null
    };
  }
  
  static getConfigElement() {
    return document.createElement("willyweather-radar-card-editor");
  }

  static getLayoutOptions() {
    return {
      grid_columns: 4,
      grid_rows: 6,
      grid_min_columns: 2,
      grid_max_columns: 4,
      grid_min_rows: 4,
      grid_max_rows: 10
    };
  }

  static get properties() {
    return {
      hass: { type: Object },
      config: { type: Object },
      _currentFrame: { type: Number, state: true },
      _timestamps: { type: Array, state: true },
      _loading: { type: Boolean, state: true },
      _isVisible: { type: Boolean, state: true }
    };
  }

  setConfig(config) {
    if (!config) {
      throw new Error("Invalid configuration");
    }
  
    const oldConfig = this.config;
    
    this.config = {
      ...config,  // Spread first to get all values
      zoom: config.zoom || 8,  // Then apply defaults only if missing
      frames: config.frames || 5,
      base_map: config.base_map || 'esri',
      latitude: config.latitude !== undefined ? config.latitude : null,
      longitude: config.longitude !== undefined ? config.longitude : null
    };
  
    // If this is a config update after initial load, handle zoom change
    if (oldConfig && this._map) {
      if (oldConfig.zoom !== this.config.zoom) {
        this._map.setZoom(this.config.zoom);
      }
    }
  }
  
  static get styles() {
    return css`
      :host {
        display: block;
        height: 100%;
      }

      ha-card {
        height: 100%;
        display: flex;
        flex-direction: column;
      }

      .card-content {
        flex: 1;
        padding: 0;
        position: relative;
        overflow: hidden;
      }

      #map {
        width: 100%;
        height: 100%;
        position: absolute;
        top: 0;
        left: 0;
      }

      .timestamp {
        position: absolute;
        bottom: 8px;
        left: 8px;
        background: rgba(255, 255, 255, 0.95);
        padding: 4px 10px;
        border-radius: 4px;
        font-size: 12px;
        font-weight: 500;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
        z-index: 1000;
        pointer-events: none;
      }

      .progress-bar {
        position: absolute;
        bottom: 8px;
        right: 8px;
        background: rgba(255, 255, 255, 0.95);
        padding: 8px 12px;
        border-radius: 4px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
        z-index: 1000;
        pointer-events: none;
        display: flex;
        gap: 4px;
        align-items: center;
      }

      .progress-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: rgba(0, 0, 0, 0.2);
        transition: background 0.3s ease;
      }

      .progress-dot.active {
        background: #1976D2;
      }

      .loading {
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        background: rgba(255, 255, 255, 0.95);
        padding: 12px 20px;
        border-radius: 8px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
        z-index: 1001;
      }

      .home-marker {
        width: 18px;
        height: 18px;
        border-radius: 50% 50% 50% 0;
        background: var(--primary-color, #03a9f4);
        border: 2px solid #fff;
        transform: rotate(-45deg);
        box-shadow: 0 0 4px rgba(0, 0, 0, 0.5);
      }
    `;
  }

  render() {
    return html`
      <ha-card>
        <div class="card-content">
          <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
          <div id="map"></div>
          
          ${this._loading ? html`<div class="loading">Loading...</div>` : ''}
          
          ${this._timestamps.length > 0 ? html`
            <div class="timestamp">
              ${this._formatTimestamp(this._timestamps[this._currentFrame])}
            </div>
            <div class="progress-bar">
              ${this._timestamps.map((_, index) => html`
                <div class="progress-dot ${index === this._currentFrame ? 'active' : ''}"></div>
              `)}
            </div>
          ` : ''}
        </div>
      </ha-card>
    `;
  }

  async firstUpdated() {
    await this._initialize();
  }

  async updated(changedProperties) {
    super.updated(changedProperties);
  
    // ONLY handle config changes, nothing else
    if (changedProperties.has('config')) {
      const oldConfig = changedProperties.get('config');
  
      if (!this._map) {
        // Map doesn't exist - initialize it
        console.log('Config changed, no map - initializing');
        await this._initialize();
      } else if (oldConfig) {
        // Map exists - check what changed
        console.log('Config changed, map exists - checking changes');
  
        let needsReload = false;

        // Check if zoom changed (no reload needed - national images are the same at all zoom levels)
        if (oldConfig.zoom !== this.config.zoom) {
          console.log('Zoom changed:', oldConfig.zoom, '->', this.config.zoom);
          this._map.setZoom(this.config.zoom);
          // needsReload = false; - national images don't change with zoom
        }

        // Check if frames changed
        if (oldConfig.frames !== this.config.frames) {
          console.log('Frames changed:', oldConfig.frames, '->', this.config.frames);
          needsReload = true;
        }
  
        // Check if lat/lng changed
        if (oldConfig.latitude !== this.config.latitude ||
            oldConfig.longitude !== this.config.longitude) {
          console.log('Location changed');
          const lat = this.config.latitude || this.hass?.states['zone.home']?.attributes?.latitude || -33.8688;
          const lng = this.config.longitude || this.hass?.states['zone.home']?.attributes?.longitude || 151.2093;
          this._map.setView([lat, lng]);
  
          // Update home marker position
          if (this._homeMarker) {
            this._homeMarker.setLatLng([lat, lng]);
          }
  
          needsReload = true;
        }
  
        // Reload timestamps if anything changed
        if (needsReload) {
          console.log('Config changed - reloading timestamps');
          // Give the map time to update
          await new Promise(resolve => setTimeout(resolve, 100));
          await this._loadTimestamps();
        }
      }
    }
  }
  
  async _initialize() {
    try {
      await this._loadLeaflet();
      await new Promise(resolve => setTimeout(resolve, 100));
  
      const mapElement = this.shadowRoot.getElementById('map');
  
      if (!mapElement) {
        console.error('Map element not found!');
        return;
      }
  
      // Check if map exists AND is still attached to DOM
      const mapNeedsInit = !this._map || 
                           !this._map.getContainer() || 
                           this._map.getContainer() !== mapElement;
  
      if (mapNeedsInit) {
        console.log('Map needs initialization:', 
          !this._map ? 'no map object' : 
          !this._map.getContainer() ? 'no container' : 
          'container mismatch');
  
        // Clean up old map completely
        if (this._map) {
          try {
            this._map.remove();
            console.log('Removed old map');
          } catch (e) {
            console.log('Error removing old map:', e);
          }
          this._map = null;
        }
  
        // Stop any existing intervals
        if (this._reloadInterval) {
          clearInterval(this._reloadInterval);
          this._reloadInterval = null;
        }
  
        if (this._animationInterval) {
          clearInterval(this._animationInterval);
          this._animationInterval = null;
        }
  
        // Clean the element
        if (mapElement._leaflet_id) {
          delete mapElement._leaflet_id;
          console.log('Cleared Leaflet ID from element');
        }
  
        // Initialize fresh
        this._initMap();
  
        if (!this._map) {
          console.error('Map initialization failed - _map is still null');
          this._loading = false;
          return;
        }
  
        // Force Leaflet to recalculate the map size
        setTimeout(() => {
          if (this._map) {
            this._map.invalidateSize();
            console.log('Map size invalidated');
          }
        }, 300);
  
        await this._startAutoUpdate();
        this._setupVisibilityObserver();
        this._setupPageVisibility();
      } else {
        console.log('Map already properly initialized and attached');
      }
    } catch (error) {
      console.error('Error in _initialize:', error);
      this._loading = false;
    }
  }
  
  async _loadLeaflet() {
    if (window.L) return;

    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
      script.onload = resolve;
      script.onerror = reject;
      document.head.appendChild(script);
    });
  }

  _initMap() {
    const mapElement = this.shadowRoot.getElementById('map');
    if (!mapElement) {
      console.error('No map element in _initMap');
      return;
    }
    
    // Use config lat/lng if provided, otherwise use home zone
    const homeZone = this.hass?.states['zone.home'];
    const lat = this.config.latitude || homeZone?.attributes?.latitude || -33.8688;
    const lng = this.config.longitude || homeZone?.attributes?.longitude || 151.2093;
  
    console.log('Creating Leaflet map at', lat, lng, 'zoom', this.config.zoom);
  
    try {
      this._map = L.map(mapElement, {
        zoomControl: true,
        attributionControl: true
      }).setView([lat, lng], this.config.zoom);
      
      console.log('Leaflet map created successfully');
    } catch (e) {
      if (e.message && e.message.includes('already initialized')) {
        console.warn('Map container already initialized, attempting to reuse');
        // Try to find existing map instance from Leaflet's internal registry
        if (window.L && window.L.DomUtil && mapElement._leaflet_id) {
          const mapId = mapElement._leaflet_id;
          // Try to get map from Leaflet's internal map registry
          // This is a hack but sometimes necessary
          console.log('Attempting to recover map from Leaflet registry, id:', mapId);
        }
        // Don't return - continue setup even if map exists
      } else {
        console.error('Error creating Leaflet map:', e);
        throw e;
      }
    }
  
    // Only add tiles and markers if we actually created a new map
    if (this._map && !this._map._container._leaflet_map) {
      const base = BASE_MAPS[this.config.base_map] || BASE_MAPS.esri;
      const tileOpts = { attribution: base.attribution, maxZoom: base.maxZoom };
      if (base.subdomains) tileOpts.subdomains = base.subdomains;
      L.tileLayer(base.url, tileOpts).addTo(this._map);
  
      // Add home marker
      const homeIcon = L.divIcon({
        html: '<div class="home-marker"></div>',
        className: '',
        iconSize: [18, 18],
        iconAnchor: [9, 18]
      });
  
      this._homeMarker = L.marker([lat, lng], { 
        icon: homeIcon,
        interactive: false,
        zIndexOffset: 1000
      }).addTo(this._map);
  
      setTimeout(() => this._map?.invalidateSize(), 200);

      // National radar images don't change with zoom/pan, so no need to reload on map interaction

      console.log('Map tiles and markers added');
    } else {
      console.log('Skipping tile/marker setup - map already configured');
    }
  }
  
  async _startAutoUpdate() {
    await this._loadTimestamps();
    
    this._startAnimation();

    this._reloadInterval = setInterval(() => this._loadTimestamps(), 300000);
  }

  _startAnimation() {
    // Clear any existing animation
    if (this._animationInterval) {
      clearInterval(this._animationInterval);
      this._animationInterval = null;
    }

    // Only start if card is visible
    if (!this._isVisible) {
      console.log('Skipping animation start - card not visible');
      return;
    }

    console.log('Starting animation');

    // Start new animation
    this._animationInterval = setInterval(() => {
      if (this._timestamps.length > 0 && this._isVisible) {
        this._currentFrame = (this._currentFrame + 1) % Math.min(this.config.frames, this._timestamps.length);
        this._updateRadar();
      }
    }, 1500);
  }

  _stopAnimation() {
    if (this._animationInterval) {
      clearInterval(this._animationInterval);
      this._animationInterval = null;
      console.log('Animation stopped');
    }
  }

  _setupVisibilityObserver() {
    // Use Intersection Observer to detect when card is visible
    this._intersectionObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            // Card is visible - resume animation
            console.log('Card visible - resuming animation');
            this._isVisible = true;
            if (this._timestamps.length > 0 && !this._animationInterval) {
              this._startAnimation();
            }
          } else {
            // Card is hidden - pause animation
            console.log('Card hidden - pausing animation');
            this._isVisible = false;
            this._stopAnimation();
          }
        });
      },
      {
        threshold: 0.1,
        rootMargin: '50px'
      }
    );

    // Observe the card element
    this._intersectionObserver.observe(this);
  }

  _setupPageVisibility() {
    // Pause animation when browser tab is hidden
    this._handleVisibilityChange = () => {
      if (document.hidden) {
        console.log('Tab hidden - pausing animation');
        this._stopAnimation();
      } else if (this._isVisible) {
        console.log('Tab visible - resuming animation');
        this._startAnimation();
      }
    };

    document.addEventListener('visibilitychange', this._handleVisibilityChange);
  }

  _getMapType(zoom) {
    // MUST MATCH SERVER LOGIC EXACTLY
    const zoomRadius = 5000 / Math.pow(2, zoom - 5);
    return zoomRadius > 160 ? 'radar' : 'regional-radar';
  }

  _clearFrameCache() {
    // Clean up cached frame blob URLs without removing visible overlay
    if (this._frameCache && this._frameCache.length > 0) {
      this._frameCache.forEach(frame => {
        if (frame && frame.imageUrl) {
          URL.revokeObjectURL(frame.imageUrl);
        }
      });
      this._frameCache = [];
    }
  }

  _clearAllOverlays() {
    // Remove ALL image overlays from the map
    if (this._map) {
      this._map.eachLayer((layer) => {
        if (layer instanceof L.ImageOverlay) {
          this._map.removeLayer(layer);
        }
      });
    }

    // Clear stored references
    this._overlay = null;

    // Clean up cached frame blob URLs
    this._clearFrameCache();

    // Clean up old single image URL (legacy)
    if (this._lastImageUrl) {
      URL.revokeObjectURL(this._lastImageUrl);
      this._lastImageUrl = null;
    }
  }

  async _loadTimestamps() {
    if (!this._map) return;
  
    try {
      // Cancel any pending requests
      if (this._abortController) {
        this._abortController.abort();
      }
      this._abortController = new AbortController();
      
      this._stopAnimation();
      this._loading = true;
  
      this._lockedCenter = this._map.getCenter();
      this._lockedZoom = this._map.getZoom();
  
      console.log(`Loading timestamps: center=(${this._lockedCenter.lat.toFixed(4)}, ${this._lockedCenter.lng.toFixed(4)}), zoom=${this._lockedZoom}`);
  
      const url = `/api/willyweather_radar/timestamps?lat=${this._lockedCenter.lat}&lng=${this._lockedCenter.lng}&zoom=${this._lockedZoom}&limit=${this.config.frames}`;
      const response = await this._authFetch(url, {
        signal: this._abortController.signal
      });
      
      if (!response.ok) throw new Error('Failed to load timestamps');
  
      const allTimestamps = await response.json();
      this._timestamps = allTimestamps.slice(-this.config.frames);
      this._currentFrame = 0;

      // Clear old cached frames but keep visible overlay for seamless transition
      this._clearFrameCache();

      // Preload all frames - first frame will seamlessly replace the old overlay
      await this._preloadAllFrames();

      this._startAnimation();
      
    } catch (error) {
      if (error.name === 'AbortError') {
        console.log('Request cancelled');
        return;
      }
      console.error('Error loading timestamps:', error);
      this._timestamps = [];
    } finally {
      this._loading = false;
    }
  }

  async _preloadAllFrames() {
    if (!this._map || this._timestamps.length === 0) return;

    console.log('Preloading all radar frames...');
    this._frameCache = [];

    const center = this._lockedCenter || this._map.getCenter();
    const zoom = this._lockedZoom || this._map.getZoom();

    let firstFrameDisplayed = false;

    // Fetch all frames in parallel for maximum speed
    const framePromises = this._timestamps.map(async (timestamp, index) => {
      try {
        const timestampParam = `&timestamp=${encodeURIComponent(timestamp)}`;
        const url = `/api/willyweather_radar/frame?lat=${center.lat}&lng=${center.lng}&zoom=${zoom}${timestampParam}`;

        const response = await this._authFetch(url);
        if (!response.ok) {
          console.error(`Failed to preload frame ${index}:`, response.status);
          return null;
        }

        const south = parseFloat(response.headers.get('X-Radar-Bounds-South'));
        const west = parseFloat(response.headers.get('X-Radar-Bounds-West'));
        const north = parseFloat(response.headers.get('X-Radar-Bounds-North'));
        const east = parseFloat(response.headers.get('X-Radar-Bounds-East'));

        if (isNaN(south) || isNaN(west) || isNaN(north) || isNaN(east)) {
          console.error(`Invalid bounds for frame ${index}`);
          return null;
        }

        const bounds = L.latLngBounds(
          L.latLng(south, west),
          L.latLng(north, east)
        );

        const blob = await response.blob();
        const imageUrl = URL.createObjectURL(blob);

        const frame = { imageUrl, bounds, timestamp, index };

        // Display the first frame immediately when it's ready
        if (index === 0 && !firstFrameDisplayed) {
          firstFrameDisplayed = true;
          this._frameCache[0] = frame;
          console.log('First frame ready - displaying immediately');
          await this._updateRadar();
        }

        return frame;
      } catch (error) {
        console.error(`Error preloading frame ${index}:`, error);
        return null;
      }
    });

    // Wait for all frames to load
    const frames = await Promise.all(framePromises);

    // Sort frames by index and filter out nulls
    this._frameCache = frames
      .filter(frame => frame !== null)
      .sort((a, b) => a.index - b.index)
      .map(({ imageUrl, bounds, timestamp }) => ({ imageUrl, bounds, timestamp }));

    console.log(`Preloaded ${this._frameCache.length}/${this._timestamps.length} frames successfully`);
  }

  async _updateRadar() {
    if (!this._map || this._frameCache.length === 0) return;

    try {
      // Get the cached frame data
      const cachedFrame = this._frameCache[this._currentFrame];

      if (!cachedFrame) {
        console.log('No cached frame available for current frame');
        return;
      }

      console.log(`Displaying cached frame ${this._currentFrame + 1}/${this._frameCache.length}: ${cachedFrame.timestamp}`);

      // Create new overlay from cached data
      const newOverlay = L.imageOverlay(cachedFrame.imageUrl, cachedFrame.bounds, {
        opacity: 0.7,
        interactive: false
      });

      // Wait for image to load before showing it
      await new Promise((resolve) => {
        const img = new Image();
        img.onload = resolve;
        img.onerror = resolve; // Resolve even on error to prevent hanging
        img.src = cachedFrame.imageUrl;
      });

      // Add new overlay to map FIRST
      newOverlay.addTo(this._map);

      // Small delay to ensure new overlay is rendered before removing old one
      await new Promise(resolve => setTimeout(resolve, 10));

      // NOW remove old overlay (new one is fully visible)
      if (this._overlay && this._overlay !== newOverlay) {
        this._map.removeLayer(this._overlay);
      }

      // Update reference (don't revoke blob URL - we need it for future frames)
      this._overlay = newOverlay;

      console.log('Cached radar overlay displayed successfully');

    } catch (error) {
      console.error('Error updating radar from cache:', error);
    }
  }
  
  async _authFetch(path, options = {}) {
    const auth = this.hass?.auth;
    if (auth?.expired) {
      await auth.refreshAccessToken();
    }
    const headers = { ...(options.headers || {}) };
    if (auth?.accessToken) {
      headers.authorization = `Bearer ${auth.accessToken}`;
    }
    return fetch(path, { ...options, headers });
  }

  _formatTimestamp(timestamp) {
    if (!timestamp) return '';
    
    // Parse UTC timestamp from server
    const date = new Date(timestamp + ' UTC');
    
    // Convert to local time and format
    return date.toLocaleString('en-AU', { 
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      hour: '2-digit', 
      minute: '2-digit',
      hour12: true,
      timeZone: 'Australia/Melbourne'
    });
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    
    // Cancel any pending requests
    if (this._abortController) {
      this._abortController.abort();
    }
    if (this._radarAbortController) {
      this._radarAbortController.abort();
    }
    
    // Clean up page visibility listener
    if (this._handleVisibilityChange) {
      document.removeEventListener('visibilitychange', this._handleVisibilityChange);
    }
    
    // Clean up intersection observer
    if (this._intersectionObserver) {
      this._intersectionObserver.disconnect();
      this._intersectionObserver = null;
    }
    
    this._stopAnimation();
    
    if (this._reloadInterval) {
      clearInterval(this._reloadInterval);
    }
    
    this._clearAllOverlays();
    
    if (this._map) {
      this._map.remove();
      this._map = null;
    }
  }
  
  getCardSize() {
    return 5;
  }
}

class WillyWeatherRadarCardEditor extends LitElement {
  static get properties() {
    return {
      hass: { type: Object },
      config: { type: Object }
    };
  }

  setConfig(config) {
    this.config = config;
  }

  static get styles() {
    return css`
      .option {
        padding: 16px 0;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
      }
      
      .option:last-child {
        border-bottom: none;
      }

      .option label {
        display: block;
        margin-bottom: 8px;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      
      .option .description {
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-bottom: 8px;
      }

      ha-textfield {
        width: 100%;
      }

      .base-map-select {
        width: 100%;
        padding: 8px;
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 4px;
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color);
        font-size: 14px;
      }
    `;
  }

  render() {
    if (!this.config) {
      return html``;
    }

    return html`
      <div class="option">
        <label>Initial Zoom Level</label>
        <div class="description">Zoom level from 1 (continent) to 15 (street level)</div>
        <ha-textfield
          type="number"
          .value=${this.config.zoom || 10}
          .min=${1}
          .max=${15}
          @input=${this._valueChanged}
          .configValue=${"zoom"}
        ></ha-textfield>
      </div>
      
      <div class="option">
        <label>Animation Frames</label>
        <div class="description">Number of radar frames to show (3-5 recommended)</div>
        <ha-textfield
          type="number"
          .value=${this.config.frames || 5}
          .min=${3}
          .max=${5}
          @input=${this._valueChanged}
          .configValue=${"frames"}
        ></ha-textfield>
      </div>

      <div class="option">
        <label>Base Map</label>
        <div class="description">Background map style</div>
        <select
          class="base-map-select"
          .value=${this.config.base_map || 'esri'}
          .configValue=${"base_map"}
          @change=${this._valueChanged}
        >
          <option value="esri">Streets (Esri)</option>
          <option value="esri_topo">Topographic (Esri)</option>
          <option value="esri_gray">Light Gray (Esri)</option>
          <option value="satellite">Satellite (Esri)</option>
          <option value="osm">OpenStreetMap</option>
        </select>
      </div>

      <div class="option">
        <label>Latitude (Optional)</label>
        <div class="description">Leave empty to use Home location</div>
        <ha-textfield
          type="number"
          step="0.0001"
          .value=${this.config.latitude || ''}
          @input=${this._valueChanged}
          .configValue=${"latitude"}
          placeholder="e.g. -37.8136"
        ></ha-textfield>
      </div>
      
      <div class="option">
        <label>Longitude (Optional)</label>
        <div class="description">Leave empty to use Home location</div>
        <ha-textfield
          type="number"
          step="0.0001"
          .value=${this.config.longitude || ''}
          @input=${this._valueChanged}
          .configValue=${"longitude"}
          placeholder="e.g. 144.9631"
        ></ha-textfield>
      </div>
    `;
  }

  _valueChanged(ev) {
    if (!this.config || !this.hass) {
      return;
    }

    const target = ev.target;
    const configValue = target.configValue;
    let value = target.value;
    
    // Parse numbers
    if (configValue === 'zoom' || configValue === 'frames') {
      value = parseInt(value);
    } else if (configValue === 'latitude' || configValue === 'longitude') {
      // Allow empty string for optional fields
      value = value === '' ? null : parseFloat(value);
    }

    if (this.config[configValue] === value) {
      return;
    }

    const newConfig = {
      ...this.config,
      [configValue]: value
    };

    const event = new CustomEvent("config-changed", {
      detail: { config: newConfig },
      bubbles: true,
      composed: true
    });
    this.dispatchEvent(event);
  }
}

customElements.define("willyweather-radar-card", WillyWeatherRadarCard);
customElements.define("willyweather-radar-card-editor", WillyWeatherRadarCardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "willyweather-radar-card",
  name: "WillyWeather Radar Card",
  description: "Australian weather radar with auto-animation"
});

console.info("%c WILLYWEATHER-RADAR-CARD %c 2.0.0 ", "color: white; background: #1976D2; font-weight: 700;", "color: white; background: #424242;");
