import { useState, useCallback } from 'react';
import { useToast } from './use-toast';
import { fetchWithAuth } from '@/lib/fetch-with-auth';

// ─── Types ───────────────────────────────────────────────────────────────────

export interface CheckInSession {
  id: number;
  employee_id: number;
  checkin_time: string;
  checkout_time: string | null;
  session_number: number;
  latitude: number | null;
  longitude: number | null;
  work_mode?: 'Office' | 'WFH';
  status: string;
}

interface TodayStatusResponse {
  success: boolean;
  checkedIn: boolean;         // true = currently inside a session with no checkout
  sessions: CheckInSession[];
  sessionsUsed: number;
  sessionsRemaining: number;
  data?: CheckInSession;      // latest session (backward compat)
  message?: string;
}

// ─── Office Configuration ─────────────────────────────────────────────────────

const DEBUG_USE_MY_LOCATION_AS_OFFICE = false;
const OFFICE_LATITUDE               = 10.8315; // Trichy Office
const OFFICE_LONGITUDE              = 78.6937; // Trichy Office
const MAX_ALLOWED_RADIUS_METERS     = 100;
const MAX_SESSIONS_PER_DAY          = 3;
const BYPASS_GEOFENCING             = true;

// ─── Helpers ──────────────────────────────────────────────────────────────────

function calculateDistance(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371e3; // meters
  const phi1 = lat1 * Math.PI / 180;
  const phi2 = lat2 * Math.PI / 180;
  const dPhi = (lat2 - lat1) * Math.PI / 180;
  const dLambda = (lon2 - lon1) * Math.PI / 180;

  const a =
    Math.sin(dPhi / 2) * Math.sin(dPhi / 2) +
    Math.cos(phi1) * Math.cos(phi2) *
    Math.sin(dLambda / 2) * Math.sin(dLambda / 2);

  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));

  return R * c;
}

// ─── Hook ─────────────────────────────────────────────────────────────────────

