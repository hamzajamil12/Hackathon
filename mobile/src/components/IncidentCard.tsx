/**
 * IncidentCard — Active anomaly card for COMS screen
 * Matches the Flash Flood / Heatwave card design in the mockup.
 */

import React, { useEffect, useRef } from 'react';
import { Animated, StyleSheet, Text, View } from 'react-native';
import { THEME } from '../core/theme';
import type { NearbyIncident } from '../hooks/useLocationTracking';

const EVENT_ICONS: Record<string, string> = {
  FLOOD:      '🌊',
  FIRE:       '🔥',
  EARTHQUAKE: '🌍',
  HURRICANE:  '🌀',
  HEATWAVE:   '🌡',
  CHEMICAL:   '☣',
  PANDEMIC:   '🦠',
  CIVIL:      '⚠',
  UNKNOWN:    '❓',
};

const getLevelLabel = (severity: number): string => {
  if (severity >= 5) return 'CRITICAL';
  if (severity >= 4) return 'ELEVATED';
  if (severity >= 3) return 'MODERATE';
  if (severity >= 2) return 'LOW';
  return 'MINIMAL';
};

const getLevelColor = (severity: number): string => {
  if (severity >= 5) return THEME.colors.alertRed;
  if (severity >= 4) return THEME.colors.verifying;
  if (severity >= 3) return '#F1C40F';
  return THEME.colors.clear;
};

interface IncidentCardProps {
  incident: NearbyIncident;
}

export const IncidentCard: React.FC<IncidentCardProps> = ({ incident }) => {
  const barWidth = useRef(new Animated.Value(0)).current;
  const level = getLevelLabel(incident.severity);
  const levelColor = getLevelColor(incident.severity);
  const icon = EVENT_ICONS[incident.event_type?.toUpperCase()] ?? '⚠';
  const trendPct = Math.min(100, Math.round(incident.confidence_score * 100));

  useEffect(() => {
    Animated.timing(barWidth, {
      toValue: trendPct,
      duration: 800,
      useNativeDriver: false,
    }).start();
  }, [trendPct]);

  return (
    <View style={[styles.card, { borderColor: levelColor + '55' }]}>
      {/* Title row */}
      <View style={styles.titleRow}>
        <Text style={styles.icon}>{icon}</Text>
        <Text style={styles.title}>{incident.title}</Text>
        <View style={[styles.lvlBadge, { borderColor: levelColor }]}>
          <Text style={[styles.lvlText, { color: levelColor }]}>LVL: {level}</Text>
        </View>
      </View>

      {/* Meta chips */}
      <View style={styles.chips}>
        {incident.tti_minutes != null && (
          <View style={styles.chip}>
            <Text style={styles.chipText}>ETA: {incident.tti_minutes}M</Text>
          </View>
        )}
        <View style={styles.chip}>
          <Text style={styles.chipText}>DIST: {Math.round(incident.distance_m)}M</Text>
        </View>
        <View style={styles.chip}>
          <Text style={styles.chipText}>
            {incident.is_active ? 'ACTIVE' : 'VERIFYING'}
          </Text>
        </View>
      </View>

      {/* Severity trend bar */}
      <View style={styles.barRow}>
        <Text style={styles.barLabel}>SEVERITY TREND</Text>
        <View style={styles.barTrack}>
          <Animated.View
            style={[
              styles.barFill,
              {
                backgroundColor: levelColor,
                width: barWidth.interpolate({
                  inputRange: [0, 100],
                  outputRange: ['0%', '100%'],
                }),
              },
            ]}
          />
        </View>
        <Text style={[styles.barPct, { color: levelColor }]}>+{trendPct}%</Text>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  card: {
    backgroundColor: THEME.colors.card,
    borderWidth: 1,
    borderRadius: THEME.radius.lg,
    padding: THEME.spacing.lg,
    marginBottom: THEME.spacing.md,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: THEME.spacing.md,
  },
  icon: { fontSize: 22, marginRight: THEME.spacing.sm },
  title: {
    flex: 1,
    fontFamily: THEME.font.mono,
    fontSize: 18,
    fontWeight: 'bold',
    color: THEME.colors.textPrimary,
  },
  lvlBadge: {
    borderWidth: 1,
    borderRadius: THEME.radius.sm,
    paddingHorizontal: THEME.spacing.sm,
    paddingVertical: 3,
  },
  lvlText: {
    fontFamily: THEME.font.mono,
    fontSize: 10,
    fontWeight: 'bold',
    letterSpacing: 0.5,
  },
  chips: {
    flexDirection: 'row',
    gap: THEME.spacing.sm,
    marginBottom: THEME.spacing.md,
    flexWrap: 'wrap',
  },
  chip: {
    backgroundColor: THEME.colors.bg,
    borderRadius: THEME.radius.sm,
    paddingHorizontal: THEME.spacing.sm,
    paddingVertical: 4,
  },
  chipText: {
    fontFamily: THEME.font.mono,
    fontSize: 11,
    color: THEME.colors.textMuted,
    letterSpacing: 0.5,
  },
  barRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: THEME.spacing.sm,
  },
  barLabel: {
    fontFamily: THEME.font.mono,
    fontSize: 9,
    color: THEME.colors.textMuted,
    letterSpacing: 0.5,
    width: 90,
  },
  barTrack: {
    flex: 1,
    height: 3,
    backgroundColor: THEME.colors.bg,
    borderRadius: 2,
    overflow: 'hidden',
  },
  barFill: {
    height: '100%',
    borderRadius: 2,
  },
  barPct: {
    fontFamily: THEME.font.mono,
    fontSize: 10,
    width: 40,
    textAlign: 'right',
  },
});

export default IncidentCard;
