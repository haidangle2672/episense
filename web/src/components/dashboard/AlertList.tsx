// Tab Cảnh báo: các đợt cảnh báo thật (không shadow) của mọi thiết bị; đợt đang mở xếp trên cùng.
import { useEffect, useState } from 'react';
import { fetchAirAlerts } from '../../lib/data';
import { formatDateTime, formatDuration } from '../../lib/format';
import { describeAlert, type AirAlert } from '../../lib/history';
import { useNow } from '../../lib/hooks';
import { ALERT_LABEL, type OverviewDevice } from '../../lib/overview';

const DAYS = 30;

export default function AlertList({ devices, reconnects, alertSeq }: { devices: OverviewDevice[]; reconnects: number; alertSeq: number }) {
    const [alerts, setAlerts] = useState<AirAlert[] | null>(null);
    const [failed, setFailed] = useState(false);
    const now = useNow(30_000);

    useEffect(() => {
        let cancelled = false;
        fetchAirAlerts(DAYS * 24)
            .then((a) => {
                if (cancelled) return;
                setAlerts(a);
                setFailed(false);
            })
            .catch(() => {
                if (!cancelled) setFailed(true);
            });
        return () => {
            cancelled = true;
        };
    }, [reconnects, alertSeq]);

    if (!alerts) {
        return failed ? <p role="alert">Không tải được danh sách cảnh báo. Kiểm tra kết nối rồi tải lại trang.</p> : <p>Đang tải dữ liệu…</p>;
    }
    if (alerts.length === 0) return <p className="empty">Không có cảnh báo nào trong {DAYS} ngày qua.</p>;

    const nameOf = (id: string) => devices.find((d) => d.device_id === id)?.display_name ?? id;

    return (
        <section className="log">
            {failed && <p role="alert">Không làm mới được, danh sách có thể đã cũ.</p>}
            <table className="episodes">
                <caption className="sr-only">Cảnh báo trong {DAYS} ngày qua</caption>
                <thead>
                    <tr>
                        <th scope="col">Loại</th>
                        <th scope="col">Thiết bị</th>
                        <th scope="col">Bắt đầu</th>
                        <th scope="col">Kết thúc</th>
                        <th scope="col">Kéo dài</th>
                        <th scope="col">Lúc mở</th>
                    </tr>
                </thead>
                <tbody>
                    {alerts.map((a) => {
                        const start = Date.parse(a.opened_at);
                        const end = a.closed_at ? Date.parse(a.closed_at) : null;
                        return (
                            <tr key={a.id} data-type={a.type} className={end === null ? 'ongoing' : undefined}>
                                <td>{ALERT_LABEL[a.type]}</td>
                                <td>{nameOf(a.device_id)}</td>
                                <td>{formatDateTime(start)}</td>
                                <td>{end === null ? 'Đang diễn ra' : formatDateTime(end)}</td>
                                <td>{formatDuration((end ?? now) - start)}</td>
                                <td>{describeAlert(a.detail)}</td>
                            </tr>
                        );
                    })}
                </tbody>
            </table>
        </section>
    );
}
