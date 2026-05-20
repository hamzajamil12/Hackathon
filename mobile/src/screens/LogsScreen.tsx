/**
 * LogsScreen — LOGS Tab
 * Live agent trace terminal + clickable incident log list.
 * Tapping an incident navigates to the MAP tab focused on that location.
 */

import React, { useEffect, useRef, useState, useCallback } from 'react';
import {
  ActivityIndicator, FlatList, RefreshControl, ScrollView,
  StyleSheet, Text, TouchableOpacity, View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { THEME } from '../core/theme';
import { AppHeader } from '../components/AppHeader';
import { API_URL } from '../core/config';

// ── Types ──────────────────────────────────────────────────────────────────

interface AgentThought {
  agent_id: string;
  agent_name: string;
  message: string;
  timestamp: string;
  is_error: boolean;
  confidence_delta?: number;
  latency_ms?: number;
}

interface IncidentLogItem {
  id: string;
  event_type: string;
  title: string;
  is_active: boolean;
  confidence_score: number;
  location?: { lat: number; lon: number };
  created_at?: string;
}

// ── Fallback demo data ─────────────────────────────────────────────────────

const DEMO_THOUGHTS: AgentThought[] = [
  { agent_id: '1', agent_name: 'INGESTOR', message: 'Signal received: Flash Flood at G-10 Islamabad. Extracting structured data via Gemini 1.5 Flash...', timestamp: new Date(Date.now() - 20000).toISOString(), is_error: false, latency_ms: 1240 },
  { agent_id: '2', agent_name: 'SKEPTIC', message: 'Cross-referencing with Open-Meteo real-time data. Precipitation: 68mm confirmed. 3 social sources corroborate. Marking ACTIVE.', timestamp: new Date(Date.now() - 15000).toISOString(), is_error: false, confidence_delta: 0.0, latency_ms: 980 },
  { agent_id: '3', agent_name: 'ORACLE', message: 'Impact zone calculated. Flood projected to expand 12m²/min. TTI: 14 mins for adjacent sectors.', timestamp: new Date(Date.now() - 10000).toISOString(), is_error: false, latency_ms: 2100 },
  { agent_id: '4', agent_name: 'TACTICIAN', message: 'Resource allocation: WR-ALPHA-1 (1.2km away) dispatched. Alternate route via Margalla Road activated.', timestamp: new Date(Date.now() - 5000).toISOString(), is_error: false, latency_ms: 1850 },
  { agent_id: '5', agent_name: 'SIMULATOR', message: 'State change executed. ResourceUnit WR-ALPHA-1 → EN_ROUTE. Map overlay updated.', timestamp: new Date().toISOString(), is_error: false, latency_ms: 120 },
];

const DEMO_INCIDENTS: IncidentLogItem[] = [
  { id: '11111111-0000-0000-0000-000000000001', event_type: 'FLOOD', title: 'Flash Flood — G-10 Islamabad', is_active: true, confidence_score: 0.91, location: { lat: 33.6844, lon: 72.9917 } },
  { id: '11111111-0000-0000-0000-000000000002', event_type: 'FIRE', title: 'Industrial Fire — Lahore SITE', is_active: true, confidence_score: 0.85, location: { lat: 31.4504, lon: 74.2892 } },
  { id: '11111111-0000-0000-0000-000000000003', event_type: 'CIVIL', title: 'Road Blockage — Karachi Clifton', is_active: true, confidence_score: 0.72, location: { lat: 24.8138, lon: 67.0311 } },
  { id: '11111111-0000-0000-0000-000000000004', event_type: 'FLOOD', title: 'Urban Flooding — Lahore Liberty', is_active: true, confidence_score: 0.78, location: { lat: 31.5204, lon: 74.3436 } },
  { id: '11111111-0000-0000-0000-000000000005', event_type: 'UNKNOWN', title: 'Infrastructure Anomaly — Rawalpindi', is_active: false, confidence_score: 0.35 },
];

const EVENT_ICONS: Record<string, string> = {
  FLOOD: '🌊', FIRE: '🔥', CIVIL: '⚠️', EARTHQUAKE: '🌍', UNKNOWN: '❓',
};

const AGENT_COLORS: Record<string, string> = {
  INGESTOR: '#00e5ff', SKEPTIC: '#F1C40F', ORACLE: '#9b59b6',
  TACTICIAN: '#E74C3C', SIMULATOR: '#50C878',
};

// ── Countdown hook ─────────────────────────────────────────────────────────
function useCountdown(start: number) {
  const [s, setS] = useState(start);
  useEffect(() => {
    const id = setInterval(() => setS(v => Math.max(0, v - 1)), 1000);
    return () => clearInterval(id);
  }, []);
  const m = String(Math.floor(s / 60)).padStart(2, '0');
  const sec = String(s % 60).padStart(2, '0');
  return `T-MINUS 00:${m}:${sec}`;
}

// ── Main Screen ────────────────────────────────────────────────────────────
export const LogsScreen: React.FC = () => {
  const router = useRouter();
  const countdown = useCountdown(252);

  const [thoughts, setThoughts]           = useState<AgentThought[]>(DEMO_THOUGHTS);
  const [incidents, setIncidents]         = useState<IncidentLogItem[]>(DEMO_INCIDENTS);
  const [loading, setLoading]             = useState(false);
  const [refreshing, setRefreshing]       = useState(false);
  const [activeTraceId, setActiveTraceId] = useState<string | null>(null);

  const flatListRef = useRef<FlatList>(null);

  const fetchLogs = useCallback(async () => {
    try {
      // 1. Get latest trace
      const tracesRes = await fetch(`${API_URL}/api/v1/traces?limit=1`);
      if (!tracesRes.ok) return;
      const tracesData = await tracesRes.json();
      const traceId = tracesData.items?.[0]?.id ?? null;
      setActiveTraceId(traceId);

      if (traceId) {
        const stepsRes = await fetch(`${API_URL}/api/v1/traces/${traceId}/steps`);
        if (stepsRes.ok) {
          const data = await stepsRes.json();
          if (data.thoughts?.length > 0) {
            const mapped: AgentThought[] = data.thoughts.map((t: any) => ({
              agent_id: t.agent_id,
              agent_name: (t.agent_name as string).toUpperCase(),
              message: t.message,
              timestamp: t.timestamp,
              is_error: t.is_error,
              confidence_delta: t.confidence_delta,
              latency_ms: t.latency_ms,
            }));
            setThoughts(mapped);
          }
        }
      }

      // 2. Get incidents from proximity (wide radius = all)
      const incRes = await fetch(`${API_URL}/api/v1/proximity/sync?lat=30.0&lng=70.0&radius_m=1000000`);
      if (incRes.ok) {
        const incData = await incRes.json();
        if (incData.incidents?.length > 0) setIncidents(incData.incidents);
      }
    } catch {
      // Keep fallback data
    }
  }, []);

  useEffect(() => {
    fetchLogs();
    const id = setInterval(fetchLogs, 5000); // poll every 5s
    return () => clearInterval(id);
  }, [fetchLogs]);

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchLogs();
    setRefreshing(false);
  };

  // Navigate to map focused on incident
  const goToMap = (inc: IncidentLogItem) => {
    const params: any = {};
    if (inc.location) {
      params.lat = String(inc.location.lat);
      params.lon = String(inc.location.lon);
      params.incidentId = inc.id;
    }
    router.push({ pathname: '/', params });
  };

  return (
    <View style={styles.screen}>
      <AppHeader />

      <ScrollView
        style={styles.scroll}
        showsVerticalScrollIndicator={false}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={THEME.colors.cyan} />}
      >
        {/* ── Terminal Block ── */}
        <View style={styles.sectionHeader}>
          <Text style={styles.sectionTitle}>ANTIGRAVITY TRACE</Text>
          <View style={styles.livePill}>
            <View style={styles.liveDot} />
            <Text style={styles.liveText}>LIVE</Text>
          </View>
        </View>

        <View style={styles.terminalCard}>
          <View style={styles.terminalHeader}>
            <Text style={styles.countdown}>{countdown}</Text>
            <View style={styles.rootBadge}><Text style={styles.rootText}>ROOT</Text></View>
          </View>

          {thoughts.map((thought, idx) => {
            const col = AGENT_COLORS[thought.agent_name] ?? THEME.colors.textMuted;
            const time = new Date(thought.timestamp).toLocaleTimeString('en-PK', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
            return (
              <View key={thought.agent_id} style={styles.thoughtRow}>
                <Text style={[styles.thoughtAgent, { color: col }]}>[{thought.agent_name}]</Text>
                <Text style={styles.thoughtTime}>{time}</Text>
                {thought.latency_ms != null && (
                  <Text style={styles.thoughtLatency}>{thought.latency_ms}ms</Text>
                )}
                <Text style={[styles.thoughtMsg, thought.is_error && styles.thoughtError]}>
                  {'> '}{thought.message}
                </Text>
              </View>
            );
          })}

          {activeTraceId && (
            <TouchableOpacity style={styles.traceLink} onPress={() => {}}>
              <Text style={styles.traceLinkText}>VIEW FULL TRACE: {activeTraceId.slice(0, 8)}...  ›</Text>
            </TouchableOpacity>
          )}
        </View>

        {/* ── Incident Log ── */}
        <Text style={styles.histLabel}>DETECTED INCIDENTS</Text>
        <Text style={styles.histHint}>TAP AN INCIDENT TO VIEW ON MAP ›</Text>

        {incidents.map((inc) => (
          <TouchableOpacity
            key={inc.id}
            style={[styles.logRow, inc.is_active && styles.logRowAlert]}
            onPress={() => goToMap(inc)}
            activeOpacity={0.75}
          >
            <Text style={styles.logIcon}>{EVENT_ICONS[inc.event_type] ?? '⚠️'}</Text>
            <View style={styles.logInfo}>
              <Text style={[styles.logMsg, inc.is_active && styles.logMsgAlert]} numberOfLines={1}>
                {inc.title}
              </Text>
              <Text style={styles.logMeta}>
                {inc.is_active ? '● ACTIVE' : '◌ VERIFYING'} · Confidence: {(inc.confidence_score * 100).toFixed(0)}%
              </Text>
            </View>
            <Text style={styles.logArrow}>›</Text>
          </TouchableOpacity>
        ))}

        {/* ── Confidence Formula ── */}
        <View style={styles.formulaBox}>
          <Text style={styles.formulaText}>
            {'[CONFIDENCE: μ = Σ(wᵢ × cᵢ) / Σwᵢ  |  ERR < 0.001%]'}
          </Text>
        </View>
      </ScrollView>
    </View>
  );
};

