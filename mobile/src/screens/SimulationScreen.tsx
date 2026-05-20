/**
 * SimulationScreen — SIMULATION Tab (replaces BioScreen)
 * ========================================================
 * Requirement 5 & 6: Action Simulation + Outcome Visualization
 *
 * Shows:
 *  - Before vs After scenario state
 *  - Live emergency ticket
 *  - Simulated alert broadcast
 *  - Traffic reroute summary
 *  - Operator SOS button
 */

import React, { useCallback, useState } from 'react';
import {
  ActivityIndicator, Animated, ScrollView, StyleSheet,
  Text, TouchableOpacity, View,
} from 'react-native';
import { THEME } from '../core/theme';
import { AppHeader } from '../components/AppHeader';
import { API_URL } from '../core/config';

// ── Types ──────────────────────────────────────────────────────────────────

interface BeforeAfter {
  incident_active: boolean;
  confidence_score: number;
  resources_deployed: number;
  traffic_status: string;
  alerts_issued: number;
  estimated_reduction_pct?: number;
}

interface SimAlert {
  alert_id: string;
  title: string;
  message: string;
  severity: string;
  channels: string[];
  issued_at: string;
}

interface Ticket {
  ticket_id: string;
  incident_title: string;
  event_type: string;
  severity_level: number;
  status: string;
  assigned_units: { call_sign: string; type: string; status: string }[];
  deployment_strategy: string;
  estimated_resolution_mins: number;
}

interface Reroute {
  blocked_route: string;
  alternate_routes: { name: string; estimated_delay_mins: number; status: string }[];
}

interface SimResult {
  simulation_id: string;
  incident_id: string;
  timestamp: string;
  before: BeforeAfter;
  after: BeforeAfter;
  alert: SimAlert;
  ticket: Ticket;
  reroute: Reroute;
  outcome_summary: string;
}

// ── Demo incident IDs from the seed script ──────────────────────────────────
const DEMO_INCIDENTS = [
  { id: '11111111-0000-0000-0000-000000000001', label: 'G-10 Flood — Islamabad', icon: '🌊' },
  { id: '11111111-0000-0000-0000-000000000002', label: 'SITE Fire — Lahore', icon: '🔥' },
  { id: '11111111-0000-0000-0000-000000000003', label: 'Clifton Blockage — Karachi', icon: '⚠️' },
  { id: '11111111-0000-0000-0000-000000000004', label: 'Liberty Flood — Lahore', icon: '🌊' },
];

const SEVERITY_LABELS = ['', 'MINIMAL', 'LOW', 'MODERATE', 'HIGH', 'CRITICAL'];
const SEVERITY_COLORS = ['', THEME.colors.clear, THEME.colors.clear, '#F1C40F', THEME.colors.verifying, THEME.colors.alertRed];

// ── Metric comparison row ──────────────────────────────────────────────────
const MetricRow = ({ label, before, after, improved }: { label: string; before: string; after: string; improved: boolean }) => (
  <View style={metStyles.row}>
    <Text style={metStyles.label}>{label}</Text>
    <View style={metStyles.vals}>
      <Text style={metStyles.before}>{before}</Text>
      <Text style={metStyles.arrow}>{improved ? '→ ✅' : '→ ⚠️'}</Text>
      <Text style={[metStyles.after, { color: improved ? THEME.colors.clear : THEME.colors.verifying }]}>{after}</Text>
    </View>
  </View>
);

const metStyles = StyleSheet.create({
  row: { flexDirection: 'column', paddingVertical: 8, borderBottomWidth: 1, borderColor: THEME.colors.cardBorder },
  label: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted, letterSpacing: 1, marginBottom: 4 },
  vals: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  before: { fontFamily: THEME.font.mono, fontSize: 12, color: THEME.colors.alertRed },
  arrow: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textMuted },
  after: { fontFamily: THEME.font.mono, fontSize: 12, fontWeight: 'bold' },
});

