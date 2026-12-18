// Chạy: docker run --rm -v "${PWD}/web:/app" -w /app node:26.13.1-slim node --test test_patrol.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { cellRect, heatShade, windowText, levelCounts, levelMarks, nearestIndex, playStep, segments, toPixel } from './src/lib/patrol.ts';

const map = { map_id: 'hospital', resolution: 0.05, origin: [-17, -12.2], width: 672, height: 576 };
const at = (s, x, level) => ({
    time: new Date(1_800_000_000_000 + s * 1000).toISOString(), x, y: 0, yaw: 0,
    reading: level === undefined ? null : { worst_level: level },
});
const near = (got, want) => got.forEach((v, i) => assert.ok(Math.abs(v - want[i]) < 1e-6, `${got} != ${want}`));

test('đổi mét sang pixel, trục y lật', () => {
    near(toPixel(map, -17, -12.2), [0, 576]);
    near(toPixel(map, 1, 0), [360, 332]);
    near(toPixel(map, 1, 1), [360, 312]);
});

test('không nối hai điểm cách nhau quá lâu', () => {
    const s = segments([at(0, 0, 1), at(1, 1, 2), at(2, 2, 3), at(60, 3, 3), at(61, 4)], map);
    assert.deepEqual(s.map((x) => [x.i, x.level]), [[1, 2], [2, 3], [4, null]]);
    // lượt lấy thưa (mỗi 20 giây một điểm) vẫn được nối liền
    assert.equal(segments([at(0, 0), at(20, 1), at(40, 2), at(60, 3)], map).length, 3);
    assert.deepEqual(segments([at(0, 0)], map), []);
});

test('số bậc: một nhãn giữa mỗi đoạn, bậc cao giữ chỗ trước', () => {
    const pts = [at(0, 0, 1), at(1, 1, 1), at(2, 2, 1), at(3, 3, 4), at(4, 4, 5), at(5, 5)];
    assert.deepEqual(levelMarks(pts, map, 1).map((m) => [m.i, m.level]), [[4, 5], [3, 4], [1, 1]]);
    // cách nhau 20 px mỗi mét: đòi cách 30 px thì bậc 4 sát bậc 5 bị bỏ, không phải ngược lại
    assert.deepEqual(levelMarks(pts, map, 30).map((m) => m.level), [5, 1]);
    assert.deepEqual(levelMarks([at(0, 0), at(1, 1)], map, 1), []);
    assert.deepEqual(levelMarks([], map, 1), []);
});

test('bấm lên bản đồ chọn điểm gần nhất', () => {
    const pts = [at(0, 0), at(1, 1), at(2, 2)];
    const [x, y] = toPixel(map, 1.1, 0);
    assert.equal(nearestIndex(pts, map, x, y, 20), 1);
    assert.equal(nearestIndex(pts, map, x, y + 100, 20), null);
});

test('đếm theo bậc và bước tua', () => {
    assert.deepEqual(levelCounts([at(0, 0, 1), at(1, 0, 5), at(2, 0, 5), at(3, 0), at(4, 0, null)]), [2, 1, 0, 0, 0, 2]);
    assert.equal(playStep(56), 1);
    assert.equal(playStep(2000), 7);
});

test('ô heatmap nằm đúng chỗ và trùng với đường đi (cùng toPixel)', () => {
    // ô (19, 41) cạnh 0,5 m: mép trái 190 px, mép trên 576 - 42 * 10 = 156 px, cạnh 10 px
    const r = cellRect(map, 0.5, { ix: 19, iy: 41 });
    near([r.x, r.y, r.size], [190, 156, 10]);
    // điểm (-7,4; 8,5) thuộc ô đó nên phải rơi vào trong hình vuông
    const [px, py] = toPixel(map, -7.4, 8.5);
    assert.ok(px >= r.x && px < r.x + r.size && py >= r.y && py < r.y + r.size, `${px},${py}`);
    // ô nằm dưới (iy nhỏ hơn) thì ở thấp hơn trên ảnh
    assert.ok(cellRect(map, 0.5, { ix: 19, iy: 40 }).y > r.y);
});

test('độ đậm theo thang cố định 0..vmax', () => {
    assert.deepEqual([heatShade(0, 2), heatShade(1, 2), heatShade(5, 2), heatShade(-1, 2)], [0, 0.5, 1, 0]);
});

test('chú giải độ dài một lần quan sát lấy từ dữ liệu', () => {
    assert.deepEqual(windowText({ min: 5, max: 5 }), { text: '5 s', mixed: false });
    assert.deepEqual(windowText({ min: 3, max: 10 }), { text: '3–10 s', mixed: true });
    assert.deepEqual(windowText({ min: 4.96, max: 5.04 }), { text: '5 s', mixed: false }); // chênh dưới 0,1 s không đáng kể
    assert.equal(windowText(null).mixed, false);
});
