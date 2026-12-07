// Tab Lịch sử: chọn thiết bị và khoảng thời gian, năm biểu đồ xếp dọc.
import { useEffect, useMemo, useState } from 'react';
import { RANGES } from '../../lib/config';
import { fetchAirAlerts, fetchSeries } from '../../lib/data';
import { alertAreas, type Point } from '../../lib/history';
import { usePrefersReducedMotion } from '../../lib/hooks';
import { isOffline, thresholdsFor, type OverviewDevice, type RulesConfig } from '../../lib/overview';
import TrendChart, { type ChartSpec, type Thresholds } from './TrendChart';

const CHARTS: ChartSpec[] = [
    { key: 'aqi', metric: 'aqi', title: 'AQI', unit: '', digits: 0 },
    { key: 'tvoc_ppb', maxKey: 'tvoc_max', metric: 'tvoc_ppb', title: 'TVOC', unit: 'ppb', digits: 0 },
    { key: 'eco2_ppm', maxKey: 'eco2_max', metric: 'eco2_ppm', title: 'eCO2', unit: 'ppm', digits: 0 },
    { key: 'temp_c', title: 'Nhiệt độ', unit: '°C', digits: 1 },
    { key: 'hum_pct', title: 'Độ ẩm', unit: '%', digits: 0 },
];
const NO_NAMES: Record<string, string> = {};

/** Chỉ vẽ động trong ~1,4 giây sau khi đổi thiết bị hoặc khoảng thời gian; cập nhật sau đó thì không. */
function useDrawOnce(key: string | undefined, enabled: boolean) {
    const [animate, setAnimate] = useState(enabled);
    useEffect(() => {
        setAnimate(enabled);
        if (!enabled) return;
        const id = setTimeout(() => setAnimate(false), 1400);
        return () => clearTimeout(id);
    }, [key, enabled]);
    return animate;
}

type Box = { key: string; from: number; to: number; points: Point[]; areas: ReturnType<typeof alertAreas> };
type Props = { devices: OverviewDevice[]; config: RulesConfig | null; reconnects: number; alertSeq: number };

export default function History({ devices, config, reconnects, alertSeq }: Props) {
    const [picked, setPicked] = useState<string | null>(null);
    const [rangeId, setRangeId] = useState<string>('6h');
    const [box, setBox] = useState<Box | null>(null);
    const [failedKey, setFailedKey] = useState<string | null>(null);

    const selected = devices.find((d) => d.device_id === picked)?.device_id ?? devices[0]?.device_id;
    const range = RANGES.find((r) => r.id === rangeId) ?? RANGES[1];
    const key = `${selected}:${range.id}`;

    // Làm mới mỗi 30 giây, và ngay khi có cảnh báo mới
    useEffect(() => {
        if (!selected) return;
        let cancelled = false;
        const load = () =>
            Promise.all([fetchSeries(selected, range.hours, range.bucketS), fetchAirAlerts(range.hours, selected)])
                .then(([points, alerts]) => {
                    if (cancelled) return;
                    // đồng hồ máy người xem có thể chậm hơn server: không cắt mất điểm mới nhất
                    const to = Math.max(Date.now(), points.at(-1)?.t ?? 0);
                    const from = to - range.hours * 3_600_000;
                    setBox({ key, from, to, points, areas: alertAreas(alerts, from, to) });
                    setFailedKey(null);
                })
                .catch(() => {
                    if (!cancelled) setFailedKey(key);
                });
        void load();
        const id = setInterval(load, 30_000);
        return () => {
            cancelled = true;
            clearInterval(id);
        };
    }, [key, reconnects, alertSeq]);

    const thresholds = useMemo(
        () => CHARTS.map((c): Thresholds => (c.metric && selected ? thresholdsFor(config?.rules ?? [], selected, c.metric) : {})),
        [config, selected],
    );
    const data = box?.key === key ? box : null;
    const animate = useDrawOnce(data?.key, !usePrefersReducedMotion());

    if (!selected) return <p>Chưa có thiết bị nào.</p>;

    return (
        <div className="history">
            <div className="history-controls">
                <div className="rack" role="group" aria-label="Thiết bị">
                    {devices.map((d) => (
                        <button key={d.device_id} aria-pressed={d.device_id === selected} onClick={() => setPicked(d.device_id)}>
                            <span className="state-dot" data-state={isOffline(d) ? 'offline' : d.state} aria-hidden="true" />
                            {d.display_name}
                            <span className="sr-only">{isOffline(d) ? 'ngoại tuyến' : ''}</span>
                        </button>
                    ))}
                </div>
                <div className="ranges" role="group" aria-label="Khoảng thời gian">
                    {RANGES.map((r) => (
                        <button key={r.id} aria-pressed={r.id === range.id} onClick={() => setRangeId(r.id)}>
                            {r.label}
                        </button>
                    ))}
                </div>
            </div>

            {failedKey === key && (
                <p role="alert">
                    {data ? 'Không làm mới được, đang hiện số liệu cũ.' : 'Không tải được lịch sử (máy chủ báo lỗi hoặc mất mạng).'} Trang sẽ tự thử lại.
                </p>
            )}
            {!data ? (
                failedKey !== key && <div className="chart-skeleton" aria-busy="true">Đang tải số liệu…</div>
            ) : data.points.length === 0 ? (
                <div className="chart-empty">Chưa có số đo trong {range.label} gần nhất. Hãy thử khoảng thời gian dài hơn.</div>
            ) : (
                <>
                    <ul className="legend" aria-label="Chú giải">
                        <li><span className="swatch" data-type="warn" aria-hidden="true" />Đang cảnh báo Chú ý (nền màu)</li>
                        <li><span className="swatch" data-type="critical" aria-hidden="true" />Đang cảnh báo Nguy hại (nền viền đứt)</li>
                        <li><span className="rule" data-type="warn" aria-hidden="true" />Ngưỡng Chú ý (nét đứt)</li>
                        <li><span className="rule" data-type="critical" aria-hidden="true" />Ngưỡng Nguy hại (nét liền)</li>
                        <li>Đường bị ngắt: không có số đo hợp lệ</li>
                    </ul>
                    {CHARTS.map((spec, i) => (
                        <TrendChart
                            key={spec.key} spec={spec} points={data.points} from={data.from} to={data.to} areas={data.areas}
                            thresholds={thresholds[i]} names={config?.levels.names ?? NO_NAMES} animate={animate}
                        />
                    ))}
                </>
            )}
        </div>
    );
}
