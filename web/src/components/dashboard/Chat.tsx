// Tab Hỏi đáp: hội thoại với chatbot (api/app/chat.py). Hiện từng bước tra dữ liệu để người dùng thấy số liệu lấy từ đâu.
import { useEffect, useRef, useState } from 'react';
import { describeTool, MAX_QUESTION, toRequest, type Turn } from '../../lib/chat';
import { askChat } from '../../lib/data';

const SUGGESTIONS = ['Phòng nào đang có không khí xấu nhất?', 'Hiện có cảnh báo nào đang mở không?', 'Tóm tắt 24 giờ qua của Phòng 1'];

// shortcut: giữ hội thoại khi đổi tab (Shell gỡ component), mất khi tải lại trang; cần giữ lâu hơn thì lưu ở server
let saved: Turn[] = [];

export default function Chat() {
    const [turns, setTurns] = useState<Turn[]>(saved);
    const [text, setText] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [remaining, setRemaining] = useState<number | null>(null);
    const end = useRef<HTMLDivElement>(null);

    useEffect(() => {
        end.current?.scrollIntoView?.({ block: 'nearest' }); // phải có ngoặc nhọn: effect mà trả giá trị thì React coi đó là hàm dọn dẹp
    }, [turns, busy]);

    const commit = (next: Turn[]) => {
        saved = next; // ghi cả khi component đã bị gỡ giữa chừng: câu trả lời đã tốn tiền, không để mất
        setTurns(next);
    };

    async function ask(question: string) {
        const q = question.trim();
        if (!q || busy) return;
        const next: Turn[] = [...turns, { role: 'user', content: q }];
        commit(next);
        setText('');
        setError(null);
        setBusy(true);
        try {
            const r = await askChat(toRequest(next));
            commit([...next, { role: 'assistant', content: r.answer, tools: r.tools }]);
            setRemaining(r.remaining);
        } catch (e) {
            commit(turns); // bỏ câu hỏi vừa gửi để lịch sử luôn xen kẽ user/assistant, trả chữ về ô nhập để gửi lại
            setText(q);
            setError((e as Error).message);
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="chat">
            <p className="chat-note">
                Câu hỏi được gửi tới Anthropic (nhà cung cấp mô hình AI) để trả lời và được ghi vào nhật ký hệ thống, nên đừng nhập thông tin cá nhân.
                Chatbot có thể nhầm: hãy đối chiếu số liệu gốc ở các tab khác.
            </p>

            <div className="chat-log" role="log" aria-live="polite" aria-label="Cuộc trò chuyện">
                {turns.length === 0 && (
                    <div className="chat-suggest">
                        {SUGGESTIONS.map((s) => (
                            <button key={s} type="button" disabled={busy} onClick={() => void ask(s)}>{s}</button>
                        ))}
                    </div>
                )}
                {turns.map((t, i) => (
                    <div key={i} className="chat-turn" data-role={t.role}>
                        <p className="chat-who">{t.role === 'user' ? 'Bạn' : 'EpiSense'}</p>
                        <p className="chat-text">{t.content}</p>
                        {!!t.tools?.length && <p className="chat-tools">Đã tra: {t.tools.map(describeTool).join(' · ')}</p>}
                    </div>
                ))}
                {busy && <p className="chat-busy" role="status">Đang tra dữ liệu…</p>}
                <div ref={end} />
            </div>

            {error && <p className="banner" role="alert">{error}</p>}

            <form
                className="chat-form"
                onSubmit={(e) => {
                    e.preventDefault();
                    void ask(text);
                }}
            >
                <label className="sr-only" htmlFor="chat-q">Câu hỏi</label>
                <textarea
                    id="chat-q" rows={2} maxLength={MAX_QUESTION} value={text} placeholder="Hỏi về số đo, cảnh báo hoặc robot…"
                    onChange={(e) => setText(e.target.value)}
                    onKeyDown={(e) => {
                        // isComposing: đang gõ dấu tiếng Việt (Telex/VNI) thì Enter chỉ chốt chữ, không gửi
                        if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                            e.preventDefault();
                            void ask(text);
                        }
                    }}
                />
                <button type="submit" disabled={busy || !text.trim()}>Gửi</button>
            </form>

            <p className="chat-meta">
                {remaining !== null && `Còn ${remaining} câu hỏi trong giờ này. `}
                {turns.length > 0 && (
                    <button type="button" disabled={busy} onClick={() => { commit([]); setError(null); }}>Cuộc trò chuyện mới</button>
                )}
            </p>
        </div>
    );
}
