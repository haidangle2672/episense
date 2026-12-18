// Mật độ muỗi tại từng waypoint, vẽ trên bản đồ của tab Robot (đặc tả: docs/2026-12-18_heatmap.md).
import { useEffect, useState } from 'react';
import { fetchHeatmap, fetchHeatRuns } from '../../lib/data';
import { formatDateTime, formatDuration } from '../../lib/format';
import { heatShade, toPixel, windowText, type HeatData, type HeatRun, type MapInfo } from '../../lib/patrol';

const DAY = 86_400_000;
const RANGES: [string, string, number][] = [['24h', '24 giờ', DAY], ['7d', '7 ngày', 7 * DAY], ['30d', '30 ngày', 30 * DAY], ['90d', '90 ngày', 90 * DAY]];
const VMAXES = [1, 2, 3, 5];
const num = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });

export type HeatFilters = { range: string; runId: string; model: string; vmax: number };
export const defaultHeat: HeatFilters = { range: '24h', runId: '', model: '', vmax: 2 };

/** Tải heatmap và danh sách lượt khi `on`; làm mới mỗi 30 giây. Không có bản đồ (mapId rỗng) thì không gọi gì. */
export function useHeatmap(mapId: string | undefined, on: boolean, f: HeatFilters, reconnects: number) {
    const [runs, setRuns] = useState<{ mapId: string; list: HeatRun[] } | null>(null);
    const [result, setResult] = useState<{ key: string; data: HeatData } | null>(null);
    const [failed, setFailed] = useState(false);
    // chọn một lượt thì bỏ giới hạn thời gian, kẻo lượt cũ hơn khoảng đang chọn hiện ra trống
    const span = f.runId ? 90 * DAY : (RANGES.find((r) => r[0] === f.range)?.[2] ?? DAY);
    const key = `${mapId}|${span}|${f.runId}|${f.model}`;

    useEffect(() => {
        if (!on || !mapId) return;
        let cancelled = false;
        const load = () =>
            Promise.all([fetchHeatRuns(mapId), fetchHeatmap(mapId, { spanMs: span, runId: f.runId, model: f.model })])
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

/** Vòng tròn tại các waypoint đủ số lần quan sát, cùng khung với đường đi (dùng chung toPixel). */
export function HeatLayer({ map, heat, vmax, unit }: { map: MapInfo; heat: HeatData; vmax: number; unit: number }) {
    const r = heat.radius / map.resolution;
    return (
        <g className="heat">
            {heat.waypoints?.filter((w) => w.enough).map((w) => {
                const [x, y] = toPixel(map, w.x, w.y);
                const mean = w.mean ?? 0;
                return (
                    <g key={w.name} transform={`translate(${x} ${y})`}>
                        <title>{`${w.label}: trung bình ${num.format(mean)} muỗi · nhiều nhất ${w.max} · ${w.n} lần quan sát (${formatDuration(w.seconds * 1000)})`}</title>
                        <circle className="heat-base" r={r} />
                        <circle className="heat-spot" r={r} fillOpacity={0.12 + 0.78 * heatShade(mean, vmax)} strokeWidth={1.5 * unit} />
                        <text dy="0.35em" fontSize={15 * unit} strokeWidth={3 * unit}>{num.format(mean)}</text>
                        <text y={r + 13 * unit} fontSize={12 * unit} strokeWidth={3 * unit}>{w.label}</text>
                    </g>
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
            {heat && !heat.waypoints && (
                <p className="chart-empty">Máy chủ chưa có danh sách waypoint của bản đồ “{heat.map_id}” nên không gộp được số liệu.</p>
            )}
            {heat?.waypoints && (
                <table className="episodes">
                    <caption className="sr-only">Mật độ muỗi tại từng waypoint</caption>
                    <thead>
                        <tr><th>Waypoint</th><th>Muỗi / lần</th><th>Nhiều nhất</th><th>Lần quan sát</th></tr>
                    </thead>
                    <tbody>
                        {heat.waypoints.map((w) => (
                            <tr key={w.name}>
                                <td>{w.label}</td>
                                <td>{w.enough ? num.format(w.mean ?? 0) : <span className="muted">chưa đủ dữ liệu</span>}</td>
                                <td>{w.enough ? w.max : '–'}</td>
                                <td>{w.n}{w.n > 0 && ` (${formatDuration(w.seconds * 1000)})`}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}
            <p className="muted robot-note">
                {heat?.waypoints && `Gộp các lần quan sát trong bán kính ${heat.radius} m quanh waypoint; cần ít nhất ${heat.min_obs} lần mới hiện trên bản đồ. ${heat.outside_obs} lần quan sát khi robot di chuyển giữa các điểm không được tính. `}
                Giá trị là cận dưới số muỗi có mặt, không phải mật độ tuyệt đối.
            </p>
        </div>
    );
}
