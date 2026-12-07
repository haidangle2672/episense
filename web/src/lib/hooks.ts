import { useEffect, useRef, useState } from 'react';
import { refresh } from './auth';

export type LiveState = 'connecting' | 'live' | 'down' | 'offline';

const STALE_MS = 45_000; // quá lâu không nhận được gì, kể cả ping (server gửi ping mỗi 15 giây khi rảnh)
const BACKOFF = [1000, 2000, 5000, 10_000, 30_000];

/** SSE có tự phát hiện mất kết nối, tự nối lại có backoff, và phản ứng với online/offline. */
export function useLiveStream(onEvent: (type: string, data: any) => void): LiveState {
    const [state, setState] = useState<LiveState>('connecting');
    const handler = useRef(onEvent);
    handler.current = onEvent; // luôn gọi bản mới nhất mà không phải mở lại kết nối

    useEffect(() => {
        let es: EventSource | null = null;
        let timer: ReturnType<typeof setTimeout> | undefined;
        let attempt = 0;
        let lastMsg = Date.now();
        let disposed = false;

        const clearTimer = () => {
            if (timer) clearTimeout(timer);
            timer = undefined;
        };
        const close = () => {
            es?.close();
            es = null;
        };
        const schedule = () => {
            clearTimer();
            const wait = BACKOFF[Math.min(attempt, BACKOFF.length - 1)];
            attempt += 1;
            timer = setTimeout(connect, wait);
        };
        const fail = () => {
            close();
            setState(navigator.onLine ? 'down' : 'offline');
            void refresh(); // nếu phiên hết hạn (401) thì RequireAuth sẽ chuyển sang trang đăng nhập
            if (navigator.onLine) schedule(); // đang offline: chờ sự kiện 'online'
        };

        function connect() {
            if (disposed) return;
            close();
            lastMsg = Date.now();
            setState('connecting');
            const source = new EventSource('/api/v1/stream');
            es = source;
            source.onopen = () => {
                attempt = 0;
                lastMsg = Date.now();
                setState('live');
            };
            source.onerror = () => {
                if (es === source) fail(); // tự quản việc nối lại, không dựa vào cơ chế mặc định
            };
            for (const type of ['telemetry', 'status', 'alert', 'air_alert', 'ping']) {
                source.addEventListener(type, (e) => {
                    lastMsg = Date.now();
                    if (type === 'ping') return;
                    try {
                        handler.current(type, JSON.parse((e as MessageEvent).data));
                    } catch {
                        /* bỏ qua tin hỏng */
                    }
                });
            }
        }

        const onOffline = () => {
            close();
            clearTimer();
            setState('offline');
        };
        const onOnline = () => {
            clearTimer();
            attempt = 0;
            connect();
        };
        window.addEventListener('offline', onOffline);
        window.addEventListener('online', onOnline);

        const watchdog = setInterval(() => {
            if (es && Date.now() - lastMsg > STALE_MS) fail(); // kết nối treo im lặng
        }, 5000);

        if (navigator.onLine) connect();
        else setState('offline');

        return () => {
            disposed = true;
            clearInterval(watchdog);
            clearTimer();
            window.removeEventListener('offline', onOffline);
            window.removeEventListener('online', onOnline);
            close();
        };
    }, []);

    return state;
}

export function useNow(intervalMs: number): number {
    const [now, setNow] = useState(() => Date.now());
    useEffect(() => {
        const id = setInterval(() => setNow(Date.now()), intervalMs);
        return () => clearInterval(id);
    }, [intervalMs]);
    return now;
}

export function usePrefersReducedMotion(): boolean {
    const [reduce, setReduce] = useState(false);
    useEffect(() => {
        const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
        const on = () => setReduce(mq.matches);
        on();
        mq.addEventListener('change', on);
        return () => mq.removeEventListener('change', on);
    }, []);
    return reduce;
}