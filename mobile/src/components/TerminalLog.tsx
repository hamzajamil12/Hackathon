/**
 * TerminalLog Component
 * ----------------------
 * Streams Antigravity audit-trace steps in real time via API polling.
 */

import React, { useEffect, useState, useRef } from 'react';
import { FlatList, StyleSheet, Text, View } from 'react-native';
import { API_URL, COLORS } from '../core/config';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface LogEntry {
  id: string;
  timestamp: string;
  agent_name: string;
  message: string;
  is_error?: boolean;
}

interface TerminalLogProps {
  traceId: string | null;
  maxLines?: number;
}

// ---------------------------------------------------------------------------
// Typewriter Effect Component
// ---------------------------------------------------------------------------
const TypewriterText: React.FC<{ text: string; isError?: boolean }> = ({ text, isError }) => {
  const [displayedText, setDisplayedText] = useState('');

  useEffect(() => {
    let index = 0;
    const intervalId = setInterval(() => {
      setDisplayedText((prev) => {
        if (index < text.length) {
          const nextStr = prev + text.charAt(index);
          index++;
          return nextStr;
        }
        clearInterval(intervalId);
        return prev;
      });
    }, 15); // "Pulse" speed

    return () => clearInterval(intervalId);
  }, [text]);

  return (
    <Text style={[styles.line, isError ? styles.errorLine : styles.successLine]}>
      {displayedText}
    </Text>
  );
};

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export const TerminalLog: React.FC<TerminalLogProps> = ({
  traceId,
  maxLines = 50,
}) => {
  const [logEntries, setLogEntries] = useState<LogEntry[]>([]);
  const flatListRef = useRef<FlatList>(null);
  const activeTraceIdRef = useRef<string | null>(traceId);

  useEffect(() => {
    let intervalId: NodeJS.Timeout;

    const MOCK_LOGS: LogEntry[] = [
      { id:'m0', timestamp: new Date().toLocaleTimeString(), agent_name:'INGESTOR', message:'[BOOT] CIRO pipeline initialised. Waiting for signals...', is_error:false },
      { id:'m1', timestamp: new Date().toLocaleTimeString(), agent_name:'SKEPTIC',  message:'[STANDBY] Cross-reference engine ready. Open-Meteo link: OK', is_error:false },
      { id:'m2', timestamp: new Date().toLocaleTimeString(), agent_name:'ORACLE',   message:'[READY] Predictive model loaded. Coverage: Islamabad, Lahore, Karachi', is_error:false },
      { id:'m3', timestamp: new Date().toLocaleTimeString(), agent_name:'TACTICIAN',message:'[READY] 6 resource units online. WR-ALPHA-1, FT-LAHORE-3 en_route', is_error:false },
      { id:'m4', timestamp: new Date().toLocaleTimeString(), agent_name:'INGESTOR', message:'[ACTIVE] Signal received: "G-10 mein pani bhar gaya hai" — processing...', is_error:false },
      { id:'m5', timestamp: new Date().toLocaleTimeString(), agent_name:'INGESTOR', message:'[OUTPUT] event_type=FLOOD, severity=5, confidence=0.91, location=G-10 Islamabad', is_error:false },
      { id:'m6', timestamp: new Date().toLocaleTimeString(), agent_name:'SKEPTIC',  message:'[VERIFY] Open-Meteo: precipitation=68mm. 3 sources corroborate. VERIFIED.', is_error:false },
      { id:'m7', timestamp: new Date().toLocaleTimeString(), agent_name:'ORACLE',   message:'[PREDICT] Spread velocity=2.5m/s, TTI=14min, impact_zone polygon generated', is_error:false },
      { id:'m8', timestamp: new Date().toLocaleTimeString(), agent_name:'TACTICIAN',message:'[ALLOCATE] WR-ALPHA-1 assigned. Strategy: Reroute via Margalla Road + water rescue', is_error:false },
      { id:'m9', timestamp: new Date().toLocaleTimeString(), agent_name:'SIMULATOR', message:'[DISPATCH] WR-ALPHA-1 → en_route. AMB-ISB-4 pre-positioned. Trace: completed.', is_error:false },
    ];

    const fetchLogs = async () => {
      try {
        let currentTraceId = activeTraceIdRef.current;
        
        // If no trace ID provided, fetch the latest one
        if (!currentTraceId) {
          const tracesRes = await fetch(`${API_URL}/api/v1/traces?limit=1`, { signal: AbortSignal.timeout(3000) });
          if (tracesRes.ok) {
            const data = await tracesRes.json();
            if (data.items && data.items.length > 0) {
              currentTraceId = data.items[0].id;
              activeTraceIdRef.current = currentTraceId;
            }
          }
        }

        if (currentTraceId) {
          const stepsRes = await fetch(`${API_URL}/api/v1/traces/${currentTraceId}/steps`, { signal: AbortSignal.timeout(3000) });
          if (stepsRes.ok) {
            const data = await stepsRes.json();
            if (data.thoughts) {
              const entries: LogEntry[] = data.thoughts.map((thought: any) => ({
                id: thought.agent_id || thought.step_index.toString(),
                timestamp: new Date(thought.timestamp).toLocaleTimeString(),
                agent_name: thought.agent_name.toUpperCase(),
                message: thought.message,
                is_error: thought.is_error,
              }));

              setLogEntries((prev) => {
                const prevIds = new Set(prev.map(e => e.id));
                const newEntries = entries.filter(e => !prevIds.has(e.id));
                if (newEntries.length === 0) return prev;
                const updated = [...prev, ...newEntries];
                return updated.length > maxLines ? updated.slice(updated.length - maxLines) : updated;
              });
            }
          }
        } else {
          // Backend reachable but no traces yet — show mock
          setLogEntries(prev => prev.length === 0 ? MOCK_LOGS : prev);
        }
      } catch {
        // Network unreachable — show mock logs silently
        setLogEntries(prev => prev.length === 0 ? MOCK_LOGS : prev);
      }
    };

    fetchLogs();
    intervalId = setInterval(fetchLogs, 5000);

    return () => clearInterval(intervalId);
  }, [traceId, maxLines]);

  return (
    <View style={styles.container}>
      <Text style={styles.header}>&gt; ANTIGRAVITY TRACE ACTIVE...</Text>
      <FlatList
        ref={flatListRef}
        data={logEntries}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => (
          <TypewriterText 
            text={`[${item.timestamp}] [${item.agent_name}] > ${item.message}`} 
            isError={item.is_error}
          />
        )}
        onContentSizeChange={() => flatListRef.current?.scrollToEnd({ animated: true })}
        onLayout={() => flatListRef.current?.scrollToEnd({ animated: true })}
      />
    </View>
  );
};

// ---------------------------------------------------------------------------
// Styles
// ---------------------------------------------------------------------------

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.darkBg,
    padding: 10,
  },
  header: {
    fontFamily: 'monospace',
    fontSize: 12,
    color: COLORS.sandyBeige,
    marginBottom: 8,
    fontWeight: 'bold',
  },
  line: {
    fontFamily: 'monospace',
    fontSize: 11,
    lineHeight: 18,
    marginBottom: 4,
  },
  successLine: {
    color: COLORS.emeraldGreen,
  },
  errorLine: {
    color: COLORS.alertRed,
  },
});

export default TerminalLog;
