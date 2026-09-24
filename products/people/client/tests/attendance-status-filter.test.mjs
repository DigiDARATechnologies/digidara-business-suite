import { test } from 'node:test';
import assert from 'node:assert/strict';

const {
    ATTENDANCE_STATUS_FILTERS,
    isAttendanceStatusFilter,
    matchesAttendanceStatus,
} = await import('../src/lib/attendance-status.ts');

test('present filter lists on-time attendance only', () => {
    assert.equal(matchesAttendanceStatus('Present', 'present'), true);
    assert.equal(matchesAttendanceStatus('Active', 'present'), true);
});

test('present filter excludes late arrivals', () => {
    assert.equal(matchesAttendanceStatus('Late', 'present'), false);
    assert.equal(matchesAttendanceStatus('late', 'present'), false);
});

test('present filter excludes every other non-working status', () => {
    for (const status of ['WFH', 'Absent', 'On Leave', 'Company Holiday']) {
        assert.equal(matchesAttendanceStatus(status, 'present'), false, `${status} must not match present`);
    }
});

test('late filter is exclusive to late records', () => {
    assert.equal(matchesAttendanceStatus('Late', 'late'), true);
    assert.equal(matchesAttendanceStatus('Present', 'late'), false);
    assert.equal(matchesAttendanceStatus('Absent', 'late'), false);
});

test('work from home, absent and holiday filters match their own records', () => {
    assert.equal(matchesAttendanceStatus('WFH', 'wfh'), true);
    assert.equal(matchesAttendanceStatus('Absent', 'absent'), true);
    assert.equal(matchesAttendanceStatus('Company Holiday', 'holiday'), true);
    assert.equal(matchesAttendanceStatus('Present', 'holiday'), false);
});

test('leave filter matches the virtual "On Leave" records', () => {
    assert.equal(matchesAttendanceStatus('On Leave', 'leave'), true);
    assert.equal(matchesAttendanceStatus('Present', 'leave'), false);
});

test('all filter keeps every record, including blank statuses', () => {
    assert.equal(matchesAttendanceStatus('Present', 'all'), true);
    assert.equal(matchesAttendanceStatus('', 'all'), true);
    assert.equal(matchesAttendanceStatus(null, 'all'), true);
});

test('a missing filter falls back to showing everything', () => {
    assert.equal(matchesAttendanceStatus('Present', undefined), true);
    assert.equal(matchesAttendanceStatus('Late', ''), true);
});

test('matching is case and whitespace insensitive', () => {
    assert.equal(matchesAttendanceStatus('  PRESENT ', 'present'), true);
    assert.equal(matchesAttendanceStatus('late', '  LATE '), true);
});

test('url status values are validated against the supported filters', () => {
    for (const value of ATTENDANCE_STATUS_FILTERS) {
        assert.equal(isAttendanceStatusFilter(value), true);
    }
    assert.equal(isAttendanceStatusFilter('holiday'), true);
    assert.equal(isAttendanceStatusFilter('PRESENT'), true);
    assert.equal(isAttendanceStatusFilter('present '), true);
    assert.equal(isAttendanceStatusFilter('terminated'), false);
    assert.equal(isAttendanceStatusFilter(''), false);
    assert.equal(isAttendanceStatusFilter(null), false);
});
