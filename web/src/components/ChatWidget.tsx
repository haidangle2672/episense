// Trợ lý AI dạng khung chat nổi, gắn trong Base.astro nên có ở mọi trang. Chỉ hiện khi đã đăng nhập (API /api/v1/chat cần phiên).
import { useEffect, useRef, useState, type ReactNode } from 'react';
import './ChatWidget.css';
import { describeTool, MAX_QUESTION, suggestionsFor, toRequest, type SuggestionIcon, type Turn } from '../lib/chat';
import { askChat } from '../lib/data';
import { useAuth } from '../lib/auth';

const KEY = 'episense-chat';

const ICONS: Record<SuggestionIcon, ReactNode> = {
    air: <path d="M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8" />,
    bell: <path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20a2 2 0 0 0 4 0" />,
    clock: <path d="M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z" />,
    robot: <path d="M12 3v3M7 6h10a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2zM9.5 11v1.5M14.5 11v1.5M9 20h6" />,
    rule: <path d="M4 7h10M18 7h2M4 17h2M10 17h10M14 4v6M8 14v6" />,
};

const Svg = ({ children }: { children: ReactNode }) => (
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        {children}
    </svg>
);

// Biểu tượng: bong bóng thoại chứa nhịp xung (cùng họ với logo EpiSense)
const Mark = () => (
    <Svg>
        <path d="M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5h-7.5L7 20.5V17H5a1.5 1.5 0 0 1-1.5-1.5V6A1.5 1.5 0 0 1 5 4.5z" />
        <path d="M6.5 11h2.5l1.5-3 2.5 6 1.5-3h3" />
    </Svg>
);

// shortcut: sessionStorage giữ hội thoại qua các trang và khi tải lại, mất khi đóng tab hoặc đăng xuất; cần lâu hơn thì lưu ở server
function load(): { turns: Turn[]; open: boolean } {
    try {
        const s = JSON.parse(sessionStorage.getItem(KEY) ?? '{}');
        const turns = Array.isArray(s.turns)
            ? s.turns.filter((t: Turn) => (t?.role === 'user' || t?.role === 'assistant') && typeof t.content === 'string')
                .map((t: Turn) => ({ ...t, tools: Array.isArray(t.tools) ? t.tools : undefined }))
            : [];
        return { turns, open: s.open === true };
    } catch {
        return { turns: [], open: false };
    }
}

