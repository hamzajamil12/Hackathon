import React, { useState } from 'react';
import { Modal, StyleSheet, Text, TextInput, TouchableOpacity, View, ActivityIndicator } from 'react-native';
import { THEME } from '../core/theme';
import { API_URL } from '../core/config';

interface SignalReportFormProps {
  visible: boolean;
  onClose: () => void;
  currentLat: number | null;
  currentLon: number | null;
}

export const SignalReportForm: React.FC<SignalReportFormProps> = ({ visible, onClose, currentLat, currentLon }) => {
  const [title, setTitle] = useState('');
  const [eventType, setEventType] = useState('UNKNOWN');
  const [severity, setSeverity] = useState('3');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    if (!title) return;
    setLoading(true);
    try {
      const payload = {
        source_type: "MANUAL",
        raw_data: {
          title,
          event_type: eventType,
          severity: parseInt(severity),
        },
        location: (currentLat !== null && currentLon !== null) 
          ? { lat: currentLat, lon: currentLon } 
          : null
      };

      const res = await fetch(`${API_URL}/api/v1/signals/ingest`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        onClose();
        setTitle('');
      } else {
        console.error("Failed to submit signal", await res.text());
      }
    } catch (err) {
      console.error("Error submitting signal", err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="slide">
      <View style={styles.overlay}>
        <View style={styles.card}>
          <Text style={styles.title}>REPORT ANOMALY</Text>
          
          <Text style={styles.label}>TITLE</Text>
          <TextInput 
            style={styles.input} 
            value={title} 
            onChangeText={setTitle} 
            placeholder="e.g. Flash Flood"
            placeholderTextColor="#555"
          />

          <Text style={styles.label}>EVENT TYPE</Text>
          <View style={styles.row}>
            {['FLOOD', 'FIRE', 'CIVIL', 'UNKNOWN'].map(type => (
              <TouchableOpacity 
                key={type} 
                style={[styles.chip, eventType === type && styles.chipActive]}
                onPress={() => setEventType(type)}
              >
                <Text style={[styles.chipText, eventType === type && styles.chipTextActive]}>{type}</Text>
              </TouchableOpacity>
            ))}
          </View>

          <Text style={styles.label}>SEVERITY (1-5)</Text>
          <View style={styles.row}>
            {[1, 2, 3, 4, 5].map(lvl => (
              <TouchableOpacity 
                key={lvl} 
                style={[styles.chip, severity === String(lvl) && styles.chipActive]}
                onPress={() => setSeverity(String(lvl))}
              >
                <Text style={[styles.chipText, severity === String(lvl) && styles.chipTextActive]}>{lvl}</Text>
              </TouchableOpacity>
            ))}
          </View>

          <View style={styles.actions}>
            <TouchableOpacity style={styles.cancelBtn} onPress={onClose} disabled={loading}>
              <Text style={styles.cancelText}>CANCEL</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.submitBtn} onPress={handleSubmit} disabled={loading || !title}>
              {loading ? <ActivityIndicator color="#fff" /> : <Text style={styles.submitText}>TRANSMIT</Text>}
            </TouchableOpacity>
          </View>
        </View>
      </View>
    </Modal>
  );
};

const styles = StyleSheet.create({
  overlay: { flex: 1, backgroundColor: 'rgba(0,0,0,0.7)', justifyContent: 'center', padding: 20 },
  card: { backgroundColor: THEME.colors.card, padding: 20, borderRadius: THEME.radius.lg, borderWidth: 1, borderColor: THEME.colors.cyanDim },
  title: { color: THEME.colors.cyan, fontFamily: 'monospace', fontSize: 16, fontWeight: 'bold', marginBottom: 20 },
  label: { color: THEME.colors.textMuted, fontFamily: 'monospace', fontSize: 12, marginBottom: 8, marginTop: 12 },
  input: { backgroundColor: '#111', color: '#fff', padding: 12, borderRadius: 6, borderWidth: 1, borderColor: '#333', fontFamily: 'monospace' },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 6, borderWidth: 1, borderColor: '#333' },
  chipActive: { borderColor: THEME.colors.cyan, backgroundColor: 'rgba(0, 255, 255, 0.1)' },
  chipText: { color: THEME.colors.textMuted, fontFamily: 'monospace', fontSize: 12 },
  chipTextActive: { color: THEME.colors.cyan },
  actions: { flexDirection: 'row', justifyContent: 'flex-end', marginTop: 24, gap: 12 },
  cancelBtn: { padding: 12 },
  cancelText: { color: THEME.colors.textMuted, fontFamily: 'monospace' },
  submitBtn: { backgroundColor: THEME.colors.cyan, paddingHorizontal: 20, paddingVertical: 12, borderRadius: 6 },
  submitText: { color: '#000', fontFamily: 'monospace', fontWeight: 'bold' }
});
