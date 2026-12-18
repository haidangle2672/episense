// Lớp heatmap mật độ muỗi trên bản đồ của tab Robot (đặc tả: docs/2026-12-18_heatmap.md).
import { useEffect, useState } from 'react';
import { fetchHeatmap, fetchHeatRuns } from '../../lib/data';
import { formatDateTime, formatDuration } from '../../lib/format';
import { cellRect, heatShade, windowText, type HeatData, type HeatRun, type MapInfo } from '../../lib/patrol';

const DAY = 86_400_000;
const RANGES: [string, string, number][] = [['24h', '24 giờ', DAY], ['7d', '7 ngày', 7 * DAY], ['30d', '30 ngày', 30 * DAY], ['90d', '90 ngày', 90 * DAY]];
const CELLS = [0.25, 0.5, 1, 2];
const VMAXES = [1, 2, 3, 5];
const round2 = (v: number) => Math.round(v * 100) / 100;

export type HeatFilters = { range: string; runId: string; model: string; cell: number; vmax: number };
export const defaultHeat: HeatFilters = { range: '24h', runId: '', model: '', cell: 0.5, vmax: 2 };

/** Tải heatmap và danh sách lượt khi `on`; làm mới mỗi 30 giây. Không có bản đồ (mapId rỗng) thì không gọi gì. */
export function useHeatmap(mapId: string | undefined, on: boolean, f: HeatFilters, reconnects: number) {
    const [runs, setRuns] = useState<{ mapId: string; list: HeatRun[] } | null>(null);
    const [result, setResult] = useState<{ key: string; data: HeatData } | null>(null);
    const [failed, setFailed] = useState(false);
    // chọn một lượt thì bỏ giới hạn thời gian, kẻo lượt cũ hơn khoảng đang chọn hiện ra trống
    const span = f.runId ? 90 * DAY : (RANGES.find((r) => r[0] === f.range)?.[2] ?? DAY);
    const key = `${mapId}|${span}|${f.runId}|${f.model}|${f.cell}`;

    useEffect(() => {
        if (!on || !mapId) return;
        let cancelled = false;
        const load = () =>
            Promise.all([fetchHeatRuns(mapId), fetchHeatmap(mapId, { spanMs: span, runId: f.runId, model: f.model, cell: f.cell })])
                .then(([list, data]) => {
                    if (cancelled) return;
                    setRuns({ mapId, list });
                    setResult({ key, data });
                    setFailed(false);
                })
                .catch(() => {
                    if (!cancelled) setFailed(true);
                });
        void load();
        const id = setInterval(load, 30_000);
        return () => {
            cancelled = true;
            clearInterval(id);
        };
    }, [on, mapId, key, reconnects]);

    return { runs: runs && runs.mapId === mapId ? runs.list : [], data: result && result.key === key ? result.data : null, failed };
}

/** Các ô vuông vẽ đè lên ảnh bản đồ, cùng khung với đường đi (dùng chung toPixel). */
export function HeatLayer({ map, heat, vmax }: { map: MapInfo; heat: HeatData; vmax: number }) {
    return (
        <g className="heat">
            {heat.cells.map((c) => {
                const { x, y, size } = cellRect(map, heat.cell, c);
                // shortcut: chỉ có chú thích khi rê chuột (<title>); cần bảng chữ cho người đọc màn hình thì thêm sau
                const tip = `${c.n} lần quan sát (${formatDuration(c.seconds * 1000)}) · trung bình ${round2(c.mean)} muỗi · nhiều nhất ${c.max}${c.enough ? '' : ' · chưa đủ lần quan sát nên không tô màu'}`;
                return (
                    <rect
                        key={`${c.ix}/${c.iy}`} className={c.enough ? 'heat-cell' : 'heat-thin'} x={x} y={y} width={size} height={size}
                        fillOpacity={c.enough ? 0.12 + 0.78 * heatShade(c.mean, vmax) : undefined}
                    >
                        <title>{tip}</title>
                    </rect>
                );
            })}
        </g>
    );
}

type ControlsProps = { f: HeatFilters; onChange: (f: HeatFilters) => void; runs: HeatRun[]; failed: boolean };

export function HeatControls({ f, onChange, runs, failed }: ControlsProps) {
    const models = [...new Set(runs.flatMap((r) => r.models))];
    const set = (p: Partial<HeatFilters>) => onChange({ ...f, ...p });
    return (
        <fieldset className="heat-controls">
            <legend>Bộ lọc heatmap</legend>
            {failed && <p role="alert">Không làm mới được heatmap, đang hiện số liệu cũ.</p>}
            <label>
                Khoảng thời gian
                <select value={f.range} disabled={f.runId !== ''} onChange={(e) => set({ range: e.target.value })}>
                    {RANGES.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
                </select>
            </label>
            <label>
                Lượt
                <select value={f.runId} onChange={(e) => set({ runId: e.target.value })}>
                    <option value="">Tất cả</option>
                    {runs.map((r) => (
                        <option key={r.run_id} value={r.run_id}>{formatDateTime(Date.parse(r.started_at))} · {r.obs} lần quan sát</option>
                    ))}
                </select>
            </label>
            <label>
                Model
                <select value={f.model} onChange={(e) => set({ model: e.target.value })}>
                    <option value="">Tất cả</option>
                    {models.map((m) => <option key={m} value={m}>{m}</option>)}
                </select>
            </label>
            <label>
                Cạnh ô
                <select value={f.cell} onChange={(e) => set({ cell: Number(e.target.value) })}>
                    {CELLS.map((c) => <option key={c} value={c}>{c} m</option>)}
                </select>
            </label>
            <label>
                Thang màu tối đa
                <select value={f.vmax} onChange={(e) => set({ vmax: Number(e.target.value) })}>
                    {VMAXES.map((v) => <option key={v} value={v}>{v} muỗi</option>)}
                </select>
            </label>
        </fieldset>
    );
}

export function HeatLegend({ heat, vmax }: { heat: HeatData | null; vmax: number }) {
    const win = windowText(heat?.window_s);
    return (
        <div className="heat-legend">
            <p className="heat-scale">
                <span>0</span>
                <span className="heat-ramp" aria-hidden="true" />
                <span>{vmax}+</span>
                <span>muỗi / lần quan sát (mỗi lần: {win.text})</span>
            </p>
            {win.mixed && (
                <p role="note">Các lần quan sát dùng độ dài cửa sổ khác nhau, nên “muỗi / lần quan sát” chưa so sánh trực tiếp được. Lọc theo lượt hoặc model để so sánh.</p>
            )}
            {heat && heat.total_obs === 0 && <p className="chart-empty">Chưa có lần quan sát nào trong bộ lọc này.</p>}
            <ul className="legend" aria-label="Chú giải heatmap">
                <li><span className="heat-key thin" aria-hidden="true" />Viền đứt: chưa đủ {heat?.min_obs ?? 3} lần quan sát, không tô màu</li>
                <li>Ô trống: robot chưa quan sát chỗ đó (khác với “0 muỗi”: ô nhạt nhất)</li>
                {heat && <li>Ô {heat.cell} m · {heat.total_obs} lần quan sát</li>}
            </ul>
            <p className="muted robot-note">
                Giá trị là cận dưới số muỗi có mặt, không phải mật độ tuyệt đối. Vị trí là của robot, có thể lệch tới 2,5 m khi robot đang chạy.
            </p>
        </div>
    );
}
