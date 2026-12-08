// Dùng chung cho hai tab quản trị: tải dữ liệu, chạy một thao tác, báo kết quả.
import { useEffect, useState } from 'react';

export function useAdmin<T>(load: () => Promise<T>) {
    const [data, setData] = useState<T | null>(null);
    const [loadFailed, setLoadFailed] = useState(false);
    const [seq, setSeq] = useState(0);
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

    useEffect(() => {
        let cancelled = false;
        load()
            .then((d) => {
                if (cancelled) return;
                setData(d);
                setLoadFailed(false);
            })
            .catch(() => {
                if (!cancelled) setLoadFailed(true);
            });
        return () => {
            cancelled = true;
        };
    }, [seq]);

    /** Trả true nếu thành công. Thành công hay lỗi đều tải lại, để màn hình khớp với server. */
    async function run(action: () => Promise<void>, done: string): Promise<boolean> {
        setBusy(true);
        setMessage(null);
        try {
            await action();
            setMessage({ ok: true, text: done });
            return true;
        } catch (e) {
            setMessage({ ok: false, text: (e as Error).message });
            return false;
        } finally {
            setBusy(false);
            setSeq((n) => n + 1);
        }
    }

    return { data, loadFailed, seq, busy, message, run };
}
