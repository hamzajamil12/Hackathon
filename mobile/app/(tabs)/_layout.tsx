import { Tabs } from 'expo-router';
import { Text } from 'react-native';
import { THEME } from '../../src/core/theme';

// Simple monospace text icons — works in Expo Go without native icon fonts
const TabIcon = ({ label, focused }: { label: string; focused: boolean }) => (
  <Text style={{
    fontFamily: 'monospace',
    fontSize: 9,
    letterSpacing: 1,
    color: focused ? THEME.colors.cyan : THEME.colors.textMuted,
    marginTop: 2,
  }}>
    {label}
  </Text>
);

export default function TabLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarStyle: {
          backgroundColor: THEME.colors.bg,
          borderTopWidth: 1,
          borderTopColor: THEME.colors.cardBorder,
          height: 62,
          paddingBottom: 8,
        },
        tabBarActiveTintColor: THEME.colors.cyan,
        tabBarInactiveTintColor: THEME.colors.textMuted,
        tabBarLabelStyle: {
          fontFamily: 'monospace',
          fontSize: 10,
          letterSpacing: 1.5,
          marginTop: -2,
        },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: 'MAP',
          tabBarIcon: ({ focused }) => (
            <Text style={{ fontSize: 20 }}>{focused ? '🗺' : '🗺'}</Text>
          ),
        }}
      />
      <Tabs.Screen
        name="coms"
        options={{
          title: 'COMS',
          tabBarIcon: ({ focused }) => (
            <Text style={{ fontSize: 20 }}>{focused ? '📡' : '📡'}</Text>
          ),
        }}
      />
      <Tabs.Screen
        name="logs"
        options={{
          title: 'LOGS',
          tabBarIcon: ({ focused }) => (
            <Text style={{ fontSize: 20 }}>{focused ? '📟' : '📟'}</Text>
          ),
        }}
      />
      <Tabs.Screen
        name="bio"
        options={{
          title: 'SIM',
          tabBarIcon: ({ focused }) => (
            <Text style={{ fontSize: 20 }}>{focused ? '⚡' : '⚡'}</Text>
          ),
        }}
      />
    </Tabs>
  );
}
