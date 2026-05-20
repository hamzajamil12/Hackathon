/**
 * Core Configuration
 * -------------------
 * Manages environment variables and application-wide settings.
 */

// Uses EXPO_PUBLIC_* variables to ensure they are bundled by Metro.
// In development, this points to your local machine's IP (not localhost) 
// if running on a physical device, e.g., http://192.168.1.100:8000
// IMPORTANT: Replace the IP below with your laptop's actual local IP for testing on physical devices.
export const API_URL = process.env.EXPO_PUBLIC_API_URL || "http://192.168.1.7:8000";

export const COLORS = {
  emeraldGreen: "#50C878", // Clear
  sandyBeige: "#F4A460",   // Verifying
  alertRed: "#E74C3C",     // Active
  darkBg: "#121212",
  silverMap: "#B0B0B0",
};

export const THEME = {
  font: {
    mono: 'monospace',
  },
  colors: {
    bg: '#0a0f1e',
    card: '#161b22',
    cardBorder: '#30363d',
    textPrimary: '#c9d1d9',
    textMuted: '#8b949e',
    cyan: '#00e5ff',
    cyanDim: 'rgba(0, 229, 255, 0.3)',
    alertRed: '#E74C3C',
    clear: '#50C878',
    dotOrange: '#F4A460',
  },
  spacing: {
    sm: 8,
    md: 12,
    lg: 16,
    xl: 20,
    xxl: 24,
  },
  radius: {
    sm: 4,
    md: 8,
    lg: 12,
  }
};
