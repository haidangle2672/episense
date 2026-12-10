// Khung dashboard v2: tab theo hash, MỘT kết nối SSE dùng chung, dữ liệu /overview.
import { useEffect, useRef, useState } from 'react';
import './dashboard.css';
import { useAuth } from '../../lib/auth';
import { fetchOverview, fetchRules } from '../../lib/data';
import { useLiveStream, type LiveState } from '../../lib/hooks';
import { applyLive, type OverviewDevice, type RulesConfig } from '../../lib/overview';
import AlertList from './AlertList';
import Chat from './Chat';
import History from './History';
import Overview from './Overview';
import Robot from './Robot';
import Rules from './Rules';
import Users from './Users';

const LIVE_LABEL: Record<LiveState, string> = {
    live: 'Trực tiếp',
    connecting: 'Đang kết nối…',
    down: 'Mất kết nối máy chủ, đang thử lại',
    offline: 'Không có kết nối mạng',
};

// perm chỉ để ẩn giao diện; quyền thật do API kiểm (api/app/policy.py)
const TABS: { id: string; label: string; perm?: string }[] = [
    { id: 'tong-quan', label: 'Tổng quan' },
    { id: 'lich-su', label: 'Lịch sử' },
    { id: 'canh-bao', label: 'Cảnh báo' },
    { id: 'robot', label: 'Robot' },
    { id: 'hoi-dap', label: 'Hỏi đáp' },
    { id: 'luat', label: 'Luật cảnh báo', perm: 'rules:write' },
    { id: 'nguoi-dung', label: 'Người dùng', perm: 'users:manage' },
];

export default function Shell() {
    const auth = useAuth();
    const me = auth.status === 'authenticated' ? auth.user : null;
    const [hash, setHash] = useState(() => location.hash.slice(1));
    const [devices, setDevices] = useState<OverviewDevice[] | null>(null);
    const [config, setConfig] = useState<RulesConfig | null>(null);
    const [failed, setFailed] = useState(false);
    const [reconnects, setReconnects] = useState(0);
    const [alertSeq, setAlertSeq] = useState(0);
    const [rulesSeq, setRulesSeq] = useState(0); // sửa luật xong thì vạch ngưỡng ở các tab khác đổi theo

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
    }, [reconnects, rulesSeq]);

    const live = useLiveStream((type, data) => {
        if (type === 'air_alert') setAlertSeq((n) => n + 1); // tải lại /overview thay vì tự ghép mở/đóng
        else if (type === 'telemetry' || type === 'status') setDevices((list) => list && applyLive(list, type, data));
    });

    // Vừa có kết nối trở lại sau khi mất: đã bỏ lỡ sự kiện, tải lại mọi thứ
    const wasDown = useRef(false);
    useEffect(() => {
        if (live === 'live' && wasDown.current) setReconnects((n) => n + 1);
        if (live === 'down' || live === 'offline') wasDown.current = true;
        else if (live === 'live') wasDown.current = false;
    }, [live]);

    const tabs = TABS.filter((t) => !t.perm || me?.perms?.includes(t.perm));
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

            {tab === 'nguoi-dung' ? (
                <Users me={me!.user} />
            ) : tab === 'hoi-dap' ? (
                <Chat />
            ) : tab === 'luat' ? (
                <Rules devices={devices ?? []} onSaved={() => setRulesSeq((n) => n + 1)} />
            ) : !devices ? (
                failed ? <p role="alert">Không tải được dữ liệu. Kiểm tra kết nối rồi tải lại trang.</p> : <p>Đang tải dữ liệu…</p>
            ) : tab === 'tong-quan' ? (
                <Overview devices={devices} config={config} />
            ) : tab === 'lich-su' ? (
                <History devices={devices} config={config} reconnects={reconnects} alertSeq={alertSeq} />
            ) : tab === 'robot' ? (
                <Robot devices={devices} config={config} reconnects={reconnects} />
            ) : (
                <AlertList devices={devices} reconnects={reconnects} alertSeq={alertSeq} />
            )}
        </div>
    );
}