export function useCheckInReliable() {
  const [isCheckingIn, setIsCheckingIn]       = useState(false);
  const [isCheckingOut, setIsCheckingOut]     = useState(false);
  const [isLoadingStatus, setIsLoadingStatus] = useState(false);
  const [todayStatus, setTodayStatus]         = useState<TodayStatusResponse | null>(null);
  const [gpsError, setGpsError]               = useState<string | null>(null);
  const { toast } = useToast();

  const getOfficeLocation = () => {
    return { lat: OFFICE_LATITUDE, lng: OFFICE_LONGITUDE };
  };

  // ── Fetch today's sessions ────────────────────────────────────────────────

  const checkTodayStatus = useCallback(async (employeeId: number) => {
    if (!employeeId) return;
    setIsLoadingStatus(true);
    setGpsError(null);
    try {
      const response = await fetchWithAuth(`/api/checkin/today/${employeeId}`);
      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }
      
      const contentType = response.headers.get('content-type');
      if (!contentType || !contentType.includes('application/json')) {
        const text = await response.text();
        console.error('Expected JSON, got:', text);
        throw new Error('Server returned invalid data format');
      }

      const result: TodayStatusResponse = await response.json();
      if (result.success) {
        setTodayStatus(result);
        setGpsError(null); // Clear errors on success
      } else {
        setGpsError(result.message || 'Failed to load status');
      }
    } catch (error: any) {
      console.error('Error checking today\'s status:', error);
      if (error.name !== 'AbortError') {
        // Distinguish between actual network failure and response processing error
        const msg = error.message.includes('status') 
          ? `Backend unreachable: ${error.message}` 
          : 'Network connectivity interrupted. Please check your signal.';
        setGpsError(msg);
      }
    } finally {
      setIsLoadingStatus(false);
    }
  }, []);

  // ── Get GPS location ──────────────────────────────────────────────────────

  const getCurrentLocation = useCallback(async (): Promise<{
    latitude: number;
    longitude: number;
    accuracy: number;
  }> => {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) {
        reject(new Error('Geolocation is not supported by your browser.'));
        return;
      }

      const options = {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0
      };

      navigator.geolocation.getCurrentPosition(
        (position) => {
          const { latitude, longitude, accuracy } = position.coords;
          resolve({ latitude, longitude, accuracy });
        },
        (error) => {
          let errorMessage = '';
          if (error.code === 1) {
            errorMessage = "Location permission denied. Please enable GPS.";
          } else if (error.code === 2) {
            errorMessage = "Location unavailable. Try again.";
          } else {
            errorMessage = "GPS timeout. Please retry.";
          }
          reject(new Error(errorMessage));
        },
        options
      );
    });
  }, []);

  // ── Handle Check-In ───────────────────────────────────────────────────────

  const handleCheckIn = useCallback(async (employeeId: number): Promise<boolean> => {
    if (!employeeId) return false;
    setIsCheckingIn(true);
    setGpsError(null);

    try {
      const sessionsUsed = todayStatus?.sessionsUsed ?? 0;
      if (sessionsUsed >= MAX_SESSIONS_PER_DAY) {
        toast({
          title: '⛔ Maximum Sessions Reached',
          description: `You have used all ${MAX_SESSIONS_PER_DAY} check-in sessions for today.`,
          variant: 'destructive',
        });
        return false;
      }

      toast({
        title: '📍 Getting Your Location',
        description: 'Please allow location access while we detect your position...',
      });

      const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
      if (!isMobile) {
        toast({
          title: '📱 Device Recommendation',
          description: 'For accurate location, use a mobile device.',
          variant: 'default',
        });
      }

      const location = await getCurrentLocation();
      const { latitude, longitude, accuracy } = location;

      const officeCoords = { lat: OFFICE_LATITUDE, lng: OFFICE_LONGITUDE };
      const distance = calculateDistance(latitude, longitude, officeCoords.lat, officeCoords.lng);

      // Apply Accuracy Tolerance
      const effectiveRadius = MAX_ALLOWED_RADIUS_METERS + accuracy;

      if (!BYPASS_GEOFENCING && distance > effectiveRadius) {
        throw new Error(`You are ${Math.round(distance)} meters away from office`);
      }

      toast({
        title: '✅ Location Verified',
        description: `${distance.toFixed(1)}m from office (Accuracy: ±${Math.round(accuracy)}m). Processing check-in...`,
      });

      const response = await fetchWithAuth('/api/checkin', {
        method: 'POST',
        body: JSON.stringify({ employee_id: employeeId, latitude, longitude, distance, accuracy }),
      });

      const contentType = response.headers.get('content-type');
      if (!contentType || !contentType.includes('application/json')) {
        throw new Error('Server returned invalid data format');
      }

      const result = await response.json();

      if (!response.ok || !result.success) {
        if (result.maxSessionsReached) {
          toast({
            title: '⛔ No More Sessions',
            description: `You have used all ${MAX_SESSIONS_PER_DAY} check-in sessions for today.`,
            variant: 'destructive',
          });
        } else if (result.alreadyCheckedIn) {
          toast({
            title: 'Already Checked In',
            description: 'You have an active session. Please check out first.',
            variant: 'destructive',
          });
        } else {
          throw new Error(result.message || 'Check-in failed');
        }
        return false;
      }

      const sessionNum = result.sessionNumber ?? 1;
      const remaining  = result.sessionsRemaining ?? 0;

      toast({
        title: `✅ Session ${sessionNum} Started`,
        description: `Checked in at ${new Date().toLocaleTimeString()}. ${remaining > 0 ? `${remaining} session${remaining > 1 ? 's' : ''} remaining today.` : 'This is your last session for today.'}`,
        duration: 4000,
      });

      await checkTodayStatus(employeeId);
      setGpsError(null);
      return true;

    } catch (error: any) {
      console.error('Check-in error:', error);
      setGpsError(error.message || 'Unknown error occurred');
      toast({
        title: 'Check-In Failed',
        description: error.message || 'Unable to complete check-in. Please try again.',
        variant: 'destructive',
        duration: 5000,
      });
      return false;
    } finally {
      setIsCheckingIn(false);
    }
  }, [toast, getCurrentLocation, checkTodayStatus, todayStatus]);

  // ── Handle Check-Out ──────────────────────────────────────────────────────

  const handleWorkFromHomeCheckIn = useCallback(async (employeeId: number): Promise<boolean> => {
    if (!employeeId) return false;
    setIsCheckingIn(true);
    setGpsError(null);

    try {
      const sessionsUsed = todayStatus?.sessionsUsed ?? 0;
      if (sessionsUsed >= MAX_SESSIONS_PER_DAY) {
        toast({
          title: 'Maximum Sessions Reached',
          description: `You have used all ${MAX_SESSIONS_PER_DAY} work sessions for today.`,
          variant: 'destructive',
        });
        return false;
      }

      const response = await fetchWithAuth('/api/checkin', {
        method: 'POST',
        body: JSON.stringify({ employee_id: employeeId, work_mode: 'WFH' }),
      });
      const result = await response.json();

      if (!response.ok || !result.success) {
        throw new Error(result.message || 'Unable to start Work From Home.');
      }

      toast({
        title: 'Work From Home Started',
        description: `Your work timer started at ${new Date().toLocaleTimeString()}. Check out when you finish working.`,
        duration: 5000,
      });
      await checkTodayStatus(employeeId);
      return true;
    } catch (error: any) {
      setGpsError(error.message || 'Unable to start Work From Home.');
      toast({
        title: 'WFH Check-In Failed',
        description: error.message || 'Please try again.',
        variant: 'destructive',
      });
      return false;
    } finally {
      setIsCheckingIn(false);
    }
  }, [toast, checkTodayStatus, todayStatus]);

  const handleCheckOut = useCallback(async (employeeId: number): Promise<boolean> => {
    if (!employeeId) return false;
    setIsCheckingOut(true);
    try {
      const activeSession = todayStatus?.sessions?.find(session => !session.checkout_time);
      if (activeSession?.work_mode === 'WFH') {
        const remoteResponse = await fetchWithAuth('/api/checkout', {
          method: 'POST',
          body: JSON.stringify({ employee_id: employeeId, work_mode: 'WFH' }),
        });
        const remoteResult = await remoteResponse.json();

        if (!remoteResponse.ok || !remoteResult.success) {
          throw new Error(remoteResult.message || 'Could not end Work From Home.');
        }

        toast({
          title: 'Work From Home Ended',
          description: `Checked out at ${new Date().toLocaleTimeString()}. Your work time has been recorded.`,
          duration: 4000,
        });
        await checkTodayStatus(employeeId);
        return true;
      }

      toast({
        title: '📍 Verifying Checkout Location',
        description: 'Enforcing geofence protocol...',
      });

      const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
      if (!isMobile) {
        toast({
          title: '📱 Device Recommendation',
          description: 'For accurate location, use a mobile device.',
          variant: 'default',
        });
      }

      const location = await getCurrentLocation();
      const { latitude, longitude, accuracy } = location;

      const officeCoords = { lat: OFFICE_LATITUDE, lng: OFFICE_LONGITUDE };
      const distance = calculateDistance(latitude, longitude, officeCoords.lat, officeCoords.lng);

      // Apply Accuracy Tolerance
      const effectiveRadius = MAX_ALLOWED_RADIUS_METERS + accuracy;

      if (!BYPASS_GEOFENCING && distance > effectiveRadius) {
        throw new Error(`You are ${Math.round(distance)} meters away from office`);
      }

      const response = await fetchWithAuth('/api/checkout', {
        method: 'POST',
        body: JSON.stringify({ employee_id: employeeId, latitude, longitude, distance, accuracy }),
      });

      const contentType = response.headers.get('content-type');
      if (!contentType || !contentType.includes('application/json')) {
        throw new Error('Server returned invalid data format');
      }

      const result = await response.json();

      if (!response.ok || !result.success) {
        toast({
          title: 'Check-Out Failed',
          description: result.message || 'Could not record checkout.',
          variant: 'destructive',
        });
        return false;
      }

      const sessionNum = result.sessionNumber ?? 1;
      const remaining  = result.sessionsRemaining ?? 0;

      toast({
        title: `👋 Session ${sessionNum} Ended`,
        description: remaining > 0
          ? `Checked out at ${new Date().toLocaleTimeString()}. You can check in ${remaining} more time${remaining > 1 ? 's' : ''} today.`
          : `Checked out at ${new Date().toLocaleTimeString()}. That's all your sessions for today.`,
        duration: 4000,
      });

      await checkTodayStatus(employeeId);
      return true;

    } catch (error: any) {
      console.error('Check-out error:', error);
      toast({
        title: 'Check-Out Failed',
        description: error.message || 'Network error. Please try again.',
        variant: 'destructive',
      });
      return false;
    } finally {
      setIsCheckingOut(false);
    }
  }, [toast, checkTodayStatus, todayStatus]);

  // ── Utility ───────────────────────────────────────────────────────────────

  const clearTodayStatus = useCallback(() => {
    setTodayStatus(null);
    setGpsError(null);
  }, []);

  const clearGpsError = useCallback(() => {
    setGpsError(null);
  }, []);

  return {
    isCheckingIn,
    isCheckingOut,
    isLoadingStatus,
    todayStatus,
    gpsError,
    handleCheckIn,
    handleWorkFromHomeCheckIn,
    handleCheckOut,
    checkTodayStatus,
    clearTodayStatus,
    clearGpsError,
    officeLatitude:  OFFICE_LATITUDE,
    officeLongitude: OFFICE_LONGITUDE,
    maxRadius:       MAX_ALLOWED_RADIUS_METERS,
    maxSessions:     MAX_SESSIONS_PER_DAY,
  };
}
