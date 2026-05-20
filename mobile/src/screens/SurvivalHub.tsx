/**
 * SurvivalHub Screen
 * -------------------
 * Secondary screen providing situational awareness tools:
 *
 *   - Active ResponsePlan viewer (Tactician output)
 *   - Antigravity Terminal Log (TerminalLog component)
 *   - Resource status panel (nearby units + ETA)
 *   - Manual signal reporting form
 *
 * TODO: Implement tab navigation between the three panels
 * TODO: Poll /api/v1/traces?limit=1 for latest pipeline trace
 * TODO: Render ResponsePlan deployment list with ETA countdown timers
 * TODO: Add manual signal submission form backed by POST /api/v1/signals/ingest
 */

import React, { useState } from 'react';
import { SafeAreaView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';

import { TerminalLog } from '../components/TerminalLog';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type ActiveTab = 'terminal' | 'plan' | 'report';

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export const SurvivalHubScreen: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ActiveTab>('terminal');
  const [activeTraceId] = useState<string | null>(null);

  // TODO: Fetch latest trace ID from /api/v1/traces on mount

  return (
    <SafeAreaView style={styles.container}>
      {/* Tab bar */}
      <View style={styles.tabBar}>
        {(['terminal', 'plan', 'report'] as ActiveTab[]).map((tab) => (
          <TouchableOpacity
            key={tab}
            style={[styles.tab, activeTab === tab && styles.activeTab]}
            onPress={() => setActiveTab(tab)}
          >
            <Text style={[styles.tabText, activeTab === tab && styles.activeTabText]}>
              {tab.toUpperCase()}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      {/* Panel content */}
      <View style={styles.content}>
        {activeTab === 'terminal' && (
          <TerminalLog traceId={activeTraceId} />
        )}
        {activeTab === 'plan' && (
          // TODO: Implement ResponsePlanViewer component
          <Text style={styles.placeholder}>ResponsePlan viewer — coming soon</Text>
        )}
        {activeTab === 'report' && (
          // TODO: Implement ManualSignalForm component
          <Text style={styles.placeholder}>Manual signal report form — coming soon</Text>
        )}
      </View>
    </SafeAreaView>
  );
};

// ---------------------------------------------------------------------------
// Styles
// ---------------------------------------------------------------------------

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a0f1e' },
  tabBar: {
    flexDirection: 'row',
    backgroundColor: '#111827',
    borderBottomWidth: 1,
    borderBottomColor: '#1f2937',
  },
  tab: {
    flex: 1,
    paddingVertical: 12,
    alignItems: 'center',
  },
  activeTab: {
    borderBottomWidth: 2,
    borderBottomColor: '#00ff9d',
  },
  tabText: { color: '#6b7280', fontSize: 12, fontFamily: 'monospace' },
  activeTabText: { color: '#00ff9d' },
  content: { flex: 1 },
  placeholder: { color: '#4a9eff', textAlign: 'center', marginTop: 40 },
});

export default SurvivalHubScreen;
