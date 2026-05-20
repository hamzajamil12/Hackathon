/**
 * Shared Incident Store
 * ----------------------
 * A lightweight global state for sharing selected incident between tabs.
 * When user taps an incident in LogsScreen/ComsScreen, the incident is stored
 * here. The MapScreen reads it and flies to that location.
 *
 * Uses a simple event-emitter pattern (no Redux/Context) to keep it lean.
 */

import { NearbyIncident } from '../hooks/useLocationTracking';

type Listener = (incident: NearbyIncident | null) => void;

let _selectedIncident: NearbyIncident | null = null;
const _listeners: Set<Listener> = new Set();

export const IncidentStore = {
  get(): NearbyIncident | null {
    return _selectedIncident;
  },

  set(incident: NearbyIncident | null): void {
    _selectedIncident = incident;
    _listeners.forEach((fn) => fn(incident));
  },

  subscribe(listener: Listener): () => void {
    _listeners.add(listener);
    return () => _listeners.delete(listener);
  },
};
