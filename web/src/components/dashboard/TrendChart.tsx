// Một biểu đồ nhỏ của tab Lịch sử: một chỉ số, một trục; rê chuột đồng bộ giữa các biểu đồ.
import { memo } from 'react';
import { CartesianGrid, Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { formatClock, formatDateTime } from '../../lib/format';
import type { alertAreas, Point, SeriesKey } from '../../lib/history';
import type { Metric } from '../../lib/overview';

export type ChartSpec = { key: SeriesKey; maxKey?: SeriesKey; metric?: Metric; title: string; unit: string; digits: number };
export type Thresholds = { warn?: number; critical?: number };

const finite = (v: number, fallback: number) => (Number.isFinite(v) ? v : fallback);

// Trục tung của khí luôn chứa cả hai ngưỡng và chừa chỗ phía trên cho nhãn của vạch cao nhất
function domainFor(key: SeriesKey, { warn = 0, critical = 0 }: Thresholds): [number | ((v: number) => number), number | ((v: number) => number)] {
    if (key === 'aqi') return [1, 5.4];
    if (key === 'hum_pct') return [0, 100];
    if (key === 'temp_c') return [(min) => Math.floor(finite(min, 1) - 1), (max) => Math.ceil(finite(max, 39) + 1)];
    const floor = key === 'eco2_ppm' ? 400 : 0;
    return [floor, (max) => Math.ceil((Math.max(max, warn, critical, floor + 100) * 1.1) / 100) * 100];
}

type TipProps = { active?: boolean; payload?: ReadonlyArray<{ payload?: unknown }>; label?: unknown; spec: ChartSpec; names: Record<string, string> };
function Tip({ active, payload, label, spec, names }: TipProps) {
    const p = payload?.[0]?.payload as Point | undefined;
    if (!active || !p || typeof label !== 'number') return null;
    const value = p[spec.key];
    const peak = spec.maxKey ? p[spec.maxKey] : null;
    return (
        <div className="tip">
            <p className="when">{formatDateTime(label)}</p>
            <p>
                {spec.title}{' '}
                <strong>{value === null ? '–' : `${value.toFixed(spec.digits)} ${spec.unit}`}</strong>
                {spec.key === 'aqi' && value !== null && ` ${names[value] ?? ''}`}
            </p>
            {peak !== null && <p>Cao nhất trong khoảng {peak} {spec.unit}</p>}
        </div>
    );
}

type Props = {
    spec: ChartSpec;
    points: Point[];
    from: number;
    to: number;
    thresholds: Thresholds;
    areas: ReturnType<typeof alertAreas>;
    names: Record<string, string>;
    animate: boolean;
};

function TrendChart({ spec, points, from, to, thresholds, areas, names, animate }: Props) {
    const lows = points.flatMap((p) => p[spec.key] ?? []);
    const highs = spec.maxKey ? points.flatMap((p) => p[spec.maxKey!] ?? []) : lows;
    const summary = lows.length
        ? `thấp nhất ${Math.min(...lows).toFixed(spec.digits)} · cao nhất ${Math.max(...highs).toFixed(spec.digits)}`
        : 'không có số đo hợp lệ';
    const ticks = Array.from({ length: 6 }, (_, i) => Math.round(from + ((to - from) * i) / 5));

    return (
        <figure className="trend">
            <figcaption>
                <strong>{spec.title}</strong> {spec.unit && <span className="muted">({spec.unit})</span>}
                <span className="muted">{summary}</span>
            </figcaption>
            <div className="chart" role="img" aria-label={`Biểu đồ ${spec.title}: ${summary}`}>
                <ResponsiveContainer width="100%" height={240}>
                    <LineChart data={points} syncId="history" syncMethod="value" margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                        <CartesianGrid stroke="var(--rule)" strokeDasharray="2 4" vertical={false} />
                        <XAxis
                            dataKey="t" type="number" scale="time" domain={[from, to]} ticks={ticks} allowDataOverflow
                            tickFormatter={(v: number) => (to - from > 86_400_000 ? formatDateTime(v) : formatClock(v))}
                            stroke="var(--muted)" tickLine={false}
                        />
                        <YAxis
                            width={48} tickLine={false} axisLine={false} stroke="var(--muted)"
                            domain={domainFor(spec.key, thresholds)}
                            ticks={spec.key === 'aqi' ? [1, 2, 3, 4, 5] : undefined}
                        />
                        {spec.metric &&
                            areas.map((a) => (
                                // Nguy hại có thêm viền đứt: không chỉ phân biệt bằng màu
                                <ReferenceArea
                                    key={a.id} x1={a.x1} x2={a.x2} fillOpacity={0.14}
                                    fill={a.type === 'critical' ? 'var(--lv5)' : 'var(--lv4)'}
                                    stroke={a.type === 'critical' ? 'var(--lv5)' : 'none'} strokeDasharray="4 3" strokeWidth={1.5}
                                />
                            ))}
                        {thresholds.warn !== undefined && (
                            <ReferenceLine y={thresholds.warn} stroke="var(--lv4)" strokeDasharray="4 4"
                                label={{ value: `Chú ý ${thresholds.warn}`, position: 'insideBottomLeft', fill: 'var(--ink-soft)', fontSize: 11 }} />
                        )}
                        {thresholds.critical !== undefined && (
                            <ReferenceLine y={thresholds.critical} stroke="var(--lv5)"
                                label={{ value: `Nguy hại ${thresholds.critical}`, position: 'insideBottomLeft', fill: 'var(--ink-soft)', fontSize: 11 }} />
                        )}
                        <Tooltip content={<Tip spec={spec} names={names} />} cursor={{ stroke: 'var(--ink-soft)', strokeDasharray: '3 3' }} isAnimationActive={false} />
                        <Line
                            dataKey={spec.key} type={spec.key === 'aqi' ? 'stepAfter' : 'linear'} stroke="var(--methylene)" strokeWidth={2}
                            dot={false} connectNulls={false} isAnimationActive={animate} animationDuration={900} animationEasing="ease-out"
                        />
                    </LineChart>
                </ResponsiveContainer>
            </div>
        </figure>
    );
}

export default memo(TrendChart); // số đo trực tiếp (robot 2 s/lần) không được làm vẽ lại cả năm biểu đồ
