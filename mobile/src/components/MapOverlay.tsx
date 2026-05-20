/**
 * MapOverlay Component
 * ---------------------
 * Renders PostGIS-backed incident polygons and the 200 m proximity bubble
 * as overlay layers on top of the MapScreen's map view.
 *
 * Props:
 *   incidents    — array of IncidentSummary objects from the proximity API
 *   userLocation — current {lat, lon} from useLocationTracking hook
 *   radiusM      — proximity bubble radius in metres (default 200)
 *
 * TODO: Implement using react-native-maps / MapboxGL overlay API
 * TODO: Colour-code circles by incident severity (1=green … 5=red)
 * TODO: Add animated pulse effect on the user's 200 m bubble
 */

import React from 'react';
// TODO: import MapView, { Circle, Polygon } from 'react-native-maps';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface IncidentSummary {
  id: string;
  event_type: string;
  severity: number;
  title: string;
  location: { lat: number; lon: number };
  distance_m?: number;
}

interface MapOverlayProps {
  incidents: IncidentSummary[];
  userLocation: { lat: number; lon: number } | null;
  radiusM?: number;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export const MapOverlay: React.FC<MapOverlayProps> = ({
  incidents,
  userLocation,
  radiusM = 200,
}) => {
  // TODO: Render a semi-transparent Circle for each incident's affected_radius
  // TODO: Render the 200 m user bubble as a dashed animated circle
  // TODO: Render incident marker pins with severity colour coding

  return null; // stub
};

export default MapOverlay;
