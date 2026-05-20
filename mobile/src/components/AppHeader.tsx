/**
 * AppHeader — CIRO top bar
 * Shield icon | CIRO | Profile icon
 */

import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { THEME } from '../core/theme';

interface AppHeaderProps {
  onProfilePress?: () => void;
}

export const AppHeader: React.FC<AppHeaderProps> = ({ onProfilePress }) => (
  <View style={styles.header}>
    {/* Shield icon (left) */}
    <View style={styles.iconBox}>
      <Text style={styles.shieldIcon}>🛡</Text>
    </View>

    {/* Brand title */}
    <Text style={styles.brand}>CIRO</Text>

    {/* Profile icon (right) */}
    <TouchableOpacity style={styles.iconBox} onPress={onProfilePress}>
      <View style={styles.profileCircle}>
        <Text style={styles.profileIcon}>👤</Text>
      </View>
    </TouchableOpacity>
  </View>
);

const styles = StyleSheet.create({
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: THEME.spacing.lg,
    paddingVertical: THEME.spacing.md,
    backgroundColor: THEME.colors.bg,
    borderBottomWidth: 1,
    borderBottomColor: THEME.colors.cardBorder,
  },
  iconBox: {
    width: 36,
    height: 36,
    alignItems: 'center',
    justifyContent: 'center',
  },
  shieldIcon: {
    fontSize: 22,
    color: THEME.colors.cyan,
  },
  brand: {
    fontFamily: THEME.font.mono,
    fontSize: 20,
    fontWeight: 'bold',
    color: THEME.colors.cyan,
    letterSpacing: 4,
  },
  profileCircle: {
    width: 32,
    height: 32,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: THEME.colors.cyan,
    alignItems: 'center',
    justifyContent: 'center',
  },
  profileIcon: { fontSize: 16 },
});

export default AppHeader;
