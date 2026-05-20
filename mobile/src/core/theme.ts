/**
 * CIRO Design System — Theme
 * ---------------------------
 * Single source of truth for all colors, typography, and spacing.
 */

export const THEME = {
  colors: {
    // Backgrounds
    bg:          '#0d1117',   // main screen background
    card:        '#111827',   // card / panel background
    cardBorder:  '#1f2937',   // subtle card border
    cardActive:  '#162032',   // active/selected card

    // Brand
    cyan:        '#00E5FF',   // primary brand accent (labels, active icons)
    cyanDim:     '#0a3a42',   // translucent cyan for card borders
    cyanGlow:    'rgba(0,229,255,0.15)',

    // Threat levels
    clear:       '#2ECC71',   // all-clear green
    verifying:   '#F4A460',   // sandy orange — verifying
    alertRed:    '#E74C3C',   // active threat red
    alertBg:     'rgba(231,76,60,0.15)',

    // Text
    textPrimary: '#E0E0E0',
    textMuted:   '#6B7280',
    textCyan:    '#00E5FF',
    textOrange:  '#F4A460',
    textRed:     '#E74C3C',
    white:       '#FFFFFF',

    // Status dots
    dotGreen:    '#00FF88',
    dotOrange:   '#F4A460',
    dotRed:      '#E74C3C',
  },

  font: {
    mono: 'monospace' as const,
  },

  spacing: {
    xs: 4,
    sm: 8,
    md: 12,
    lg: 16,
    xl: 24,
    xxl: 32,
  },

  radius: {
    sm: 4,
    md: 8,
    lg: 12,
  },
};

export type ThemeColors = typeof THEME.colors;
