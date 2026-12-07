// Khung dashboard v2: tab theo hash, MỘT kết nối SSE dùng chung, dữ liệu /overview.
import { useEffect, useRef, useState } from 'react';
import './dashboard.css';
import { useAuth } from '../../lib/auth';
import { fetchOverview, fetchRules } from '../../lib/data';
import { useLiveStream, type LiveState } from '../../lib/hooks';
import { applyLive, type OverviewDevice, type RulesConfig } from '../../lib/overview';
import Dashboard from './Dashboard';
import Overview from './Overview';

export type LiveListener = (type: string, data: any) => void;

const LIVE_LABEL: Record<LiveState, string> = {
    live: 'Trực tiếp',
    connecting: 'Đang kết nối…',
    down: 'Mất kết nối máy chủ, đang thử lại',
    offline: 'Không có kết nối mạng',
};

// adminOnly chỉ để ẩn giao diện; quyền thật phải kiểm ở API (bước 3.6)
const TABS = [
    { id: 'tong-quan', label: 'Tổng quan', adminOnly: false },
    { id: 'lich-su', label: 'Lịch sử', adminOnly: false },
    { id: 'canh-bao', label: 'Cảnh báo', adminOnly: false },
    { id: 'nguoi-dung', label: 'Người dùng', adminOnly: true },
];

export default function Shell() {
    const auth = useAuth();
    const isAdmin = auth.status === 'authenticated' && auth.user.role === 'admin';
    const [hash, setHash] = useState(() => location.hash.slice(1));
    const [devices, setDevices] = useState<OverviewDevice[] | null>(null);
    const [config, setConfig] = useState<RulesConfig | null>(null);
    const [failed, setFailed] = useState(false);
    const [reconnects, setReconnects] = useState(0);
    const [alertSeq, setAlertSeq] = useState(0);
    const listener = useRef<LiveListener | null>(null); // tab Lịch sử nghe nhờ kết nối này

    useEffect(() => {
        const onHash = () => {
            const h = location.hash.slice(1);
            if (h === '' || TABS.some((t) => t.id === h)) setHash(h); // bỏ qua hash khác, vd. #main
        };
        window.addEventListener('hashchange', onHash);
        return () => window.removeEventListener('hashchange', onHash);
    }, []);

    useEffect(() => {
        let cancelled = false;
        fetchOverview()
            .then((d) => {
                if (cancelled) return;
                setDevices(d);
                setFailed(false);
            })
            .catch(() => {
                if (!cancelled) setFailed(true);
            });
        return () => {
            cancelled = true;
        };
    }, [reconnects, alertSeq]);

    useEffect(() => {
        fetchRules()
            .then(setConfig)
            .catch(() => {}); // thiếu cấu hình thì ô vẫn còn số, chỉ mất tên bậc và thanh ngưỡng
    }, [reconnects]);

    const live = useLiveStream((type, data) => {
        if (type === 'air_alert') setAlertSeq((n) => n + 1); // tải lại /overview thay vì tự ghép mở/đóng
        else if (type === 'telemetry' || type === 'status') setDevices((list) => list && applyLive(list, type, data));
        listener.current?.(type, data);
    });

    // Vừa có kết nối trở lại sau khi mất: đã bỏ lỡ sự kiện, tải lại mọi thứ
    const wasDown = useRef(false);
    useEffect(() => {
        if (live === 'live' && wasDown.current) setReconnects((n) => n + 1);
        if (live === 'down' || live === 'offline') wasDown.current = true;
        else if (live === 'live') wasDown.current = false;
    }, [live]);

    const tabs = TABS.filter((t) => !t.adminOnly || isAdmin);
    const tab = (tabs.find((t) => t.id === hash) ?? tabs[0]).id;

    return (
        <div className="dash">
            <div className="dash-head">
                <nav className="tabs" aria-label="Dashboard">
                    {tabs.map((t) => (
                        <a key={t.id} href={`#${t.id}`} aria-current={t.id === tab ? 'page' : undefined}>
                            {t.label}
                        </a>
                    ))}
                </nav>
                <p className="live" data-live={live} role="status">{LIVE_LABEL[live]}</p>
            </div>

            {(live === 'down' || live === 'offline') && (
                <p className="banner" role="status">
                    Số liệu có thể đã cũ. Trang sẽ tự cập nhật khi kết nối trở lại, bạn không cần tải lại.
                </p>
            )}

            {tab === 'tong-quan' &&
                (devices ? (
                    <Overview devices={devices} config={config} />
                ) : failed ? (
                    <p role="alert">Không tải được dữ liệu tổng quan. Kiểm tra kết nối rồi tải lại trang.</p>
                ) : (
                    <p>Đang tải dữ liệu…</p>
                ))}
            {tab === 'lich-su' && <Dashboard reconnects={reconnects} listener={listener} />}
            {tab === 'canh-bao' && <p className="muted">Danh sách cảnh báo mới làm ở bước sau. Các đợt cảnh báo cũ đang nằm ở tab Lịch sử.</p>}
            {tab === 'nguoi-dung' && <p className="muted">Quản lý người dùng sẽ làm ở bước sau.</p>}
        </div>
    );
}
