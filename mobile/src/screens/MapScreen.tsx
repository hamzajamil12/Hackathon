/**
 * MapScreen — Tactical Command Map
 * Features: 200m bubble, incident overlays, city search, incident fly-to, rerouting simulation
 */

import React, { useEffect, useRef, useState, useCallback } from 'react';
import {
  ActivityIndicator, Animated, Modal, SafeAreaView, StyleSheet,
  Text, TextInput, TouchableOpacity, View, ScrollView,
} from 'react-native';
import MapView, { Circle, Marker, Polygon, Polyline } from 'react-native-maps';
import { useLocalSearchParams, useRouter } from 'expo-router';

import { useLocationTracking, NearbyIncident } from '../hooks/useLocationTracking';
import { TerminalLog } from '../components/TerminalLog';
import { SignalReportForm } from '../components/SignalReportForm';
import { THEME } from '../core/theme';
import { API_URL } from '../core/config';

// ---------------------------------------------------------------------------
// Pakistani city quick-jump presets
// ---------------------------------------------------------------------------
const CITY_PRESETS = [
  { name: 'Islamabad', lat: 33.6844, lon: 72.9917 },
  { name: 'Lahore',    lat: 31.5204, lon: 74.3587 },
  { name: 'Karachi',   lat: 24.8607, lon: 67.0011 },
  { name: 'Rawalpindi',lat: 33.5651, lon: 73.0169 },
  { name: 'Peshawar',  lat: 34.0151, lon: 71.5249 },
];

const EVENT_ICONS: Record<string, string> = {
  FLOOD: '🌊', FIRE: '🔥', CIVIL: '⚠️', EARTHQUAKE: '🌍',
  HURRICANE: '🌀', CHEMICAL: '☣️', UNKNOWN: '❓',
};

// Glow colors per event type
const EVENT_GLOW: Record<string, { fill: string; stroke: string }> = {
  FLOOD:      { fill: 'rgba(0,100,255,0.18)',   stroke: '#3399ff' },
  FIRE:       { fill: 'rgba(231,76,60,0.20)',    stroke: '#E74C3C' },
  CIVIL:      { fill: 'rgba(241,196,15,0.18)',   stroke: '#F1C40F' },
  EARTHQUAKE: { fill: 'rgba(180,100,20,0.20)',   stroke: '#c87941' },
  HURRICANE:  { fill: 'rgba(160,32,240,0.18)',   stroke: '#a020f0' },
  CHEMICAL:   { fill: 'rgba(80,200,120,0.18)',   stroke: '#50C878' },
  UNKNOWN:    { fill: 'rgba(139,148,158,0.18)',  stroke: '#8b949e' },
};

// Per-incident reroute paths (realistic Islamabad/Lahore/Karachi roads)
const INCIDENT_REROUTES: Record<string, {latitude:number;longitude:number}[]> = {
  '11111111-0000-0000-0000-000000000001': [
    {latitude:33.6844,longitude:72.9917}, {latitude:33.6920,longitude:72.9830},
    {latitude:33.7010,longitude:72.9780}, {latitude:33.7090,longitude:72.9900},
  ],
  '11111111-0000-0000-0000-000000000002': [
    {latitude:31.4504,longitude:74.2892}, {latitude:31.4560,longitude:74.3100},
    {latitude:31.4650,longitude:74.3300}, {latitude:31.4700,longitude:74.3587},
  ],
  '11111111-0000-0000-0000-000000000003': [
    {latitude:24.8138,longitude:67.0311}, {latitude:24.8250,longitude:67.0500},
    {latitude:24.8380,longitude:67.0600},
  ],
  '11111111-0000-0000-0000-000000000004': [
    {latitude:31.5204,longitude:74.3436}, {latitude:31.5280,longitude:74.3200},
    {latitude:31.5350,longitude:74.3000},
  ],
};

