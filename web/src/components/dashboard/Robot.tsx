// Tab Robot: chọn một lượt tuần tra, xem vệt đường trên bản đồ tô theo bậc, tua lại.
import { useEffect, useMemo, useState, type MouseEvent } from 'react';
import { fetchMap, fetchPatrol, fetchPatrols, mapImageUrl } from '../../lib/data';
import { formatDateTime, formatDuration } from '../../lib/format';
import { HeatControls, HeatLayer, HeatLegend, defaultHeat, useHeatmap, type HeatFilters } from './Heatmap';
import { ensNote, type OverviewDevice, type RulesConfig } from '../../lib/overview';
import {
    levelCounts, levelMarks, levelOf, nearestIndex, playStep, segments, toPixel,
    type HeatData, type MapInfo, type Patrol, type PatrolPoint, type PatrolRun,
} from '../../lib/patrol';

const keyOf = (p: { device_id: string; run_id: string }) => `${p.device_id}/${p.run_id}`;
const clock = new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

type Props = { devices: OverviewDevice[]; config: RulesConfig | null; reconnects: number };

export default function Robot({ devices, config, reconnects }: Props) {
    const [runs, setRuns] = useState<Patrol[] | null>(null);
    const [picked, setPicked] = useState<string | null>(null);
    const [run, setRun] = useState<PatrolRun | null>(null);
    const [map, setMap] = useState<{ id: string; info: MapInfo | null } | null>(null);
    const [failed, setFailed] = useState(false);
    const [at, setAt] = useState<number | null>(null); // null = điểm cuối (lượt đang chạy thì bám theo)
    const [playing, setPlaying] = useState(false);
    const [layers, setLayers] = useState({ trail: true, heat: false });
    const [heatFilters, setHeatFilters] = useState<HeatFilters>(defaultHeat);

    useEffect(() => {
        let cancelled = false;
        const load = () =>
            fetchPatrols()
                .then((r) => {
                    if (cancelled) return;
                    setRuns(r);
                    setFailed(false);
                })
                .catch(() => {
                    if (!cancelled) setFailed(true);
                });
        void load();
        const id = setInterval(load, 10_000);
        return () => {
            cancelled = true;
            clearInterval(id);
        };
    }, [reconnects]);

    const selected = runs?.find((r) => keyOf(r) === picked) ?? runs?.[0];
    const key = selected ? keyOf(selected) : null;

    // Lượt mới nhất được chọn sẵn; đã chọn rồi thì có lượt mới cũng không tự nhảy đi
    useEffect(() => {
        if (key && picked !== key) setPicked(key);
    }, [key, picked]);

    useEffect(() => {
        setAt(null);
        setPlaying(false);
    }, [key]);

    useEffect(() => {
        if (!selected) return;
        let cancelled = false;
        const load = () =>
            fetchPatrol(selected.device_id, selected.run_id)
                .then((r) => {
                    if (!cancelled) setRun(r);
                })
                .catch(() => {
                    if (!cancelled) setFailed(true);
                });
        void load();
        // shortcut: hỏi lại định kỳ vì SSE chưa phát vị trí; thêm sự kiện "pose" khi cần mượt hơn
        const id = selected.active ? setInterval(load, 3000) : undefined;
        return () => {
            cancelled = true;
            clearInterval(id);
        };
    }, [key, selected?.active, selected?.points, reconnects]);

    const data = run && keyOf(run) === key ? run : null;

    useEffect(() => {
        if (!data) return;
        let cancelled = false;
        fetchMap(data.map_id)
            .then((info) => {
                if (!cancelled) setMap({ id: data.map_id, info });
            })
            .catch(() => {
                if (!cancelled) setFailed(true);
            });
        return () => {
            cancelled = true;
        };
    }, [data?.map_id, reconnects]);

    const mapInfo = data && map?.id === data.map_id ? map.info : undefined;
    const heat = useHeatmap(mapInfo?.map_id, layers.heat, heatFilters, reconnects);
    useEffect(() => {
        setHeatFilters((f) => ({ ...f, runId: '', model: '' })); // lượt và model của bản đồ khác không dùng được
    }, [mapInfo?.map_id]);

    const n = data?.points.length ?? 0;
    const index = Math.min(at ?? n - 1, n - 1);

    useEffect(() => {
        if (!playing) return;
        const id = setInterval(() => setAt((i) => Math.min((i ?? 0) + playStep(n), n - 1)), 100);
        return () => clearInterval(id);
    }, [playing, n]);

    useEffect(() => {
        if (playing && index >= n - 1) {
            setPlaying(false);
            setAt(null);
        }
    }, [playing, index, n]);

    if (!runs) return failed ? <p role="alert">Không tải được danh sách lượt tuần tra.</p> : <p>Đang tải lượt tuần tra…</p>;
    if (!selected) return <p>Chưa có lượt tuần tra nào. Lượt đầu tiên hiện ra khi robot bắt đầu gửi vị trí.</p>;

    const nameOf = (id: string) => devices.find((d) => d.device_id === id)?.display_name ?? id;
    const names = config?.levels.names ?? {};
    const point = data?.points[index];

    function play() {
        if (playing) return setPlaying(false);
        if (index >= n - 1) setAt(0);
        else setAt(index);
        setPlaying(true);
    }

    return (
        <div className="robot">
            <ul className="runs" aria-label="Lượt tuần tra">
                {runs.map((r) => (
                    <li key={keyOf(r)}>
                        <button aria-pressed={keyOf(r) === key} onClick={() => setPicked(keyOf(r))}>
                            <strong>{formatDateTime(Date.parse(r.started_at))}</strong>
                            <span>
                                {nameOf(r.device_id)} · {formatDuration(Date.parse(r.ended_at) - Date.parse(r.started_at))}
                                {r.active && <b> · đang chạy</b>}
                            </span>
                        </button>
                    </li>
                ))}
            </ul>

            <div className="patrol">
                {failed && <p role="alert">Không làm mới được, đang hiện số liệu cũ.</p>}
                {!data || !point || mapInfo === undefined ? (
                    <div className="chart-skeleton" aria-busy="true">Đang tải đường đi…</div>
                ) : mapInfo === null ? (
                    <div className="chart-empty">Máy chủ chưa có bản đồ “{data.map_id}” nên không vẽ được đường đi.</div>
                ) : (
                    <>
                        <div className="layers" role="group" aria-label="Lớp hiển thị">
                            <label>
                                <input type="checkbox" checked={layers.trail} onChange={(e) => setLayers({ ...layers, trail: e.target.checked })} />
                                Đường đi
                            </label>
                            <label>
                                <input type="checkbox" checked={layers.heat} onChange={(e) => setLayers({ ...layers, heat: e.target.checked })} />
                                Mật độ muỗi tại waypoint
                            </label>
                        </div>
                        <Floor
                            map={mapInfo} points={data.points} index={index} showTrail={layers.trail}
                            heat={layers.heat ? heat.data : null} vmax={heatFilters.vmax}
                            onPick={(i) => { setPlaying(false); setAt(i); }}
                        />
                        {layers.heat && (
                            <>
                                <HeatControls f={heatFilters} onChange={setHeatFilters} runs={heat.runs} failed={heat.failed} />
                                <HeatLegend heat={heat.data} vmax={heatFilters.vmax} />
                            </>
                        )}
                        {layers.trail && (
                            <>
                                <div className="replay">
                                    <button onClick={play} disabled={n < 2}>{playing ? 'Tạm dừng' : 'Tua lại'}</button>
                                    <input
                                        type="range" min={0} max={n - 1} value={index} aria-label="Thời điểm trong lượt"
                                        aria-valuetext={clock.format(Date.parse(point.time))}
                                        onChange={(e) => {
                                            setPlaying(false);
                                            const i = Number(e.target.value);
                                            setAt(i >= n - 1 ? null : i);
                                        }}
                                    />
                                    <span>{clock.format(Date.parse(point.time))} · điểm {index + 1}/{n}</span>
                                </div>
                                <Readout point={point} names={names} />
                                <Legend points={data.points} names={names} />
                            </>
                        )}
                    </>
                )}
            </div>
        </div>
    );
}

