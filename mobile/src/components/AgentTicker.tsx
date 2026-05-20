/**
 * AgentTicker — scrolling horizontal status ticker
 * Displays latest agent pipeline status messages.
 * Data: static demo + future Supabase realtime feed.
 */

import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';
import { THEME } from '../core/theme';

// Demo messages — replaced by realtime feed in production
const DEMO_MESSAGES = [
  '[ORACLE-9] SECTOR 4 STABLE',
  '[SKEPTIC] VERIFYING CONFLICT // SIGNAL TRUTH ACTIVE',
  '[INGESTOR] NEW SIGNAL RECEIVED: G-10 FLOOD ZONE',
  '[TACTICIAN] RESOURCE ALLOCATION: PRIORITY 1',
  '[ORACLE-9] SPREAD VELOCITY: 2.5 M/S',
];

interface AgentTickerProps {
  messages?: string[];
  dotColor?: string;
  label?: string;
}

export const AgentTicker: React.FC<AgentTickerProps> = ({
  messages = DEMO_MESSAGES,
  dotColor = THEME.colors.cyan,
  label,
}) => {
  const scrollX = useRef(new Animated.Value(0)).current;
  const [containerWidth, setContainerWidth] = useState(300);
  const fullText = messages.join('   //   ');

  useEffect(() => {
    const charWidth = 7.5; // monospace 11px ≈ 7.5px per char
    const textWidth = fullText.length * charWidth;

    const animate = () => {
      scrollX.setValue(0);
      Animated.timing(scrollX, {
        toValue: -(textWidth),
        duration: textWidth * 40,
        easing: Easing.linear,
        useNativeDriver: true,
      }).start(({ finished }) => {
        if (finished) animate();
      });
    };
    animate();

    return () => scrollX.stopAnimation();
  }, [fullText]);

  return (
    <View style={styles.container}>
      {/* Status dot */}
      <View style={[styles.dot, { backgroundColor: dotColor }]} />

      {/* Scrolling text */}
      <View style={styles.overflow}>
        <Animated.Text
          style={[styles.text, { transform: [{ translateX: scrollX }] }]}
          numberOfLines={1}
        >
          {fullText}{'   //   '}{fullText}
        </Animated.Text>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: 'rgba(0,0,0,0.6)',
    paddingHorizontal: THEME.spacing.md,
    paddingVertical: 6,
    borderRadius: THEME.radius.md,
    marginHorizontal: THEME.spacing.lg,
    marginBottom: THEME.spacing.sm,
    borderWidth: 1,
    borderColor: THEME.colors.cardBorder,
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: THEME.spacing.sm,
  },
  overflow: {
    flex: 1,
    overflow: 'hidden',
  },
  text: {
    fontFamily: THEME.font.mono,
    fontSize: 11,
    color: THEME.colors.textPrimary,
    letterSpacing: 0.5,
  },
});

export default AgentTicker;
