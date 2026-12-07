// Chạy: docker run --rm -v "${PWD}/web:/app" -w /app node:26.13.1-slim node --test test_overview.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { applyLive, badgeOf, isOffline } from './src/lib/overview.ts';

const reading = (time, worst_level = 2) => ({ time, worst_level });
const dev = (over = {}) => ({ device_id: 'node-01', state: 'online', last_seen: null, open_alerts: [], reading: reading('2026-12-07T01:00:00+00:00'), ...over });

test('offline theo state hoặc theo cảnh báo', () => {
    assert.equal(isOffline(dev()), false);
    assert.equal(isOffline(dev({ state: 'unknown' })), false);
    assert.equal(isOffline(dev({ state: 'offline' })), true);
    assert.equal(isOffline(dev({ open_alerts: [{ type: 'offline' }] })), true);
});

test('nhãn bậc', () => {
    assert.deepEqual(badgeOf(dev()), { level: 2, note: '' });
    assert.equal(badgeOf(dev({ reading: null })).note, 'Chưa có số đo');
    assert.equal(badgeOf(dev({ state: 'offline' })).note, 'Số đo cũ');
    assert.equal(badgeOf(dev({ reading: reading('x', null) })).note, 'Chưa hợp lệ');
});

test('ghép sự kiện SSE', () => {
    const list = [dev(), dev({ device_id: 'node-02' })];
    const event = (time) => ({ device_id: 'node-01', site: 'home', last_seen: time, time, worst_level: 4 });

    const [a, b] = applyLive(list, 'telemetry', event('2026-12-07T01:00:15+00:00'));
    assert.deepEqual([a.reading.worst_level, a.last_seen, a.reading.device_id], [4, '2026-12-07T01:00:15+00:00', undefined]);
    assert.equal(b, list[1]);

    assert.equal(applyLive(list, 'telemetry', event('2026-12-07T00:59:00+00:00'))[0], list[0]); // tin cũ bị bỏ
    assert.equal(applyLive(list, 'status', { device_id: 'node-01', state: 'offline' })[0].state, 'offline');
});
