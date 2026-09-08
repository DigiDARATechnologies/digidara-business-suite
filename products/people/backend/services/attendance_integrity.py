"""Tenant-scoped attendance session and geofence invariants."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math


MAX_GPS_ACCURACY_METERS = Decimal("50")
MAX_GPS_TOLERANCE_METERS = Decimal("25")


class AttendanceError(ValueError):
    pass


def finite_decimal(value, label, minimum=None, maximum=None):
    if isinstance(value, bool):
        raise AttendanceError(f"Invalid {label}")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise AttendanceError(f"Invalid {label}")
    if not result.is_finite() or (minimum is not None and result < minimum) or (maximum is not None and result > maximum):
        raise AttendanceError(f"Invalid {label}")
    return result


def coordinates(latitude, longitude):
    return (finite_decimal(latitude, "latitude", Decimal("-90"), Decimal("90")),
            finite_decimal(longitude, "longitude", Decimal("-180"), Decimal("180")))


def accuracy(value):
    return finite_decimal(0 if value is None else value, "accuracy", Decimal("0"), MAX_GPS_ACCURACY_METERS)


def distance_meters(latitude, longitude, office_latitude, office_longitude):
    lat, lon = coordinates(latitude, longitude)
    office_lat, office_lon = coordinates(office_latitude, office_longitude)
    lat1, lon1, lat2, lon2 = map(math.radians, map(float, (lat, lon, office_lat, office_lon)))
    dlat, dlon = lat2-lat1, lon2-lon1
    value = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return Decimal(str(6371000 * 2 * math.atan2(math.sqrt(value), math.sqrt(1-value))))


def geofence(cursor, tenant_id, latitude, longitude, supplied_accuracy, office_latitude, office_longitude, radius):
    cursor.execute("SELECT gps_fence FROM company_profile WHERE tenant_id=%s ORDER BY id DESC LIMIT 1", (tenant_id,))
    profile = cursor.fetchone()
    enabled = profile is None or bool(profile.get("gps_fence") if isinstance(profile, dict) else profile[0])
    if not enabled:
        return {"enabled": False, "distance": Decimal("0"), "radius": Decimal(str(radius)), "accuracy": Decimal("0"), "effective_radius": Decimal(str(radius))}
    radius_value = finite_decimal(radius, "configured radius", Decimal("0"))
    gps_accuracy = accuracy(supplied_accuracy)
    measured = distance_meters(latitude, longitude, office_latitude, office_longitude)
    effective = radius_value + min(gps_accuracy, MAX_GPS_TOLERANCE_METERS)
    if measured > effective:
        raise AttendanceError("GPS validation failed")
    return {"enabled": True, "distance": measured, "radius": radius_value, "accuracy": gps_accuracy, "effective_radius": effective}


def lock_employee(cursor, tenant_id, employee_id, require_active=True):
    cursor.execute("SELECT id,first_name,last_name,status FROM employees WHERE tenant_id=%s AND id=%s FOR UPDATE", (tenant_id, employee_id))
    employee = cursor.fetchone()
    if not employee:
        raise AttendanceError("Employee not found")
    if require_active and str(employee.get("status") or "").strip().lower() != "active":
        raise AttendanceError("Inactive employees cannot record attendance")
    return employee


def approved_full_day_leave(cursor, tenant_id, employee_id, business_date):
    cursor.execute("""SELECT id,total_days FROM leave_requests WHERE tenant_id=%s AND employee_id=%s
                    AND LOWER(TRIM(status))='approved' AND %s BETWEEN start_date AND end_date
                    ORDER BY id LIMIT 1 FOR UPDATE""", (tenant_id, employee_id, business_date))
    row = cursor.fetchone()
    return bool(row and Decimal(str(row.get("total_days") or 0)) >= 1)


def validate_checkout(checkin_time, checkout_time):
    if not isinstance(checkin_time, datetime) or not isinstance(checkout_time, datetime) or checkout_time < checkin_time:
        raise AttendanceError("Checkout cannot precede check-in")
