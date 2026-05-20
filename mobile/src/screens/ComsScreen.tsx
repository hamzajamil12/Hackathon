/**
 * ComsScreen — COMS Tab
 * Active Anomalies + System Protocols grid
 * Matches the second mockup screen design.
 */

import React, { useState, useEffect } from 'react';
import {
  ActivityIndicator, Modal, ScrollView, StyleSheet,
  Text, TouchableOpacity, View, RefreshControl,
} from 'react-native';
import { useRouter } from 'expo-router';
import { THEME } from '../core/theme';
import { AppHeader } from '../components/AppHeader';
import { AgentTicker } from '../components/AgentTicker';
import { IncidentCard } from '../components/IncidentCard';
import type { NearbyIncident } from '../hooks/useLocationTracking';
import { API_URL } from '../core/config';

// Demo incidents for when API is unreachable (hackathon mode)
const DEMO_INCIDENTS: NearbyIncident[] = [
  {
    id: '1',
    event_type: 'FLOOD',
    severity: 5,
    confidence_score: 0.92,
    title: 'Flash Flood',
    is_active: true,
    distance_m: 840,
    tti_minutes: 14,
  },
  {
    id: '2',
    event_type: 'HEATWAVE',
    severity: 4,
    confidence_score: 0.65,
    title: 'Heatwave',
    is_active: false,
    distance_m: 1200,
    tti_minutes: undefined,
  },
];

const PROTOCOL_ITEMS = [
  { icon: '🗺', label: 'LIVE MAP',    action: 'map' },
  { icon: '🛡', label: 'SAFETY HUB', action: 'safety' },
  { icon: '📟', label: 'AGENT LOGS', action: 'logs' },
  { icon: '🚑', label: 'RESOURCES',  action: 'resources' },
];

