// Chạy: docker run --rm -v "${PWD}/web:/app" -w /app node:26.13.1-slim node --test test_overview.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { ahtMissing, applyLive, badgeOf, barPos, ensNote, isOffline, thresholdsFor } from './src/lib/overview.ts';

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

test('vị trí trên thanh 5 đoạn', () => {
    const tvoc = [65, 220, 650, 2200];
    assert.deepEqual([0, ...tvoc, 4400, 9999].map((v) => barPos(v, tvoc)), [0, 0.2, 0.4, 0.6, 0.8, 1, 1]);
    assert.equal(barPos(32.5, tvoc), 0.1);
    assert.equal(barPos(-1, tvoc), 0);
});

test('ngưỡng riêng của thiết bị ghi đè ngưỡng chung', () => {
    const rule = (scope, severity, open_at, metric = 'eco2_ppm') => ({ scope, severity, open_at, metric });
    const rules = [rule('node-01', 'warn', 1200), rule('*', 'warn', 1000), rule('*', 'critical', 1500), rule('*', 'warn', 650, 'tvoc_ppb')];
    assert.deepEqual(thresholdsFor(rules, 'node-01', 'eco2_ppm'), { warn: 1200, critical: 1500 });
    assert.deepEqual(thresholdsFor(rules, 'node-02', 'eco2_ppm'), { warn: 1000, critical: 1500 });
    assert.deepEqual(thresholdsFor([], 'node-01', 'eco2_ppm'), {});
});

test('ghi chú cảm biến', () => {
    const r = (sens, ens_valid) => ({ sens, ens_valid });
    assert.equal(ensNote(r(3, 0)), null);
    assert.equal(ensNote(r(null, 0)), null);
    assert.equal(ensNote(r(3, 1)), 'Đang làm nóng');
    assert.equal(ensNote(r(3, 2)), 'Chạy lần đầu');
    assert.equal(ensNote(r(3, 3)), 'Số đo không hợp lệ');
    assert.equal(ensNote(r(3, null)), 'Không rõ trạng thái ENS160');
    assert.equal(ensNote(r(1, 3)), 'Không thấy ENS160');
    assert.deepEqual([ahtMissing(r(2, 0)), ahtMissing(r(3, 0)), ahtMissing(r(null, 0))], [true, false, false]);
});
