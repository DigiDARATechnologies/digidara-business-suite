"""
DigiDARA People - Office Location Configuration
Update these coordinates with your actual office GPS location.

How to get accurate office coordinates:
1. Go to your office location
2. Open Google Maps on your phone
3. Long press on your exact location
4. Copy the latitude and longitude numbers
5. Replace the values below
"""

# ============================================================
# OFFICE LOCATION CONFIGURATION
# ============================================================

OFFICE_LOCATION = {
    'latitude': 10.7905,      # Replace with actual office latitude
    'longitude': 78.7047,     # Replace with actual office longitude
    'address': 'Office Address, City, State'  # Optional: for display
}

# Geofencing radius in meters
ALLOWED_RADIUS_METERS = 10  # Employees must be within this distance

# GPS Accuracy Settings
GPS_CONFIG = {
    'enable_high_accuracy': True,  # Use GPS instead of WiFi/cell
    'timeout_ms': 15000,          # Maximum time to get location (ms)
    'maximum_age_ms': 0,          # Don't use cached location
    'min_accuracy_meters': 50     # Reject if accuracy worse than this
}

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_office_coordinates():
    """Get office latitude and longitude"""
    return OFFICE_LOCATION['latitude'], OFFICE_LOCATION['longitude']

def get_allowed_radius():
    """Get allowed check-in radius in meters"""
    return ALLOWED_RADIUS_METERS

def get_gps_config():
    """Get GPS configuration settings"""
    return GPS_CONFIG