export default function ChatWidget() {
    const auth = useAuth();
    const [init] = useState(load);
    const [open, setOpen] = useState(init.open);
    const [hash, setHash] = useState(() => (typeof location === 'undefined' ? '' : location.hash)); // tab của dashboard, để gợi ý đúng tab
    const [turns, setTurns] = useState<Turn[]>(init.turns);
    const [text, setText] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [remaining, setRemaining] = useState<number | null>(null);
    const end = useRef<HTMLDivElement>(null);
    const input = useRef<HTMLTextAreaElement>(null);
    const launcher = useRef<HTMLButtonElement>(null);
    const wasOpen = useRef(open);

    useEffect(() => {
        if (auth.status === 'authenticated') sessionStorage.setItem(KEY, JSON.stringify({ turns, open }));
    }, [auth.status, turns, open]);

    useEffect(() => {
        if (auth.status !== 'anonymous') return;
        sessionStorage.removeItem(KEY); // đăng xuất hoặc hết phiên thì xóa hội thoại, người sau không thấy
        setTurns([]);
    }, [auth.status]);

    useEffect(() => {
        const onHash = () => setHash(location.hash);
        window.addEventListener('hashchange', onHash);
        return () => window.removeEventListener('hashchange', onHash);
    }, []);

    useEffect(() => {
        end.current?.scrollIntoView?.({ block: 'nearest' }); // phải có ngoặc nhọn: effect mà trả giá trị thì React coi đó là hàm dọn dẹp
    }, [turns, busy, open]);

    useEffect(() => {
        if (open) input.current?.focus();
        else if (wasOpen.current) launcher.current?.focus(); // đóng khung thì trả focus về nút tròn
        wasOpen.current = open;
    }, [open]);

    useEffect(() => {
        if (!open) return;
        const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false); // ở cửa sổ, không ở khung: vừa tải lại trang thì focus chưa nằm trong khung
        window.addEventListener('keydown', esc);
        return () => window.removeEventListener('keydown', esc);
    }, [open]);

    if (auth.status === 'loading' || auth.status === 'error') return null;
    const anon = auth.status === 'anonymous';
    if (anon && location.pathname.startsWith('/dang-nhap')) return null; // đang ở trang đăng nhập thì mời đăng nhập là thừa

    async function ask(question: string) {
        const q = question.trim();
        if (!q || busy) return;
        const next: Turn[] = [...turns, { role: 'user', content: q }];
        setTurns(next);
        setText('');
        setError(null);
        setBusy(true);
        try {
            const r = await askChat(toRequest(next));
            setTurns([...next, { role: 'assistant', content: r.answer, tools: r.tools }]);
            setRemaining(r.remaining);
        } catch (e) {
            setTurns(turns); // bỏ câu hỏi vừa gửi để lịch sử luôn xen kẽ user/assistant, trả chữ về ô nhập để gửi lại
            setText(q);
            setError((e as Error).message);
        } finally {
            setBusy(false);
        }
    }

    if (!open) {
        return (
            <button ref={launcher} type="button" className="cw-launch" aria-label="Mở trợ lý AI" onClick={() => setOpen(true)}>
                <Mark />
                <span className="cw-tip" aria-hidden="true">Mở trợ lý AI</span>
            </button>
        );
    }

    return (
        <section className="cw-panel" role="dialog" aria-label="Trợ lý AI" data-anon={anon || undefined}>
            <header className="cw-head">
                <span className="cw-logo"><Mark /></span>
                <h2>EpiSense <small>· Trợ lý AI</small></h2>
                <button type="button" aria-label="Cuộc trò chuyện mới" title="Cuộc trò chuyện mới" disabled={busy || turns.length === 0}
                    onClick={() => { setTurns([]); setError(null); input.current?.focus(); }}>
                    <Svg><path d="M12 5v14M5 12h14" /></Svg>
                </button>
                <button type="button" aria-label="Đóng trợ lý AI" title="Đóng" onClick={() => setOpen(false)}>
                    <Svg><path d="M6 6l12 12M18 6L6 18" /></Svg>
                </button>
            </header>

            {anon ? (
                <div className="cw-log">
                    <p className="cw-hello">
                        Xin chào,<br /><span>hãy đăng nhập để hỏi trợ lý AI.</span>
                    </p>
                    <p className="cw-text">Trợ lý trả lời về số đo, cảnh báo và robot của EpiSense, dành cho tài khoản đã được cấp.</p>
                    <a className="btn btn-primary cw-login" href={`/dang-nhap/?next=${encodeURIComponent(location.pathname + location.search)}`}>Đăng nhập</a>
                </div>
            ) : (
                <>
                    <div className="cw-log" role="log" aria-live="polite" aria-label="Cuộc trò chuyện">
                        {turns.length === 0 && (
                            <>
                                <p className="cw-hello">
                                    Xin chào,<br /><span>bạn muốn biết gì về chất lượng không khí?</span>
                                </p>
                                <p className="cw-label">Gợi ý</p>
                                <ul className="cw-suggest">
                                    {suggestionsFor(location.pathname, hash).map((s) => (
                                        <li key={s.q}>
                                            <button type="button" disabled={busy} onClick={() => void ask(s.q)}>
                                                <span className="cw-ico"><Svg>{ICONS[s.icon]}</Svg></span>
                                                <span><strong>{s.title}</strong><small>{s.hint}</small></span>
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            </>
                        )}
                        {turns.map((t, i) => (
                            <div key={i} className="cw-turn" data-role={t.role}>
                                <p className="cw-text">{t.content}</p>
                                {!!t.tools?.length && <p className="cw-tools">Đã tra: {t.tools.map(describeTool).join(' · ')}</p>}
                            </div>
                        ))}
                        {busy && <p className="cw-busy" role="status">Đang tra dữ liệu…</p>}
                        {error && <p className="cw-error" role="alert">{error}</p>}
                        <div ref={end} />
                    </div>

                    <form
                        className="cw-form"
                        onSubmit={(e) => {
                            e.preventDefault();
                            void ask(text);
                        }}
                    >
                        <label className="sr-only" htmlFor="cw-q">Câu hỏi</label>
                        <textarea
                            id="cw-q" ref={input} rows={2} maxLength={MAX_QUESTION} value={text} placeholder="Hỏi về số đo, cảnh báo hoặc robot…"
                            onChange={(e) => setText(e.target.value)}
                            onKeyDown={(e) => {
                                // isComposing: đang gõ dấu tiếng Việt (Telex/VNI) thì Enter chỉ chốt chữ, không gửi
                                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                                    e.preventDefault();
                                    void ask(text);
                                }
                            }}
                        />
                        <button type="submit" aria-label="Gửi" disabled={busy || !text.trim()}>
                            <Svg><path d="M12 19V5M6 11l6-6 6 6" /></Svg>
                        </button>
                    </form>
                    <p className="cw-foot">
                        Trợ lý AI có thể nhầm, hãy đối chiếu số liệu gốc. Câu hỏi được gửi tới Anthropic và ghi nhật ký, đừng nhập thông tin cá nhân.
                        {remaining !== null && ` Còn ${remaining} câu trong giờ này.`}
                    </p>
                </>
            )}
        </section>
    );
}