// ── Main Screen ────────────────────────────────────────────────────────────
export const SimulationScreen: React.FC = () => {
  const [selected, setSelected] = useState(DEMO_INCIDENTS[0]);
  const [result, setResult]     = useState<SimResult | null>(null);
  const [loading, setLoading]   = useState(false);
  const [sosPending, setSosPending] = useState(false);
  const [error, setError]       = useState<string | null>(null);

  const runSimulation = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/api/v1/simulate/run/${selected.id}`, { method: 'POST' });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const data: SimResult = await res.json();
      setResult(data);
    } catch (e: any) {
      setError(e.message || 'Simulation failed');
      // Show mock result for demo when API is unavailable
      setResult(MOCK_RESULT(selected.id, selected.label));
    } finally {
      setLoading(false);
    }
  }, [selected]);

  const handleSOS = () => {
    setSosPending(true);
    setTimeout(() => setSosPending(false), 3000);
  };

  return (
    <View style={styles.screen}>
      <AppHeader />
      <ScrollView style={styles.scroll} showsVerticalScrollIndicator={false}>

        {/* ── Incident Selector ── */}
        <Text style={styles.sectionLabel}>SELECT INCIDENT TO SIMULATE</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.incidentRow}>
          {DEMO_INCIDENTS.map((inc) => (
            <TouchableOpacity
              key={inc.id}
              style={[styles.incidentChip, selected.id === inc.id && styles.incidentChipActive]}
              onPress={() => { setSelected(inc); setResult(null); }}
            >
              <Text style={styles.incidentChipIcon}>{inc.icon}</Text>
              <Text style={[styles.incidentChipText, selected.id === inc.id && styles.incidentChipTextActive]}>
                {inc.label}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

        {/* ── Run Simulation Button ── */}
        <TouchableOpacity
          style={[styles.runBtn, loading && styles.runBtnLoading]}
          onPress={runSimulation}
          disabled={loading}
        >
          {loading
            ? <ActivityIndicator color="#000" size="small" />
            : <Text style={styles.runBtnText}>⚡ RUN FULL SIMULATION</Text>
          }
        </TouchableOpacity>
        {error && <Text style={styles.errorText}>⚠ Demo mode: showing simulated data</Text>}

        {/* ── Results ── */}
        {result && (
          <>
            {/* Simulation ID badge */}
            <View style={styles.simBadge}>
              <Text style={styles.simBadgeText}>SIM ID: {result.simulation_id}</Text>
              <Text style={styles.simTimestamp}>{new Date(result.timestamp).toLocaleTimeString()}</Text>
            </View>

            {/* ── Before vs After ── */}
            <Text style={styles.sectionLabel}>BEFORE / AFTER SCENARIO</Text>
            <View style={styles.panel}>
              <MetricRow
                label="RESOURCES DEPLOYED"
                before={`${result.before.resources_deployed} units`}
                after={`${result.after.resources_deployed} units dispatched`}
                improved={result.after.resources_deployed > result.before.resources_deployed}
              />
              <MetricRow
                label="TRAFFIC STATUS"
                before={result.before.traffic_status}
                after={result.after.traffic_status}
                improved={result.after.traffic_status === 'REROUTED'}
              />
              <MetricRow
                label="ALERTS ISSUED"
                before={`${result.before.alerts_issued}`}
                after={`${result.after.alerts_issued} broadcast (${result.alert.channels.length} channels)`}
                improved={true}
              />
              {result.after.estimated_reduction_pct && (
                <MetricRow
                  label="ESTIMATED IMPACT REDUCTION"
                  before="0%"
                  after={`${result.after.estimated_reduction_pct}%`}
                  improved={true}
                />
              )}
            </View>

            {/* ── Outcome Summary ── */}
            <View style={styles.outcomeCard}>
              <Text style={styles.outcomeLabelText}>OUTCOME SUMMARY</Text>
              <Text style={styles.outcomeText}>{result.outcome_summary}</Text>
            </View>

            {/* ── Emergency Ticket ── */}
            <Text style={styles.sectionLabel}>EMERGENCY TICKET</Text>
            <View style={styles.panel}>
              <View style={styles.ticketHeader}>
                <Text style={styles.ticketId}>{result.ticket.ticket_id}</Text>
                <View style={styles.ticketStatus}>
                  <Text style={styles.ticketStatusText}>● {result.ticket.status}</Text>
                </View>
              </View>
              <Text style={styles.ticketTitle}>{result.ticket.incident_title}</Text>
              <Text style={styles.ticketMeta}>
                Type: {result.ticket.event_type} · Severity: {SEVERITY_LABELS[result.ticket.severity_level]}
              </Text>
              <Text style={styles.ticketStrategy}>{result.ticket.deployment_strategy}</Text>

              {result.ticket.assigned_units.length > 0 && (
                <>
                  <Text style={styles.unitsLabel}>ASSIGNED UNITS</Text>
                  {result.ticket.assigned_units.map((u, i) => (
                    <View key={i} style={styles.unitRow}>
                      <Text style={styles.unitCallSign}>{u.call_sign}</Text>
                      <Text style={styles.unitType}>{u.type}</Text>
                      <Text style={[styles.unitStatus, { color: u.status === 'en_route' ? THEME.colors.verifying : THEME.colors.clear }]}>
                        ● {u.status.toUpperCase()}
                      </Text>
                    </View>
                  ))}
                </>
              )}
              <Text style={styles.ticketETA}>
                Est. Resolution: {result.ticket.estimated_resolution_mins} mins
              </Text>
            </View>

            {/* ── Simulated Alert ── */}
            <Text style={styles.sectionLabel}>SIMULATED ALERT BROADCAST</Text>
            <View style={[styles.panel, styles.alertCard]}>
              <Text style={styles.alertTitle}>{result.alert.title}</Text>
              <Text style={styles.alertMsg}>{result.alert.message}</Text>
              <View style={styles.channelRow}>
                {result.alert.channels.map((ch) => (
                  <View key={ch} style={styles.channelChip}>
                    <Text style={styles.channelChipText}>{ch}</Text>
                  </View>
                ))}
              </View>
            </View>

            {/* ── Traffic Reroute ── */}
            <Text style={styles.sectionLabel}>TRAFFIC REROUTE SIMULATION</Text>
            <View style={styles.panel}>
              <Text style={styles.blockedRoute}>🚫 BLOCKED: {result.reroute.blocked_route}</Text>
              {result.reroute.alternate_routes.map((r, i) => (
                <View key={i} style={styles.routeRow}>
                  <Text style={styles.routeIcon}>{r.status === 'CLEAR' ? '✅' : '⚠️'}</Text>
                  <View style={styles.routeInfo}>
                    <Text style={styles.routeName}>{r.name}</Text>
                    <Text style={styles.routeDelay}>+{r.estimated_delay_mins} mins · {r.status}</Text>
                  </View>
                </View>
              ))}
            </View>
          </>
        )}

        {/* ── Emergency SOS ── */}
        <Text style={styles.sectionLabel}>OPERATOR EMERGENCY</Text>
        <TouchableOpacity
          style={[styles.sosBtn, sosPending && styles.sosBtnActive]}
          onPress={handleSOS}
          activeOpacity={0.8}
        >
          <Text style={styles.sosBtnIcon}>⚠</Text>
          <Text style={styles.sosBtnText}>
            {sosPending ? 'SOS SIGNAL SENT — AWAIT RESPONSE' : 'EMERGENCY SOS BROADCAST'}
          </Text>
        </TouchableOpacity>

        <View style={{ height: 40 }} />
      </ScrollView>
    </View>
  );
};

// ── Mock result for offline demo ───────────────────────────────────────────
const MOCK_RESULT = (incidentId: string, label: string): SimResult => ({
  simulation_id: `SIM-${Math.random().toString(36).slice(2, 10).toUpperCase()}`,
  incident_id: incidentId,
  timestamp: new Date().toISOString(),
  before: { incident_active: true, confidence_score: 0.85, resources_deployed: 0, traffic_status: 'BLOCKED', alerts_issued: 0 },
  after: { incident_active: true, confidence_score: 0.91, resources_deployed: 2, traffic_status: 'REROUTED', alerts_issued: 1, estimated_reduction_pct: 65 },
  alert: {
    alert_id: 'ALT-DEMO01', title: `[CRITICAL] ${label}`,
    message: 'EMERGENCY ALERT: Crisis detected. Emergency services dispatched. Follow alternate routes.',
    severity: 'CRITICAL', channels: ['PUSH_NOTIFICATION', 'SMS_BROADCAST', 'CIRO_MOBILE'],
    issued_at: new Date().toISOString(),
  },
  ticket: {
    ticket_id: 'TKT-DEMO01', incident_title: label, event_type: 'FLOOD', severity_level: 4,
    status: 'ACTIVE_RESPONSE',
    assigned_units: [
      { call_sign: 'WR-ALPHA-1', type: 'WATER_RESCUE', status: 'en_route' },
      { call_sign: 'AMB-ISB-4', type: 'AMBULANCE', status: 'en_route' },
    ],
    deployment_strategy: 'Water rescue team deployed. Traffic diverted via alternate route.',
    created_at: new Date().toISOString(), estimated_resolution_mins: 45,
  },
  reroute: {
    incident_id: incidentId,
    blocked_route: 'Main Boulevard — Waterlogged',
    alternate_routes: [
      { name: 'Margalla Road (North)', estimated_delay_mins: 8, status: 'CLEAR' },
      { name: 'Expressway Bypass (East)', estimated_delay_mins: 12, status: 'CLEAR' },
    ],
    waypoints: [],
  },
  outcome_summary: `Simulation complete for FLOOD incident. 2 units dispatched. Traffic rerouted via Margalla Road. Alert broadcast on 3 channels. Estimated impact reduction: 65%.`,
});

// ── Styles ─────────────────────────────────────────────────────────────────
const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: THEME.colors.bg },
  scroll: { flex: 1 },
  sectionLabel: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textMuted, letterSpacing: 2, paddingHorizontal: THEME.spacing.lg, marginTop: THEME.spacing.lg, marginBottom: THEME.spacing.sm },
  panel: { marginHorizontal: THEME.spacing.lg, backgroundColor: THEME.colors.card, borderRadius: THEME.radius.lg, borderWidth: 1, borderColor: THEME.colors.cardBorder, padding: THEME.spacing.lg, marginBottom: THEME.spacing.md },

  // Incident selector
  incidentRow: { paddingLeft: THEME.spacing.lg, marginBottom: THEME.spacing.md },
  incidentChip: { flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: THEME.colors.card, borderRadius: THEME.radius.md, borderWidth: 1, borderColor: THEME.colors.cardBorder, paddingHorizontal: 12, paddingVertical: 8, marginRight: 8 },
  incidentChipActive: { borderColor: THEME.colors.cyan, backgroundColor: 'rgba(0,229,255,0.08)' },
  incidentChipIcon: { fontSize: 16 },
  incidentChipText: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textMuted },
  incidentChipTextActive: { color: THEME.colors.cyan },

  // Run button
  runBtn: { marginHorizontal: THEME.spacing.lg, backgroundColor: THEME.colors.cyan, borderRadius: THEME.radius.md, padding: 14, alignItems: 'center', marginBottom: 6 },
  runBtnLoading: { opacity: 0.6 },
  runBtnText: { fontFamily: THEME.font.mono, fontWeight: 'bold', fontSize: 14, color: '#000' },
  errorText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.verifying, textAlign: 'center', marginBottom: THEME.spacing.sm },

  // Sim badge
  simBadge: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginHorizontal: THEME.spacing.lg, marginTop: THEME.spacing.md, marginBottom: 4 },
  simBadgeText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.cyan, letterSpacing: 1 },
  simTimestamp: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted },

  // Outcome
  outcomeCard: { marginHorizontal: THEME.spacing.lg, backgroundColor: 'rgba(0,229,255,0.06)', borderRadius: THEME.radius.md, borderWidth: 1, borderColor: 'rgba(0,229,255,0.2)', padding: THEME.spacing.md, marginBottom: THEME.spacing.md },
  outcomeLabelText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.cyan, letterSpacing: 2, marginBottom: 6 },
  outcomeText: { fontFamily: THEME.font.mono, fontSize: 12, color: THEME.colors.textPrimary, lineHeight: 18 },

  // Ticket
  ticketHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 },
  ticketId: { fontFamily: THEME.font.mono, fontSize: 13, color: THEME.colors.cyan, fontWeight: 'bold' },
  ticketStatus: { backgroundColor: 'rgba(46,204,113,0.15)', borderRadius: 4, paddingHorizontal: 8, paddingVertical: 3 },
  ticketStatusText: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.clear, fontWeight: 'bold' },
  ticketTitle: { fontFamily: THEME.font.mono, fontSize: 13, color: THEME.colors.textPrimary, fontWeight: 'bold', marginBottom: 4 },
  ticketMeta: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textMuted, marginBottom: 8 },
  ticketStrategy: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textPrimary, lineHeight: 17, marginBottom: 8 },
  unitsLabel: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted, letterSpacing: 1.5, marginBottom: 6, marginTop: 4 },
  unitRow: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 5, borderTopWidth: 1, borderColor: THEME.colors.cardBorder },
  unitCallSign: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.cyan, fontWeight: 'bold', width: 90 },
  unitType: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted, flex: 1 },
  unitStatus: { fontFamily: THEME.font.mono, fontSize: 10, fontWeight: 'bold' },
  ticketETA: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.verifying, marginTop: 8 },

  // Alert
  alertCard: { borderColor: THEME.colors.alertRed + '55' },
  alertTitle: { fontFamily: THEME.font.mono, fontSize: 13, color: THEME.colors.alertRed, fontWeight: 'bold', marginBottom: 8 },
  alertMsg: { fontFamily: THEME.font.mono, fontSize: 12, color: THEME.colors.textPrimary, lineHeight: 18, marginBottom: 10 },
  channelRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  channelChip: { backgroundColor: THEME.colors.bg, borderRadius: 4, borderWidth: 1, borderColor: THEME.colors.cardBorder, paddingHorizontal: 8, paddingVertical: 4 },
  channelChipText: { fontFamily: THEME.font.mono, fontSize: 9, color: THEME.colors.textMuted, letterSpacing: 0.5 },

  // Reroute
  blockedRoute: { fontFamily: THEME.font.mono, fontSize: 12, color: THEME.colors.alertRed, marginBottom: 10 },
  routeRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8, borderTopWidth: 1, borderColor: THEME.colors.cardBorder },
  routeIcon: { fontSize: 18 },
  routeInfo: { flex: 1 },
  routeName: { fontFamily: THEME.font.mono, fontSize: 12, color: THEME.colors.textPrimary, fontWeight: 'bold' },
  routeDelay: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted, marginTop: 2 },

  // SOS
  sosBtn: { flexDirection: 'row', alignItems: 'center', gap: THEME.spacing.md, marginHorizontal: THEME.spacing.lg, marginTop: THEME.spacing.sm, backgroundColor: THEME.colors.alertBg, borderRadius: THEME.radius.lg, borderWidth: 1, borderColor: THEME.colors.alertRed, padding: THEME.spacing.lg, justifyContent: 'center' },
  sosBtnActive: { backgroundColor: THEME.colors.alertRed + '33', borderColor: THEME.colors.verifying },
  sosBtnIcon: { fontSize: 20 },
  sosBtnText: { fontFamily: THEME.font.mono, fontSize: 12, fontWeight: 'bold', color: THEME.colors.alertRed, letterSpacing: 1, textAlign: 'center', flex: 1 },
});

export default SimulationScreen;