type FloorProps = {
    map: MapInfo; points: PatrolPoint[]; index: number; showTrail: boolean; heat: HeatData | null; vmax: number;
    onPick: (i: number) => void;
};

function Floor({ map, points, index, showTrail, heat, vmax, onPick }: FloorProps) {
    const unit = Math.max(map.width, map.height) / 700; // nét và ký hiệu to theo cỡ ảnh
    const lines = useMemo(() => segments(points, map), [points, map]);
    const marks = useMemo(() => levelMarks(points, map, 26 * unit), [points, map, unit]);
    const [sx, sy] = toPixel(map, points[0].x, points[0].y);
    const here = points[index];
    const [x, y] = toPixel(map, here.x, here.y);

    function pick(e: MouseEvent<SVGSVGElement>) {
        if (!showTrail) return;
        const matrix = e.currentTarget.getScreenCTM();
        if (!matrix) return;
        const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(matrix.inverse());
        const i = nearestIndex(points, map, p.x, p.y, 20 * unit);
        if (i !== null) onPick(i);
    }

    return (
        <svg
            className="floor" viewBox={`0 0 ${map.width} ${map.height}`} onClick={pick} role="img"
            aria-label="Bản đồ và đường đi của robot, tô màu theo bậc chất lượng không khí"
        >
            <image href={mapImageUrl(map.map_id)} width={map.width} height={map.height} />
            {showTrail && (
                <>
                <g className="trail-ahead" strokeWidth={2 * unit}>
                    {lines.filter((s) => s.i > index).map((s) => <line key={s.i} x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} />)}
                </g>
                <g className="trail" strokeWidth={5 * unit}>
                    {lines.filter((s) => s.i <= index).map((s) => (
                        <line key={s.i} x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} data-lv={s.level ?? undefined} />
                    ))}
                </g>
                <circle className="start" cx={sx} cy={sy} r={6 * unit} strokeWidth={2 * unit}>
                    <title>Điểm bắt đầu</title>
                </circle>
                {marks.filter((m) => m.i <= index).map((m) => (
                    <g key={m.i} className="mark" data-lv={m.level} transform={`translate(${m.x} ${m.y}) scale(${unit})`}>
                        <circle r={9} />
                        <text dy="0.35em">{m.level}</text>
                    </g>
                ))}
                </>
            )}
            {heat && <HeatLayer map={map} heat={heat} vmax={vmax} unit={unit} />}
            {showTrail && (
                <>
                {/* yaw của ROS ngược chiều kim đồng hồ; góc SVG thuận chiều */}
                <path
                    className="bot" d="M12 0 L-8 8 L-4 0 L-8 -8 Z" data-lv={levelOf(here) ?? undefined}
                    transform={`translate(${x} ${y}) rotate(${(-here.yaw * 180) / Math.PI}) scale(${unit})`}
                />
                </>
            )}
        </svg>
    );
}