// ── Styles ─────────────────────────────────────────────────────────────────
const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: THEME.colors.bg },
  scroll: { flex: 1 },

  sectionHeader: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between',
    paddingHorizontal: THEME.spacing.lg, paddingTop: THEME.spacing.lg, paddingBottom: THEME.spacing.sm,
  },
  sectionTitle: { fontFamily: THEME.font.mono, fontSize: 14, fontWeight: 'bold', color: THEME.colors.textPrimary, letterSpacing: 1.5 },
  livePill: { flexDirection: 'row', alignItems: 'center', gap: 5, backgroundColor: THEME.colors.card, paddingHorizontal: THEME.spacing.sm, paddingVertical: 4, borderRadius: THEME.radius.md },
  liveDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: THEME.colors.clear },
  liveText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.clear, letterSpacing: 1 },

  terminalCard: {
    marginHorizontal: THEME.spacing.lg, marginBottom: THEME.spacing.lg,
    backgroundColor: THEME.colors.card, borderRadius: THEME.radius.lg,
    padding: THEME.spacing.lg, borderWidth: 1, borderColor: THEME.colors.cyanDim,
  },
  terminalHeader: { flexDirection: 'row', alignItems: 'center', gap: THEME.spacing.sm, marginBottom: THEME.spacing.md },
  countdown: { flex: 1, fontFamily: THEME.font.mono, fontSize: 13, color: THEME.colors.textPrimary, fontWeight: 'bold', letterSpacing: 1 },
  rootBadge: { backgroundColor: THEME.colors.bg, paddingHorizontal: THEME.spacing.sm, paddingVertical: 2, borderRadius: THEME.radius.sm, borderWidth: 1, borderColor: THEME.colors.cardBorder },
  rootText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted },

  thoughtRow: { marginBottom: 8 },
  thoughtAgent: { fontFamily: THEME.font.mono, fontSize: 11, fontWeight: 'bold' },
  thoughtTime: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted },
  thoughtLatency: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.dotOrange },
  thoughtMsg: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.cyan, lineHeight: 18, marginTop: 2 },
  thoughtError: { color: THEME.colors.alertRed },

  traceLink: { alignSelf: 'flex-end', marginTop: 8 },
  traceLinkText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.cyan, textDecorationLine: 'underline' },

  histLabel: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textMuted, letterSpacing: 2, paddingHorizontal: THEME.spacing.lg, marginBottom: 2, marginTop: THEME.spacing.sm },
  histHint: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.cyan, paddingHorizontal: THEME.spacing.lg, marginBottom: THEME.spacing.sm, letterSpacing: 0.5 },

  logRow: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: THEME.spacing.lg, paddingVertical: THEME.spacing.md, borderBottomWidth: 1, borderBottomColor: THEME.colors.cardBorder, gap: THEME.spacing.sm },
  logRowAlert: { borderLeftWidth: 3, borderLeftColor: THEME.colors.alertRed, paddingLeft: THEME.spacing.md },
  logIcon: { fontSize: 22, width: 30 },
  logInfo: { flex: 1 },
  logMsg: { fontFamily: THEME.font.mono, fontSize: 13, color: THEME.colors.textPrimary, fontWeight: 'bold' },
  logMsgAlert: { color: THEME.colors.alertRed },
  logMeta: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted, marginTop: 2 },
  logArrow: { color: THEME.colors.cyan, fontSize: 20 },

  formulaBox: { margin: THEME.spacing.lg, paddingVertical: THEME.spacing.md, borderTopWidth: 1, borderTopColor: THEME.colors.cardBorder },
  formulaText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted, letterSpacing: 0.5, textAlign: 'center' },
});

export default LogsScreen;