export const ComsScreen: React.FC = () => {
  const router = useRouter();
  const [incidents, setIncidents] = useState<NearbyIncident[]>(DEMO_INCIDENTS);
  const [refreshing, setRefreshing] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);
  const [demoResult, setDemoResult] = useState<any | null>(null);
  const [showSafety, setShowSafety] = useState(false);
  const [showResources, setShowResources] = useState(false);

  const handleProtocol = (action: string) => {
    if (action === 'map')       router.push('/');
    else if (action === 'logs') router.push('/logs');
    else if (action === 'safety')    setShowSafety(true);
    else if (action === 'resources') setShowResources(true);
  };

  const runDemoScenario = async () => {
    setDemoLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/v1/demo/scenario`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          social_signal: 'G-10 mein pani bhar gaya hai, gaariyan phans gayi hain',
          include_weather: true,
          include_traffic: true,
          lat: 33.6844,
          lon: 72.9917,
        }),
      });
      const data = await res.json();
      setDemoResult(data);
    } catch {
      // Offline mock
      setDemoResult({
        scenario_id: 'DEMO-OFFLINE',
        detected_situation: 'Urban flooding — G-10 / George Town, Islamabad',
        event_type: 'FLOOD',
        confidence: 'HIGH',
        confidence_score: 0.95,
        explanation: 'Fused 3 signals: Urdu social post + Open-Meteo 68mm rain + traffic spike. Gemini 1.5 Flash extracted FLOOD event. Skeptic confirmed with weather data.',
        impact: ['Traffic blocked — G-10 Main Boulevard', 'Vehicles stranded', 'Flood expanding at 2.5 m/s'],
        recommended_actions: ['Redirect traffic via Margalla Road', 'Dispatch WR-ALPHA-1 Water Rescue', 'Issue flash flood alert'],
        simulated_execution: {
          route_updated: true, route_detail: 'Margalla Road (North) +8 mins',
          alert_sent: true, alert_channels: ['PUSH', 'SMS', 'SIREN', 'CIRO'],
          ticket_id: 'TKT-DEMO01', units_dispatched: ['WR-ALPHA-1', 'AMB-ISB-4'],
        },
        outcome: 'Congestion reduced. 2 units dispatched ETA 8 mins. Alert on 4 channels. Ticket created.',
        before_after: { estimated_impact_reduction: '75%' },
      });
    } finally {
      setDemoLoading(false);
    }
  };

  const fetchIncidents = async () => {
    try {
      // Attempt to hit the real API — falls back to demo data on failure
      const res = await fetch(`${API_URL}/api/v1/proximity/sync?lat=0&lng=0&radius_m=5000`);
      if (res.ok) {
        const data = await res.json();
        if (data.incidents?.length > 0) setIncidents(data.incidents);
      }
    } catch {
      // Keep demo data
    }
  };

  useEffect(() => { fetchIncidents(); }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchIncidents();
    setRefreshing(false);
  };

  return (
    <View style={styles.screen}>
      <AppHeader />
      <AgentTicker
        dotColor={THEME.colors.dotOrange}
        messages={[
          '[ORACLE-9] SECTOR 4 STABLE',
          '[SKEPTIC] VERIFYING ACTIVE SIGNALS',
          `ACTIVE THREATS: ${incidents.filter(i => i.is_active).length}`,
        ]}
      />

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={THEME.colors.cyan} />}
        showsVerticalScrollIndicator={false}
      >
        {/* ── DEMO SCENARIO BUTTON ── */}
        <TouchableOpacity
          style={[styles.demoBtn, demoLoading && { opacity: 0.6 }]}
          onPress={runDemoScenario}
          disabled={demoLoading}
        >
          {demoLoading
            ? <ActivityIndicator color="#000" size="small" />
            : <>
                <Text style={styles.demoBtnIcon}>⚡</Text>
                <Text style={styles.demoBtnText}>RUN DEMO SCENARIO</Text>
                <Text style={styles.demoBtnSub}>G-10 Flood · Urdu Signal</Text>
              </>
          }
        </TouchableOpacity>

        {/* ── Active Anomalies ── */}
        <Text style={styles.sectionLabel}>ACTIVE ANOMALIES</Text>
        {incidents.length === 0 ? (
          <View style={styles.emptyCard}>
            <Text style={styles.emptyText}>● NO ACTIVE THREATS DETECTED</Text>
          </View>
        ) : (
          incidents.map((inc) => (
            <TouchableOpacity
              key={inc.id}
              activeOpacity={0.85}
              onPress={() => router.push({
                pathname: '/',
                params: inc.location
                  ? { incidentId: inc.id, lat: String((inc.location as any).lat), lon: String((inc.location as any).lon) }
                  : { incidentId: inc.id },
              })}
            >
              <IncidentCard incident={inc} />
            </TouchableOpacity>
          ))
        )}

        {/* ── System Protocols ── */}
        <Text style={styles.sectionLabel}>SYSTEM PROTOCOLS</Text>
        <View style={styles.protocolGrid}>
          {PROTOCOL_ITEMS.map((item) => (
            <TouchableOpacity
              key={item.label}
              style={styles.protocolCard}
              activeOpacity={0.75}
              onPress={() => handleProtocol(item.action)}
            >
              <Text style={styles.protocolIcon}>{item.icon}</Text>
              <Text style={styles.protocolLabel}>{item.label}</Text>
              <Text style={styles.protocolArrow}>›</Text>
            </TouchableOpacity>
          ))}
        </View>
      </ScrollView>

      {/* ── Demo Result Modal ── */}
      {demoResult && (
        <Modal visible transparent animationType="slide">
          <View style={styles.demoOverlay}>
            <ScrollView style={styles.demoCard} showsVerticalScrollIndicator={false}>
              <View style={styles.demoHeader}>
                <Text style={styles.demoHeaderText}>⚡ SCENARIO RESULT</Text>
                <Text style={styles.demoScenarioId}>{demoResult.scenario_id}</Text>
              </View>

              <View style={styles.demoSection}>
                <Text style={styles.demoLabel}>DETECTED SITUATION</Text>
                <Text style={styles.demoValue}>{demoResult.detected_situation}</Text>
              </View>

              <View style={styles.demoRow}>
                <View style={styles.demoHalf}>
                  <Text style={styles.demoLabel}>CONFIDENCE</Text>
                  <Text style={[styles.demoValue, { color: THEME.colors.clear }]}>{demoResult.confidence}</Text>
                </View>
                <View style={styles.demoHalf}>
                  <Text style={styles.demoLabel}>EVENT TYPE</Text>
                  <Text style={[styles.demoValue, { color: THEME.colors.alertRed }]}>{demoResult.event_type}</Text>
                </View>
              </View>

              <View style={styles.demoSection}>
                <Text style={styles.demoLabel}>EXPLANATION</Text>
                <Text style={styles.demoExplanation}>{demoResult.explanation}</Text>
              </View>

              <View style={styles.demoSection}>
                <Text style={styles.demoLabel}>IMPACT</Text>
                {(demoResult.impact || []).map((item: string, i: number) => (
                  <Text key={i} style={styles.demoListItem}>▸ {item}</Text>
                ))}
              </View>

              <View style={styles.demoSection}>
                <Text style={styles.demoLabel}>RECOMMENDED ACTIONS</Text>
                {(demoResult.recommended_actions || []).map((item: string, i: number) => (
                  <Text key={i} style={[styles.demoListItem, { color: THEME.colors.cyan }]}>✓ {item}</Text>
                ))}
              </View>

              <View style={styles.demoSection}>
                <Text style={styles.demoLabel}>SIMULATED EXECUTION</Text>
                <Text style={styles.demoListItem}>✅ Route: {demoResult.simulated_execution?.route_detail}</Text>
                <Text style={styles.demoListItem}>✅ Alert: {demoResult.simulated_execution?.alert_channels?.join(' · ')}</Text>
                <Text style={styles.demoListItem}>✅ Ticket: {demoResult.simulated_execution?.ticket_id}</Text>
                <Text style={styles.demoListItem}>✅ Units: {demoResult.simulated_execution?.units_dispatched?.join(', ')}</Text>
              </View>

              <View style={[styles.demoSection, { borderColor: THEME.colors.clear + '44' }]}>
                <Text style={styles.demoLabel}>OUTCOME</Text>
                <Text style={[styles.demoValue, { color: THEME.colors.clear, fontSize: 12 }]}>{demoResult.outcome}</Text>
                {demoResult.before_after?.estimated_impact_reduction && (
                  <Text style={styles.demoImpact}>Impact Reduction: {demoResult.before_after.estimated_impact_reduction}</Text>
                )}
              </View>

              <TouchableOpacity style={styles.demoClose} onPress={() => setDemoResult(null)}>
                <Text style={styles.demoCloseText}>CLOSE</Text>
              </TouchableOpacity>
            </ScrollView>
          </View>
        </Modal>
      )}

      {/* ── Safety Hub Modal ── */}
      <Modal visible={showSafety} transparent animationType="slide">
        <View style={styles.demoOverlay}>
          <ScrollView style={styles.demoCard} showsVerticalScrollIndicator={false}>
            <Text style={styles.demoHeaderText}>🛡 SAFETY HUB</Text>
            <Text style={[styles.demoLabel, {marginTop:12}]}>EMERGENCY CONTACTS</Text>
            {[{label:'Rescue 1122', num:'1122'},{label:'Police', num:'15'},{label:'Fire Brigade', num:'16'},{label:'Edhi Foundation', num:'115'}].map(c=>(
              <View key={c.label} style={[styles.demoSection,{flexDirection:'row',justifyContent:'space-between',alignItems:'center'}]}>
                <Text style={styles.demoValue}>{c.label}</Text>
                <Text style={{fontFamily:THEME.font.mono,color:THEME.colors.cyan,fontSize:16,fontWeight:'bold'}}>{c.num}</Text>
              </View>
            ))}
            <Text style={[styles.demoLabel,{marginTop:16}]}>FLOOD SAFETY PROTOCOLS</Text>
            {['Move to higher ground immediately','Avoid floodwater — 15cm can knock you over','Do NOT drive through flooded roads','Turn off electricity at the mains','Keep emergency kit: torch, water, documents'].map((tip,i)=>(
              <Text key={i} style={styles.demoListItem}>▸ {tip}</Text>
            ))}
            <Text style={[styles.demoLabel,{marginTop:16}]}>HEAT EMERGENCY PROTOCOLS</Text>
            {['Move to a cool shaded area','Drink water every 15 minutes','Apply cool damp cloths to neck/wrists','Avoid direct sunlight between 11am–4pm'].map((tip,i)=>(
              <Text key={i} style={styles.demoListItem}>▸ {tip}</Text>
            ))}
            <TouchableOpacity style={styles.demoClose} onPress={() => setShowSafety(false)}>
              <Text style={styles.demoCloseText}>CLOSE</Text>
            </TouchableOpacity>
          </ScrollView>
        </View>
      </Modal>

      {/* ── Resources Modal ── */}
      <Modal visible={showResources} transparent animationType="slide">
        <View style={styles.demoOverlay}>
          <ScrollView style={styles.demoCard} showsVerticalScrollIndicator={false}>
            <Text style={styles.demoHeaderText}>🚑 RESOURCE STATUS</Text>
            <Text style={[styles.demoLabel,{marginTop:12}]}>ACTIVE UNITS</Text>
            {[
              {sign:'WR-ALPHA-1', type:'Water Rescue', status:'EN ROUTE', loc:'G-10 Islamabad', color:THEME.colors.clear},
              {sign:'FT-LAHORE-3',type:'Fire Truck',   status:'DEPLOYED',  loc:'SITE Lahore',   color:THEME.colors.alertRed},
              {sign:'PT-LAHORE-7',type:'Pump Truck',   status:'EN ROUTE',  loc:'Liberty Market',color:THEME.colors.clear},
              {sign:'AMB-KHI-2',  type:'Ambulance',    status:'DEPLOYED',  loc:'M9 Karachi',    color:THEME.colors.alertRed},
              {sign:'AMB-ISB-4',  type:'Ambulance',    status:'AVAILABLE', loc:'Islamabad HQ',  color:'#F1C40F'},
              {sign:'HELO-NDRMA-1',type:'Helicopter',  status:'AVAILABLE', loc:'Rawalpindi Base',color:'#F1C40F'},
            ].map(u=>(
              <View key={u.sign} style={styles.demoSection}>
                <View style={{flexDirection:'row',justifyContent:'space-between',alignItems:'center'}}>
                  <Text style={styles.demoValue}>{u.sign}</Text>
                  <Text style={{fontFamily:THEME.font.mono,fontSize:10,color:u.color,fontWeight:'bold'}}>{u.status}</Text>
                </View>
                <Text style={styles.demoListItem}>{u.type} · {u.loc}</Text>
              </View>
            ))}
            <TouchableOpacity style={styles.demoClose} onPress={() => setShowResources(false)}>
              <Text style={styles.demoCloseText}>CLOSE</Text>
            </TouchableOpacity>
          </ScrollView>
        </View>
      </Modal>
    </View>
  );
};

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: THEME.colors.bg,
  },
  scroll: { flex: 1 },
  scrollContent: {
    paddingHorizontal: THEME.spacing.lg,
    paddingBottom: THEME.spacing.xxl,
    paddingTop: THEME.spacing.md,
  },
  sectionLabel: {
    fontFamily: THEME.font.mono,
    fontSize: 11,
    color: THEME.colors.textMuted,
    letterSpacing: 2,
    marginBottom: THEME.spacing.md,
    marginTop: THEME.spacing.lg,
  },
  emptyCard: {
    backgroundColor: THEME.colors.card,
    borderRadius: THEME.radius.lg,
    padding: THEME.spacing.xl,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: THEME.colors.clear + '55',
    marginBottom: THEME.spacing.md,
  },
  emptyText: {
    fontFamily: THEME.font.mono,
    color: THEME.colors.clear,
    fontSize: 12,
    letterSpacing: 1,
  },
  protocolGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: THEME.spacing.md,
  },
  protocolCard: {
    width: '47%',
    backgroundColor: THEME.colors.card,
    borderWidth: 1,
    borderColor: THEME.colors.cardBorder,
    borderRadius: THEME.radius.lg,
    padding: THEME.spacing.xl,
    alignItems: 'center',
    gap: THEME.spacing.sm,
  },
  protocolIcon: { fontSize: 28, color: THEME.colors.cyan },
  protocolLabel: {
    fontFamily: THEME.font.mono, fontSize: 11,
    color: THEME.colors.textMuted, letterSpacing: 1.5, textAlign: 'center',
  },
  protocolArrow: { fontFamily: THEME.font.mono, fontSize: 16, color: THEME.colors.cyan, marginTop: 4 },

  // Demo Scenario
  demoBtn: {
    backgroundColor: THEME.colors.cyan,
    borderRadius: THEME.radius.md,
    padding: THEME.spacing.md,
    alignItems: 'center',
    marginBottom: THEME.spacing.md,
    marginTop: THEME.spacing.sm,
    flexDirection: 'row',
    gap: THEME.spacing.sm,
    justifyContent: 'center',
  },
  demoBtnIcon: { fontSize: 18 },
  demoBtnText: { fontFamily: THEME.font.mono, fontWeight: 'bold', fontSize: 13, color: '#000' },
  demoBtnSub: { fontFamily: THEME.font.mono, fontSize: 10, color: 'rgba(0,0,0,0.6)' },

  // Demo Modal
  demoOverlay: { flex: 1, backgroundColor: 'rgba(0,0,0,0.85)', justifyContent: 'flex-end' },
  demoCard: { backgroundColor: THEME.colors.bg, borderTopLeftRadius: 20, borderTopRightRadius: 20, padding: THEME.spacing.lg, maxHeight: '90%', borderTopWidth: 1, borderColor: THEME.colors.cyan },
  demoHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: THEME.spacing.lg },
  demoHeaderText: { fontFamily: THEME.font.mono, fontSize: 16, fontWeight: 'bold', color: THEME.colors.cyan },
  demoScenarioId: { fontFamily: THEME.font.mono, fontSize: 10, color: THEME.colors.textMuted },
  demoSection: { backgroundColor: THEME.colors.card, borderRadius: THEME.radius.md, padding: THEME.spacing.md, marginBottom: THEME.spacing.md, borderWidth: 1, borderColor: THEME.colors.cardBorder },
  demoRow: { flexDirection: 'row', gap: THEME.spacing.md, marginBottom: THEME.spacing.md },
  demoHalf: { flex: 1, backgroundColor: THEME.colors.card, borderRadius: THEME.radius.md, padding: THEME.spacing.md, borderWidth: 1, borderColor: THEME.colors.cardBorder },
  demoLabel: { fontFamily: THEME.font.mono, fontSize: 9, color: THEME.colors.textMuted, letterSpacing: 2, marginBottom: 6 },
  demoValue: { fontFamily: THEME.font.mono, fontSize: 14, fontWeight: 'bold', color: THEME.colors.textPrimary },
  demoExplanation: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textPrimary, lineHeight: 17 },
  demoListItem: { fontFamily: THEME.font.mono, fontSize: 11, color: THEME.colors.textMuted, marginBottom: 4, lineHeight: 17 },
  demoImpact: { fontFamily: THEME.font.mono, fontSize: 13, color: THEME.colors.clear, fontWeight: 'bold', marginTop: 8 },
  demoClose: { backgroundColor: THEME.colors.card, borderRadius: THEME.radius.md, padding: THEME.spacing.md, alignItems: 'center', borderWidth: 1, borderColor: THEME.colors.cardBorder, marginBottom: 32 },
  demoCloseText: { fontFamily: THEME.font.mono, color: THEME.colors.textMuted },
});

export default ComsScreen;