function Readout({ point, names }: { point: PatrolPoint; names: Record<string, string> }) {
    const r = point.reading;
    const level = levelOf(point);
    const show = (v: number | null | undefined, unit: string) => (v == null ? '–' : `${Math.round(v * 10) / 10}${unit}`);
    const why = !r ? 'Không có số đo gần thời điểm này' : level === null ? (ensNote(r) ?? 'Chưa hợp lệ') : null;
    return (
        <div className="point-readout">
            <p className="level-badge" data-level={level ?? undefined}>
                {level === null ? why : `${level} · ${names[level] ?? 'Bậc'}`}
            </p>
            <dl>
                <div><dt>AQI</dt><dd>{show(r?.aqi, '')}</dd></div>
                <div><dt>TVOC</dt><dd>{show(r?.tvoc_ppb, ' ppb')}</dd></div>
                <div><dt>eCO2 (ước tính)</dt><dd>{show(r?.eco2_ppm, ' ppm')}</dd></div>
                <div><dt>Nhiệt độ</dt><dd>{show(r?.temp_c, ' °C')}</dd></div>
                <div><dt>Độ ẩm</dt><dd>{show(r?.hum_pct, ' %')}</dd></div>
                <div><dt>Vị trí (x, y)</dt><dd>{point.x.toFixed(2)}, {point.y.toFixed(2)} m</dd></div>
            </dl>
        </div>
    );
}

function Legend({ points, names }: { points: PatrolPoint[]; names: Record<string, string> }) {
    const counts = levelCounts(points);
    return (
        <>
            <ul className="legend" aria-label="Chú giải: số điểm đo ở mỗi bậc">
                {[1, 2, 3, 4, 5].map((lv) => (
                    <li key={lv}>
                        <span className="level-badge" data-level={lv}>{lv}</span>
                        {names[lv] ?? 'Bậc'}: {counts[lv]} điểm
                    </li>
                ))}
                <li><span className="no-data" aria-hidden="true" />Không có số đo hợp lệ: {counts[0]} điểm</li>
            </ul>
            <p className="muted robot-note">
                Cảm biến khí phản ứng chậm hàng chục giây: khi robot đang chạy, màu trên đường bị lệch về phía sau so với nơi thật sự đo được.
            </p>
        </>
    );
}