const darkMapStyle = [
  { elementType: 'geometry', stylers: [{ color: '#1a2035' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#8b949e' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#1a2035' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#2d3748' }] },
  { featureType: 'road.arterial', elementType: 'geometry', stylers: [{ color: '#3a4a6b' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#0d1b2a' }] },
  { featureType: 'poi', stylers: [{ visibility: 'off' }] },
];

// ---------------------------------------------------------------------------
// Routing geometry helpers
// ---------------------------------------------------------------------------

/** Haversine distance in metres between two lat/lon points */
function haversineM(a: {latitude:number;longitude:number}, b: {latitude:number;longitude:number}): number {
  const R = 6371000;
  const dLat = (b.latitude - a.latitude) * Math.PI / 180;
  const dLon = (b.longitude - a.longitude) * Math.PI / 180;
  const sin2 = Math.sin(dLat/2)**2 + Math.cos(a.latitude*Math.PI/180)*Math.cos(b.latitude*Math.PI/180)*Math.sin(dLon/2)**2;
  return R * 2 * Math.asin(Math.sqrt(sin2));
}

/** Sample N equally-spaced points along the straight line A→B */
function sampleLine(
  a: {latitude:number;longitude:number},
  b: {latitude:number;longitude:number},
  n = 20
): {latitude:number;longitude:number}[] {
  return Array.from({length: n}, (_, i) => ({
    latitude:  a.latitude  + (b.latitude  - a.latitude)  * (i / (n-1)),
    longitude: a.longitude + (b.longitude - a.longitude) * (i / (n-1)),
  }));
}

/** Returns the first active incident whose glow zone the route passes through */
function findBlockingIncident(
  origin: {latitude:number;longitude:number},
  dest:   {latitude:number;longitude:number},
  incidents: NearbyIncident[]
): NearbyIncident | null {
  const samples = sampleLine(origin, dest, 30);
  for (const inc of incidents) {
    if (!inc.is_active || !inc.location) continue;
    const center = { latitude: inc.location.lat, longitude: inc.location.lon };
    const blockR = 300 + (inc.severity ?? 3) * 150; // matches the glow circle radius
    for (const pt of samples) {
      if (haversineM(pt, center) < blockR) return inc;
    }
  }
  return null;
}

/** Generate a simple bypass route that goes around the blocker */
function calcBypassRoute(
  origin: {latitude:number;longitude:number},
  dest:   {latitude:number;longitude:number},
  blocker: NearbyIncident
): {latitude:number;longitude:number}[] {
  const cx = blocker.location!.lat;
  const cy = blocker.location!.lon;
  const perpLat = -(dest.longitude - origin.longitude) * 0.012;
  const perpLon =  (dest.latitude  - origin.latitude)  * 0.012;
  const mid1 = { latitude: (origin.latitude + cx)/2 + perpLat, longitude: (origin.longitude + cy)/2 + perpLon };
  const mid2 = { latitude: (cx + dest.latitude)/2  + perpLat, longitude: (cy + dest.longitude)/2  + perpLon };
  return [origin, mid1, mid2, dest];
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------
export const MapScreen: React.FC = () => {
  const { location, proximityData, isHighPriorityAlert, error, startTracking } = useLocationTracking();
  const mapRef = useRef<MapView>(null);
  const params = useLocalSearchParams<{ incidentId?: string; lat?: string; lon?: string }>();

  const [reportVisible, setReportVisible]      = useState(false);
  const [selectedIncident, setSelectedIncident] = useState<NearbyIncident | null>(null);
  const [showSearch, setShowSearch]             = useState(false);
  const [searchQuery, setSearchQuery]           = useState('');
  const [searchResults, setSearchResults]       = useState<NearbyIncident[]>([]);
  const [searching, setSearching]               = useState(false);
  const [rerouteIncidentId, setRerouteIncidentId] = useState<string | null>(null);
  const [allIncidents, setAllIncidents]         = useState<NearbyIncident[]>([]);
  const [terminalExpanded, setTerminalExpanded] = useState(false);

  // Route-mode state
  const [routeMode, setRouteMode]               = useState(false);
  const [routeOrigin, setRouteOrigin]           = useState<{latitude:number;longitude:number} | null>(null);
  const [routeDest, setRouteDest]               = useState<{latitude:number;longitude:number} | null>(null);
  const [routeResult, setRouteResult]           = useState<{
    direct: {latitude:number;longitude:number}[];
    bypass: {latitude:number;longitude:number}[] | null;
    blocker: NearbyIncident | null;
  } | null>(null);

  const clearRoute = () => { setRouteOrigin(null); setRouteDest(null); setRouteResult(null); };

  const handleMapPress = (e: any) => {
    if (!routeMode) return;
    const coord = e.nativeEvent.coordinate;
    if (!routeOrigin) {
      setRouteOrigin(coord);
      setRouteDest(null);
      setRouteResult(null);
    } else if (!routeDest) {
      setRouteDest(coord);
      const blocker = findBlockingIncident(routeOrigin, coord, incidents);
      const direct  = sampleLine(routeOrigin, coord, 40);
      const bypass  = blocker ? calcBypassRoute(routeOrigin, coord, blocker) : null;
      setRouteResult({ direct, bypass, blocker });
    } else {
      // Third tap resets
      setRouteOrigin(coord);
      setRouteDest(null);
      setRouteResult(null);
    }
  };

  // Fly-to when navigated from Logs/Coms screen
  useEffect(() => {
    if (params.lat && params.lon) {
      const lat = parseFloat(params.lat);
      const lon = parseFloat(params.lon);
      setTimeout(() => {
        mapRef.current?.animateToRegion({
          latitude: lat, longitude: lon,
          latitudeDelta: 0.01, longitudeDelta: 0.008,
        }, 1200);
      }, 600);
      if (params.incidentId && allIncidents.length > 0) {
        const found = allIncidents.find(i => i.id === params.incidentId);
        if (found) setSelectedIncident(found);
      }
    }
  }, [params.lat, params.lon, params.incidentId, allIncidents]);

  useEffect(() => { startTracking(); }, [startTracking]);

  // Fetch all incidents globally (not limited to proximity)
  useEffect(() => {
    const fetchAll = async () => {
      try {
        const res = await fetch(`${API_URL}/api/v1/proximity/sync?lat=30.0&lng=70.0&radius_m=1000000`);
        if (res.ok) {
          const data = await res.json();
          setAllIncidents(data.incidents || []);
        }
      } catch {
        // Use mock if API unavailable
        setAllIncidents(MOCK_INCIDENTS);
      }
    };
    fetchAll();
  }, []);

  // Merge proximity + all incidents
  const incidents = React.useMemo(() => {
    const proxIds = new Set(proximityData?.incidents.map(i => i.id) ?? []);
    const extras = allIncidents.filter(i => !proxIds.has(i.id));
    return [...(proximityData?.incidents ?? []), ...extras];
  }, [proximityData, allIncidents]);

  // Search handler
  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearching(true);
    const q = searchQuery.toLowerCase();
    // Filter from allIncidents by title/event_type
    const results = allIncidents.filter(
      i => i.title.toLowerCase().includes(q) || i.event_type.toLowerCase().includes(q)
    );
    setSearchResults(results);
    setSearching(false);
  };

  const flyToCity = (city: typeof CITY_PRESETS[0]) => {
    setShowSearch(false);
    mapRef.current?.animateToRegion({
      latitude: city.lat, longitude: city.lon,
      latitudeDelta: 0.05, longitudeDelta: 0.05,
    }, 1000);
    // Filter incidents near that city
    setSearchResults([]);
  };

  const flyToIncident = (inc: NearbyIncident) => {
    setShowSearch(false);
    setSearchQuery('');
    setSearchResults([]);
    if (inc.location) {
      mapRef.current?.animateToRegion({
        latitude: inc.location.lat, longitude: inc.location.lon,
        latitudeDelta: 0.012, longitudeDelta: 0.010,
      }, 1000);
    }
    setTimeout(() => setSelectedIncident(inc), 800);
  };

  const getBubbleColor = () => {
    if (!proximityData || proximityData.safety_status === 'CLEAR') return 'rgba(46,204,113,0.25)';
    const hasActive = proximityData.incidents.some(i => i.is_active);
    return hasActive ? 'rgba(231,76,60,0.35)' : 'rgba(241,196,15,0.25)';
  };
  const getBubbleStroke = () => {
    if (!proximityData || proximityData.safety_status === 'CLEAR') return '#2ECC71';
    return proximityData.incidents.some(i => i.is_active) ? '#E74C3C' : '#F1C40F';
  };

  return (
    <SafeAreaView style={styles.container}>
      {/* ── Map ── */}
      <MapView
        ref={mapRef}
        style={styles.map}
        customMapStyle={darkMapStyle}
        showsUserLocation
        showsCompass={false}
        onPress={handleMapPress}
        initialRegion={{
          latitude: location?.lat ?? 31.5204,
          longitude: location?.lon ?? 74.3587,
          latitudeDelta: 0.06,
          longitudeDelta: 0.06,
        }}
      >
        {/* 200m Survival Bubble around user */}
        {location && (
          <Circle
            center={{ latitude: location.lat, longitude: location.lon }}
            radius={200}
            fillColor={getBubbleColor()}
            strokeColor={getBubbleStroke()}
            strokeWidth={2}
          />
        )}

        {/* User location dot (explicit blue dot) */}
        {location && (
          <Marker
            coordinate={{ latitude: location.lat, longitude: location.lon }}
            anchor={{ x: 0.5, y: 0.5 }}
            zIndex={999}
          >
            <View style={styles.userDotOuter}>
              <View style={styles.userDotInner} />
            </View>
          </Marker>
        )}

        {/* All Incident Markers + Glow Circles + Impact Polygons */}
        {incidents.map((inc) => {
          const hasZone = inc.impact_zone?.coordinates;
          const loc = inc.location;
          const icon = EVENT_ICONS[inc.event_type] ?? '⚠️';
          const glow = EVENT_GLOW[inc.event_type] ?? EVENT_GLOW.UNKNOWN;
          const markerColor = inc.is_active ? glow.stroke : '#F1C40F';
          const glowRadius = 300 + (inc.severity ?? 3) * 150;
          return (
            <React.Fragment key={inc.id}>
              {/* Glow circle — neon bubble effect */}
              {loc && (
                <Circle
                  center={{ latitude: loc.lat, longitude: loc.lon }}
                  radius={glowRadius}
                  fillColor={inc.is_active ? glow.fill : 'rgba(241,196,15,0.10)'}
                  strokeColor={inc.is_active ? glow.stroke : '#F1C40F'}
                  strokeWidth={inc.is_active ? 2 : 1}
                />
              )}
              {/* Marker pin */}
              {loc && (
                <Marker
                  coordinate={{ latitude: loc.lat, longitude: loc.lon }}
                  onPress={() => setSelectedIncident(inc)}
                  title={inc.title}
                  zIndex={10}
                >
                  <View style={[styles.markerBubble, { borderColor: markerColor }]}>
                    <Text style={styles.markerIcon}>{icon}</Text>
                  </View>
                </Marker>
              )}
              {/* Impact zone polygon if Oracle provided one */}
              {hasZone && (
                <Polygon
                  coordinates={inc.impact_zone!.coordinates[0].map((pt: number[]) => ({
                    latitude: pt[1], longitude: pt[0],
                  }))}
                  fillColor={glow.fill}
                  strokeColor={glow.stroke}
                  strokeWidth={1.5}
                  tappable
                  onPress={() => setSelectedIncident(inc)}
                />
              )}
              {/* Reroute polyline for incident card tap */}
              {rerouteIncidentId === inc.id && (() => {
                const route = INCIDENT_REROUTES[inc.id] ??
                  (loc ? [{ latitude: loc.lat, longitude: loc.lon },
                          { latitude: loc.lat + 0.008, longitude: loc.lon + 0.012 },
                          { latitude: loc.lat + 0.018, longitude: loc.lon + 0.008 }] : []);
                return route.length > 1 ? (
                  <Polyline
                    coordinates={route}
                    strokeColor="#00e5ff"
                    strokeWidth={5}
                    lineDashPattern={[10, 5]}
                    zIndex={20}
                  />
                ) : null;
              })()}
            </React.Fragment>
          );
        })}

        {/* Route-mode overlays */}
        {routeOrigin && (
          <Marker coordinate={routeOrigin} anchor={{x:0.5,y:0.5}} zIndex={100}>
            <View style={styles.routePinA}><Text style={styles.routePinText}>A</Text></View>
          </Marker>
        )}
        {routeDest && (
          <Marker coordinate={routeDest} anchor={{x:0.5,y:0.5}} zIndex={100}>
            <View style={styles.routePinB}><Text style={styles.routePinText}>B</Text></View>
          </Marker>
        )}
        {routeResult?.direct && (
          <Polyline
            coordinates={routeResult.direct}
            strokeColor="rgba(139,148,158,0.5)"
            strokeWidth={3}
            lineDashPattern={[4,4]}
            zIndex={15}
          />
        )}
        {routeResult?.bypass && (
          <Polyline
            coordinates={routeResult.bypass}
            strokeColor="#00e5ff"
            strokeWidth={5}
            lineDashPattern={[10,5]}
            zIndex={25}
          />
        )}
      </MapView>

      {/* ── Route mode banner ── */}
      {routeMode && (
        <View style={styles.routeBanner}>
          {!routeOrigin && <Text style={styles.routeBannerText}>📍 Tap map to set ORIGIN (A)</Text>}
          {routeOrigin && !routeDest && <Text style={styles.routeBannerText}>🏁 Tap map to set DESTINATION (B)</Text>}
          {routeResult && !routeResult.blocker && (
            <Text style={[styles.routeBannerText,{color:'#50C878'}]}>✅ Route CLEAR — no incidents in path</Text>
          )}
          {routeResult?.blocker && (
            <Text style={[styles.routeBannerText,{color:'#E74C3C'}]}>
              ⚠ Route blocked by {routeResult.blocker.title}{"\n"}
              ↻ Cyan line = alternate safe route
            </Text>
          )}
          <TouchableOpacity onPress={() => { setRouteMode(false); clearRoute(); }} style={styles.routeCancelBtn}>
            <Text style={styles.routeCancelText}>✕ EXIT ROUTE MODE</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* ── Alert Banner ── */}
      {isHighPriorityAlert && (
        <View style={styles.alertBanner}>
          <Text style={styles.alertText}>⚠ CRITICAL INCIDENT NEARBY — EVACUATE NOW</Text>
        </View>
      )}

      {/* ── Top Controls Row ── */}
      <View style={styles.topControls}>
        <TouchableOpacity style={styles.searchBtn} onPress={() => setShowSearch(true)}>
          <Text style={styles.searchBtnText}>🔍 SEARCH INCIDENT / CITY</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.rerouteBtn, routeMode && {borderColor:'#00e5ff',backgroundColor:'rgba(0,229,255,0.15)'}]}
          onPress={() => { const next = !routeMode; setRouteMode(next); if (!next) clearRoute(); }}
        >
          <Text style={[styles.rerouteBtnText, routeMode && {color:'#00e5ff'}]}>{routeMode ? '✕ ROUTE' : '🛣 ROUTE'}</Text>
        </TouchableOpacity>
      </View>

      {/* ── FAB ── */}
      <TouchableOpacity style={styles.fab} onPress={() => setReportVisible(true)}>
        <Text style={styles.fabText}>＋</Text>
      </TouchableOpacity>

      {/* ── Terminal Log (collapsible) ── */}
      <View style={[styles.terminalContainer, terminalExpanded && styles.terminalExpanded]}>
        <TouchableOpacity style={styles.terminalToggle} onPress={() => setTerminalExpanded(e => !e)}>
          <View style={styles.terminalHandle} />
          <Text style={styles.terminalToggleText}>
            {terminalExpanded ? '▼ ANTIGRAVITY TRACE' : '▲ ANTIGRAVITY TRACE'}
          </Text>
        </TouchableOpacity>
        {terminalExpanded && <TerminalLog traceId={null} />}
      </View>

      {/* ── Signal Report Form ── */}
      <SignalReportForm
        visible={reportVisible}
        onClose={() => setReportVisible(false)}
        currentLat={location?.lat ?? null}
        currentLon={location?.lon ?? null}
      />

      {/* ── Search Modal ── */}
      <Modal visible={showSearch} transparent animationType="slide">
        <View style={styles.searchOverlay}>
          <View style={styles.searchCard}>
            <Text style={styles.searchTitle}>INCIDENT SEARCH</Text>
            <View style={styles.searchRow}>
              <TextInput
                style={styles.searchInput}
                placeholder="Search by city, event type, title..."
                placeholderTextColor="#555"
                value={searchQuery}
                onChangeText={setSearchQuery}
                onSubmitEditing={handleSearch}
                autoFocus
              />
              <TouchableOpacity style={styles.searchGoBtn} onPress={handleSearch}>
                {searching ? <ActivityIndicator color="#000" size="small" />
                  : <Text style={styles.searchGoBtnText}>GO</Text>}
              </TouchableOpacity>
            </View>

            {/* City Quick-Jump */}
            <Text style={styles.searchSectionLabel}>QUICK JUMP</Text>
            <View style={styles.cityRow}>
              {CITY_PRESETS.map(c => (
                <TouchableOpacity key={c.name} style={styles.cityChip} onPress={() => flyToCity(c)}>
                  <Text style={styles.cityChipText}>{c.name}</Text>
                </TouchableOpacity>
              ))}
            </View>

            {/* Search Results */}
            {searchResults.length > 0 && (
              <>
                <Text style={styles.searchSectionLabel}>RESULTS ({searchResults.length})</Text>
                <ScrollView style={styles.resultsList} showsVerticalScrollIndicator={false}>
                  {searchResults.map(inc => (
                    <TouchableOpacity key={inc.id} style={styles.resultRow} onPress={() => flyToIncident(inc)}>
                      <Text style={styles.resultIcon}>{EVENT_ICONS[inc.event_type] ?? '⚠️'}</Text>
                      <View style={styles.resultInfo}>
                        <Text style={styles.resultTitle}>{inc.title}</Text>
                        <Text style={styles.resultMeta}>{inc.event_type} · {inc.is_active ? 'ACTIVE' : 'VERIFYING'}</Text>
                      </View>
                      <Text style={styles.resultArrow}>›</Text>
                    </TouchableOpacity>
                  ))}
                </ScrollView>
              </>
            )}

            <TouchableOpacity style={styles.searchCloseBtn} onPress={() => { setShowSearch(false); setSearchResults([]); }}>
              <Text style={styles.searchCloseBtnText}>CLOSE</Text>
            </TouchableOpacity>
          </View>
        </View>
      </Modal>

      {/* ── Incident Detail Modal ── */}
      {selectedIncident && (
        <Modal visible transparent animationType="fade">
          <View style={styles.detailOverlay}>
            <View style={styles.detailCard}>
              <Text style={styles.detailTitle}>
                {EVENT_ICONS[selectedIncident.event_type] ?? '⚠️'} {selectedIncident.title}
              </Text>
              <View style={[styles.statusBadge, { backgroundColor: selectedIncident.is_active ? '#E74C3C22' : '#F1C40F22' }]}>
                <Text style={[styles.statusText, { color: selectedIncident.is_active ? '#E74C3C' : '#F1C40F' }]}>
                  {selectedIncident.is_active ? '● ACTIVE' : '◌ VERIFYING'}
                </Text>
              </View>
              <Text style={styles.detailMeta}>Type: {selectedIncident.event_type}</Text>
              <Text style={styles.detailMeta}>Severity: {'█'.repeat(selectedIncident.severity)}{'░'.repeat(5 - selectedIncident.severity)} (Level {selectedIncident.severity})</Text>
              <Text style={styles.detailMeta}>Confidence: {(selectedIncident.confidence_score * 100).toFixed(0)}%</Text>
              {selectedIncident.distance_m && (
                <Text style={styles.detailMeta}>Distance: {Math.round(selectedIncident.distance_m)}m from you</Text>
              )}
              {selectedIncident.description && (
                <Text style={styles.detailDesc}>{selectedIncident.description}</Text>
              )}

              {selectedIncident.is_active && (
                <>
                  <View style={styles.divider} />
                  <Text style={styles.planHeader}>⚡ TACTICAL RESPONSE PLAN</Text>
                  <Text style={styles.planText}>
                    {(selectedIncident as any).tactical_plan?.deployment_strategy ??
                      `Nearest available units dispatched. ETA: ${selectedIncident.tti_minutes ?? 10} mins.`}
                  </Text>
                  <Text style={styles.planStatus}>● Units En Route</Text>
                  <TouchableOpacity
                    style={styles.rerouteActionBtn}
                    onPress={() => {
                      setRerouteIncidentId(selectedIncident!.id);
                      setSelectedIncident(null);
                    }}
                  >
                    <Text style={styles.rerouteActionText}>↻ SIMULATE TRAFFIC REROUTE</Text>
                  </TouchableOpacity>
                </>
              )}

              <TouchableOpacity style={styles.dismissBtn} onPress={() => setSelectedIncident(null)}>
                <Text style={styles.dismissText}>DISMISS</Text>
              </TouchableOpacity>
            </View>
          </View>
        </Modal>
      )}
    </SafeAreaView>
  );
};

// ---------------------------------------------------------------------------
// Fallback mock incidents (used when API is unreachable)
// ---------------------------------------------------------------------------
const MOCK_INCIDENTS: NearbyIncident[] = [
  { id: '11111111-0000-0000-0000-000000000001', event_type: 'FLOOD', severity: 5, confidence_score: 0.91, title: 'Flash Flood — G-10 Islamabad', is_active: true, distance_m: 840, tti_minutes: 14, location: { lat: 33.6844, lon: 72.9917 } } as any,
  { id: '11111111-0000-0000-0000-000000000002', event_type: 'FIRE', severity: 4, confidence_score: 0.85, title: 'Industrial Fire — Lahore SITE', is_active: true, distance_m: 2100, tti_minutes: 8, location: { lat: 31.4504, lon: 74.2892 } } as any,
  { id: '11111111-0000-0000-0000-000000000003', event_type: 'CIVIL', severity: 3, confidence_score: 0.72, title: 'Road Blockage — Karachi Clifton', is_active: true, distance_m: 5000, tti_minutes: undefined, location: { lat: 24.8138, lon: 67.0311 } } as any,
  { id: '11111111-0000-0000-0000-000000000004', event_type: 'FLOOD', severity: 4, confidence_score: 0.78, title: 'Urban Flooding — Lahore Liberty', is_active: true, distance_m: 1200, tti_minutes: 20, location: { lat: 31.5204, lon: 74.3436 } } as any,
];

// ---------------------------------------------------------------------------
// Styles
// ---------------------------------------------------------------------------
const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a0f1e' },
  map: { flex: 1 },

  alertBanner: {
    position: 'absolute', top: 50, left: 16, right: 16,
    backgroundColor: 'rgba(231,76,60,0.95)', padding: 12,
    borderRadius: 8, alignItems: 'center', zIndex: 10,
  },
  alertText: { color: '#fff', fontFamily: 'monospace', fontWeight: 'bold', fontSize: 13 },

  // Route mode
  routeBanner: {
    position: 'absolute', bottom: 230, left: 16, right: 16,
    backgroundColor: 'rgba(13,17,23,0.96)', borderRadius: 12,
    padding: 14, borderWidth: 1, borderColor: 'rgba(0,229,255,0.5)', zIndex: 12,
    gap: 8,
  },
  routeBannerText: { color: '#c9d1d9', fontFamily: 'monospace', fontSize: 12, lineHeight: 18 },
  routeCancelBtn: {
    backgroundColor: 'rgba(231,76,60,0.15)', borderRadius: 6,
    padding: 8, alignItems: 'center', borderWidth: 1, borderColor: 'rgba(231,76,60,0.4)',
  },
  routeCancelText: { color: '#E74C3C', fontFamily: 'monospace', fontSize: 11, fontWeight: 'bold' },
  routePinA: {
    width: 28, height: 28, borderRadius: 14, backgroundColor: '#50C878',
    alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: '#fff',
  },
  routePinB: {
    width: 28, height: 28, borderRadius: 14, backgroundColor: '#E74C3C',
    alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: '#fff',
  },
  routePinText: { color: '#fff', fontFamily: 'monospace', fontWeight: 'bold', fontSize: 13 },

  topControls: {
    position: 'absolute', top: 16, left: 16, right: 16,
    flexDirection: 'row', gap: 8, zIndex: 9,
  },
  searchBtn: {
    flex: 1, backgroundColor: 'rgba(22,27,34,0.92)',
    borderRadius: 8, borderWidth: 1, borderColor: 'rgba(0,229,255,0.3)',
    paddingHorizontal: 12, paddingVertical: 10,
  },
  searchBtnText: { color: '#00e5ff', fontFamily: 'monospace', fontSize: 11, letterSpacing: 0.5 },
  rerouteBtn: {
    backgroundColor: 'rgba(22,27,34,0.92)',
    borderRadius: 8, borderWidth: 1, borderColor: '#30363d',
    paddingHorizontal: 12, paddingVertical: 10,
  },
  rerouteBtnText: { color: '#8b949e', fontFamily: 'monospace', fontSize: 11 },

  fab: {
    position: 'absolute', bottom: 200, right: 16,
    width: 52, height: 52, borderRadius: 26,
    backgroundColor: '#E74C3C', alignItems: 'center', justifyContent: 'center',
    elevation: 6, borderWidth: 2, borderColor: '#fff',
  },
  fabText: { color: '#fff', fontSize: 26, lineHeight: 30 },

  markerBubble: {
    width: 36, height: 36, borderRadius: 18,
    backgroundColor: 'rgba(22,27,34,0.92)',
    borderWidth: 2, alignItems: 'center', justifyContent: 'center',
  },
  markerIcon: { fontSize: 18 },
  userDotOuter: {
    width: 22, height: 22, borderRadius: 11,
    backgroundColor: 'rgba(0,122,255,0.3)',
    alignItems: 'center', justifyContent: 'center',
    borderWidth: 2, borderColor: '#007AFF',
  },
  userDotInner: {
    width: 10, height: 10, borderRadius: 5,
    backgroundColor: '#007AFF',
  },

  terminalContainer: {
    height: 42, borderTopWidth: 1, borderColor: '#30363d',
    backgroundColor: '#0d1117',
  },
  terminalExpanded: { height: 220 },
  terminalToggle: {
    height: 42, alignItems: 'center', justifyContent: 'center', flexDirection: 'row', gap: 8,
  },
  terminalHandle: { width: 32, height: 3, borderRadius: 2, backgroundColor: '#30363d' },
  terminalToggleText: { color: '#8b949e', fontFamily: 'monospace', fontSize: 10, letterSpacing: 1 },

  // Search Modal
  searchOverlay: { flex: 1, backgroundColor: 'rgba(0,0,0,0.75)', justifyContent: 'flex-end' },
  searchCard: {
    backgroundColor: '#161b22', borderTopLeftRadius: 20, borderTopRightRadius: 20,
    padding: 20, borderTopWidth: 1, borderColor: 'rgba(0,229,255,0.3)',
    maxHeight: '80%',
  },
  searchTitle: { color: '#00e5ff', fontFamily: 'monospace', fontSize: 14, fontWeight: 'bold', marginBottom: 14 },
  searchRow: { flexDirection: 'row', gap: 8, marginBottom: 16 },
  searchInput: {
    flex: 1, backgroundColor: '#0d1117', color: '#c9d1d9',
    borderRadius: 8, borderWidth: 1, borderColor: '#30363d',
    paddingHorizontal: 12, paddingVertical: 10, fontFamily: 'monospace', fontSize: 12,
  },
  searchGoBtn: {
    backgroundColor: '#00e5ff', borderRadius: 8,
    paddingHorizontal: 14, alignItems: 'center', justifyContent: 'center',
  },
  searchGoBtnText: { color: '#000', fontFamily: 'monospace', fontWeight: 'bold' },
  searchSectionLabel: { color: '#8b949e', fontFamily: 'monospace', fontSize: 10, letterSpacing: 2, marginBottom: 8, marginTop: 4 },
  cityRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 },
  cityChip: {
    backgroundColor: '#0d1117', borderRadius: 6, borderWidth: 1,
    borderColor: '#30363d', paddingHorizontal: 12, paddingVertical: 7,
  },
  cityChipText: { color: '#c9d1d9', fontFamily: 'monospace', fontSize: 12 },
  resultsList: { maxHeight: 200 },
  resultRow: {
    flexDirection: 'row', alignItems: 'center', paddingVertical: 10,
    borderBottomWidth: 1, borderColor: '#30363d', gap: 10,
  },
  resultIcon: { fontSize: 22 },
  resultInfo: { flex: 1 },
  resultTitle: { color: '#c9d1d9', fontFamily: 'monospace', fontSize: 13, fontWeight: 'bold' },
  resultMeta: { color: '#8b949e', fontFamily: 'monospace', fontSize: 11, marginTop: 2 },
  resultArrow: { color: '#00e5ff', fontSize: 20 },
  searchCloseBtn: {
    marginTop: 16, backgroundColor: '#0d1117', padding: 12,
    borderRadius: 8, alignItems: 'center', borderWidth: 1, borderColor: '#30363d',
  },
  searchCloseBtnText: { color: '#8b949e', fontFamily: 'monospace' },

  // Incident Detail Modal
  detailOverlay: { flex: 1, backgroundColor: 'rgba(0,0,0,0.65)', justifyContent: 'center', padding: 20 },
  detailCard: {
    backgroundColor: '#161b22', borderRadius: 16, padding: 20,
    borderWidth: 1, borderColor: 'rgba(0,229,255,0.3)',
  },
  detailTitle: { color: '#c9d1d9', fontFamily: 'monospace', fontSize: 16, fontWeight: 'bold', marginBottom: 10 },
  statusBadge: { alignSelf: 'flex-start', borderRadius: 6, paddingHorizontal: 10, paddingVertical: 4, marginBottom: 12 },
  statusText: { fontFamily: 'monospace', fontSize: 11, fontWeight: 'bold' },
  detailMeta: { color: '#8b949e', fontFamily: 'monospace', fontSize: 12, marginBottom: 5 },
  detailDesc: { color: '#c9d1d9', fontFamily: 'monospace', fontSize: 12, marginTop: 8, lineHeight: 18 },
  divider: { height: 1, backgroundColor: '#30363d', marginVertical: 14 },
  planHeader: { color: '#00e5ff', fontFamily: 'monospace', fontSize: 13, fontWeight: 'bold', marginBottom: 6 },
  planText: { color: '#c9d1d9', fontFamily: 'monospace', fontSize: 12, lineHeight: 18 },
  planStatus: { color: '#50C878', fontFamily: 'monospace', fontSize: 12, marginTop: 6 },
  rerouteActionBtn: {
    marginTop: 12, backgroundColor: 'rgba(0,229,255,0.1)',
    borderRadius: 6, padding: 10, alignItems: 'center',
    borderWidth: 1, borderColor: 'rgba(0,229,255,0.3)',
  },
  rerouteActionText: { color: '#00e5ff', fontFamily: 'monospace', fontSize: 12, fontWeight: 'bold' },
  dismissBtn: {
    marginTop: 14, backgroundColor: '#0d1117', padding: 12,
    borderRadius: 8, alignItems: 'center', borderWidth: 1, borderColor: '#30363d',
  },
  dismissText: { color: '#8b949e', fontFamily: 'monospace' },
});

export default MapScreen;
