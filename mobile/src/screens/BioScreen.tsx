/**
 * BioScreen — BIO Tab
 * Operator identity, vital status, personal safety metrics.
 * Tactical aesthetic matching all other CIRO screens.
 */

import React, { useState } from 'react';
import {
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { THEME } from '../core/theme';
import { AppHeader } from '../components/AppHeader';

const VITAL_ROWS = [
  { label: 'HEART RATE',      value: '72 BPM',         color: THEME.colors.clear },
  { label: 'BODY TEMP',       value: '37.1 °C',         color: THEME.colors.clear },
  { label: 'STRESS INDEX',    value: '0.42  NOMINAL',   color: THEME.colors.verifying },
  { label: 'RADIATION EXP',   value: '0.04 mSv/h',      color: THEME.colors.clear },
  { label: 'AMBIENT HEAT IDX',value: '+45°C  HIGH',      color: THEME.colors.alertRed },
];

const ASSET_ROWS = [
  { label: 'UNIT ID',         value: 'ALPHA-7' },
  { label: 'SECTOR ASSIGN',   value: 'SECTOR G-10' },
  { label: 'LAST SYNC',       value: '04:12:00Z' },
  { label: 'CLEARANCE LVL',   value: 'ROOT // ACTIVE' },
];

export const BioScreen: React.FC = () => {
  const [sosPending, setSosPending] = useState(false);

  const handleSOS = () => {
    setSosPending(true);
    setTimeout(() => setSosPending(false), 3000);
  };

  return (
    <View style={styles.screen}>
      <AppHeader />

      <ScrollView style={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* ── Operator badge ── */}
        <View style={styles.operatorCard}>
          <View style={styles.avatarRing}>
            <Text style={styles.avatarEmoji}>👤</Text>
          </View>
          <View style={styles.operatorInfo}>
            <Text style={styles.callsign}>OPERATOR // DELTA-1</Text>
            <View style={styles.statusPill}>
              <View style={[styles.statusDot, { backgroundColor: THEME.colors.clear }]} />
              <Text style={styles.statusText}>MISSION ACTIVE</Text>
            </View>
          </View>
        </View>

        {/* ── Vital signs ── */}
        <Text style={styles.sectionLabel}>BIOMETRIC STATUS</Text>
        <View style={styles.panel}>
          {VITAL_ROWS.map((row, i) => (
            <View
              key={row.label}
              style={[styles.panelRow, i < VITAL_ROWS.length - 1 && styles.panelRowBorder]}
            >
              <Text style={styles.panelKey}>{row.label}</Text>
              <Text style={[styles.panelVal, { color: row.color }]}>{row.value}</Text>
            </View>
          ))}
        </View>

        {/* ── Asset / unit info ── */}
        <Text style={styles.sectionLabel}>ASSET METADATA</Text>
        <View style={styles.panel}>
          {ASSET_ROWS.map((row, i) => (
            <View
              key={row.label}
              style={[styles.panelRow, i < ASSET_ROWS.length - 1 && styles.panelRowBorder]}
            >
              <Text style={styles.panelKey}>{row.label}</Text>
              <Text style={[styles.panelVal, { color: THEME.colors.cyan }]}>{row.value}</Text>
            </View>
          ))}
        </View>

        {/* ── Emergency SOS ── */}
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

        <View style={{ height: 32 }} />
      </ScrollView>
    </View>
  );
};

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: THEME.colors.bg },
  scroll: { flex: 1 },

  // Operator card
  operatorCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: THEME.spacing.lg,
    marginHorizontal: THEME.spacing.lg,
    marginTop: THEME.spacing.lg,
    marginBottom: THEME.spacing.md,
    backgroundColor: THEME.colors.card,
    borderRadius: THEME.radius.lg,
    padding: THEME.spacing.lg,
    borderWidth: 1,
    borderColor: THEME.colors.cyanDim,
  },
  avatarRing: {
    width: 60,
    height: 60,
    borderRadius: 30,
    borderWidth: 2,
    borderColor: THEME.colors.cyan,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: THEME.colors.bg,
  },
  avatarEmoji: { fontSize: 28 },
  operatorInfo: { flex: 1, gap: 6 },
  callsign: {
    fontFamily: THEME.font.mono,
    fontSize: 14,
    fontWeight: 'bold',
    color: THEME.colors.textPrimary,
    letterSpacing: 1,
  },
  statusPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: THEME.colors.bg,
    alignSelf: 'flex-start',
    paddingHorizontal: THEME.spacing.sm,
    paddingVertical: 3,
    borderRadius: THEME.radius.sm,
  },
  statusDot: { width: 7, height: 7, borderRadius: 4 },
  statusText: {
    fontFamily: THEME.font.mono,
    fontSize: 10,
    color: THEME.colors.clear,
    letterSpacing: 1,
  },

  // Section labels
  sectionLabel: {
    fontFamily: THEME.font.mono,
    fontSize: 11,
    color: THEME.colors.textMuted,
    letterSpacing: 2,
    paddingHorizontal: THEME.spacing.lg,
    marginTop: THEME.spacing.lg,
    marginBottom: THEME.spacing.sm,
  },

  // Panel rows
  panel: {
    marginHorizontal: THEME.spacing.lg,
    backgroundColor: THEME.colors.card,
    borderRadius: THEME.radius.lg,
    borderWidth: 1,
    borderColor: THEME.colors.cardBorder,
    overflow: 'hidden',
  },
  panelRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: THEME.spacing.lg,
    paddingVertical: THEME.spacing.md,
  },
  panelRowBorder: {
    borderBottomWidth: 1,
    borderBottomColor: THEME.colors.cardBorder,
  },
  panelKey: {
    fontFamily: THEME.font.mono,
    fontSize: 11,
    color: THEME.colors.textMuted,
    letterSpacing: 0.5,
  },
  panelVal: {
    fontFamily: THEME.font.mono,
    fontSize: 12,
    fontWeight: 'bold',
    letterSpacing: 0.5,
  },

  // SOS button
  sosBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: THEME.spacing.md,
    marginHorizontal: THEME.spacing.lg,
    marginTop: THEME.spacing.xl,
    backgroundColor: THEME.colors.alertBg,
    borderRadius: THEME.radius.lg,
    borderWidth: 1,
    borderColor: THEME.colors.alertRed,
    padding: THEME.spacing.lg,
    justifyContent: 'center',
  },
  sosBtnActive: {
    backgroundColor: THEME.colors.alertRed + '33',
    borderColor: THEME.colors.verifying,
  },
  sosBtnIcon: { fontSize: 20 },
  sosBtnText: {
    fontFamily: THEME.font.mono,
    fontSize: 12,
    fontWeight: 'bold',
    color: THEME.colors.alertRed,
    letterSpacing: 1,
    textAlign: 'center',
    flex: 1,
  },
});

export default BioScreen;
