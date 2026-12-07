// Chạy: docker run --rm -v "${PWD}/web:/app" -w /app node:26.13.1-slim node --test test_history.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { alertAreas, describeAlert, toPoints } from './src/lib/history.ts';

const at = (min) => new Date(Date.UTC(2026, 11, 7, 0, min)).toISOString();
const ms = (min) => Date.parse(at(min));

test('chèn điểm rỗng khi mất dữ liệu quá 3 khoảng', () => {
    const rows = [0, 1, 4, 9].map((m) => ({ t: at(m), temp_c: m }));
    const pts = toPoints(rows, 60_000);
    assert.deepEqual(pts.map((p) => p.t), [ms(0), ms(1), ms(4), ms(5), ms(9)]);
    assert.deepEqual([pts[3].temp_c, pts[3].aqi, pts[4].temp_c], [null, null, 9]);
});

test('đợt cảnh báo cắt theo khoảng đang xem', () => {
    const a = (id, type, open, close) => ({ id, type, opened_at: at(open), closed_at: close === null ? null : at(close) });
    const areas = alertAreas([a(1, 'warn', 0, 20), a(2, 'critical', 30, null), a(3, 'offline', 30, null), a(4, 'warn', 0, 5)], ms(10), ms(60));
    assert.deepEqual(areas, [
        { id: 1, type: 'warn', x1: ms(10), x2: ms(20) },
        { id: 2, type: 'critical', x1: ms(30), x2: ms(60) },
    ]);
});

test('mô tả cảnh báo', () => {
    assert.equal(describeAlert({ metrics: { tvoc_ppb: 900, eco2_ppm: 1100 } }), 'TVOC 900 ppb, eCO2 1100 ppm');
    assert.equal(describeAlert({ metrics: { aqi: 4 } }), 'AQI 4');
    assert.equal(describeAlert({ problems: ['không thấy AHT21', 'x'] }), 'không thấy AHT21; x');
    assert.equal(describeAlert({ silent_s: 90 }), 'Im lặng 90 giây');
    assert.equal(describeAlert({ silent_s: 600 }), 'Im lặng 10 phút');
    assert.equal(describeAlert({}), '–');
});
