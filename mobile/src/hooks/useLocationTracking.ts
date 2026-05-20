/**
 * useLocationTracking Hook
 * -------------------------
 * Tracks device GPS and queries the CIRO Backend for proximity data.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import * as Location from 'expo-location';
import { API_URL } from '../core/config';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface GeoLocation {
  lat: number;
  lon: number;
  accuracy: number | null;
  timestamp: number;
}

export interface NearbyIncident {
  id: string;
  event_type: string;
  severity: number;
  confidence_score: number;
  title: string;
  is_active: boolean;
  distance_m: number;
  tti_minutes?: number;
  impact_zone?: {
    coordinates: number[][][]; // GeoJSON Polygon array
  };
}

export interface ProximityData {
  incidents: NearbyIncident[];
  resources_nearby: number;
  safety_status: 'CLEAR' | 'ACTIVE';
}

interface UseLocationTrackingResult {
  location: GeoLocation | null;
  proximityData: ProximityData | null;
  isHighPriorityAlert: boolean;
  error: string | null;
  isTracking: boolean;
  startTracking: () => Promise<void>;
  stopTracking: () => void;
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useLocationTracking(): UseLocationTrackingResult {
  const [location, setLocation] = useState<GeoLocation | null>(null);
  const [proximityData, setProximityData] = useState<ProximityData | null>(null);
  const [isHighPriorityAlert, setIsHighPriorityAlert] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isTracking, setIsTracking] = useState(false);

  const subscriptionRef = useRef<Location.LocationSubscription | null>(null);

  const fetchProximityData = async (lat: number, lon: number) => {
    try {
      const response = await fetch(`${API_URL}/api/v1/proximity/sync?lat=${lat}&lng=${lon}&radius_m=200`);
      if (!response.ok) throw new Error("Proximity API failed");
      
      const data = await response.json();
      
      const incidents: NearbyIncident[] = data.incidents || [];
      const isHighPriority = incidents.some(
        (inc) => inc.confidence_score > 0.7 && inc.is_active
      );

      setProximityData({
        incidents,
        resources_nearby: data.resources_nearby || 0,
        safety_status: incidents.length === 0 ? 'CLEAR' : 'ACTIVE'
      });
      setIsHighPriorityAlert(isHighPriority);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to fetch proximity data.");
    }
  };

  const startTracking = useCallback(async () => {
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== 'granted') {
        setError('Location permission denied');
        return;
      }

      subscriptionRef.current = await Location.watchPositionAsync(
        {
          accuracy: Location.Accuracy.High,
          distanceInterval: 50, // Update every 50 meters
          timeInterval: 10000,  // Or every 10 seconds
        },
        (position) => {
          const lat = position.coords.latitude;
          const lon = position.coords.longitude;
          
          setLocation({
            lat,
            lon,
            accuracy: position.coords.accuracy,
            timestamp: position.timestamp,
          });

          // Fetch backend data immediately on location update
          fetchProximityData(lat, lon);
        }
      );
      
      setIsTracking(true);
    } catch (err: any) {
      setError(err.message || 'Failed to start tracking');
    }
  }, []);

  const stopTracking = useCallback(() => {
    subscriptionRef.current?.remove();
    setIsTracking(false);
  }, []);

  useEffect(() => {
    return () => {
      subscriptionRef.current?.remove();
    };
  }, []);

  return { location, proximityData, isHighPriorityAlert, error, isTracking, startTracking, stopTracking };
}

export default useLocationTracking;
