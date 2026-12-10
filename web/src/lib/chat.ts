// Logic thuần của khung chat nổi (ChatWidget): node test được (web/test_chat.mjs).
export type ToolStep = { name: string; input: Record<string, unknown> | null; ok: boolean };
export type Turn = { role: 'user' | 'assistant'; content: string; tools?: ToolStep[] };
export type ChatReply = { answer: string; tools: ToolStep[]; remaining: number };

// Khớp giới hạn của api/app/chat_loop.py: tối đa 8 tin, câu hỏi ≤ 1000 và câu trả lời ≤ 3000 ký tự
export const MAX_QUESTION = 1000;
const MAX_SENT_TURNS = 7; // lẻ để lát cắt luôn bắt đầu và kết thúc bằng user
const MAX_ANSWER_SENT = 3000;

/** Phần lịch sử gửi lên server: chỉ chữ, lát cắt gần nhất, bắt đầu bằng user. */
export function toRequest(turns: Turn[]): { role: Turn['role']; content: string }[] {
    let part = turns.slice(-MAX_SENT_TURNS);
    if (part[0]?.role === 'assistant') part = part.slice(1);
    return part.map((t) => ({ role: t.role, content: t.content.slice(0, t.role === 'user' ? MAX_QUESTION : MAX_ANSWER_SENT) }));
}

const TOOL_LABEL: Record<string, string> = {
    get_overview: 'Tình trạng hiện tại',
    get_history: 'Lịch sử',
    list_alerts: 'Cảnh báo',
    get_thresholds: 'Ngưỡng',
    list_patrols: 'Lượt tuần tra',
};

/** Một bước tra dữ liệu, viết cho người đọc: để họ thấy câu trả lời lấy từ đâu. */
export function describeTool({ name, input, ok }: ToolStep): string {
    const device = typeof input?.device_id === 'string' ? ` ${input.device_id}` : '';
    const hours = typeof input?.hours === 'number' ? `, ${input.hours} giờ` : '';
    return `${TOOL_LABEL[name] ?? name}${device}${hours}${ok ? '' : ' (lỗi)'}`;
}

// ---- Gợi ý theo trang ----
export type SuggestionIcon = 'air' | 'bell' | 'clock' | 'robot' | 'rule';
export type Suggestion = { title: string; hint: string; q: string; icon: SuggestionIcon };

const GENERAL: Suggestion[] = [
    { icon: 'air', title: 'Không khí xấu nhất', hint: 'Phòng nào đang có bậc cao nhất', q: 'Phòng nào đang có không khí xấu nhất?' },
    { icon: 'bell', title: 'Cảnh báo đang mở', hint: 'Những cảnh báo chưa được đóng', q: 'Hiện có cảnh báo nào đang mở không?' },
    { icon: 'clock', title: 'Tóm tắt 24 giờ qua', hint: 'Diễn biến số đo của Phòng 1', q: 'Tóm tắt 24 giờ qua của Phòng 1' },
];

// Mỗi tab của dashboard một bộ gợi ý; câu hỏi nào cũng phải trả lời được bằng các tool trong api/app/chat_tools.py
const BY_TAB: Record<string, Suggestion[]> = {
    'lich-su': [
        { icon: 'clock', title: 'Tóm tắt 24 giờ qua', hint: 'Diễn biến số đo của Phòng 1', q: 'Tóm tắt 24 giờ qua của Phòng 1' },
        { icon: 'air', title: 'So sánh eCO2 các phòng', hint: 'Trong 24 giờ qua', q: 'So sánh eCO2 của ba phòng trong 24 giờ qua' },
        { icon: 'air', title: 'TVOC cao nhất tuần qua', hint: 'Phòng nào và vào lúc nào', q: 'Trong 7 ngày qua, phòng nào có TVOC cao nhất và vào lúc nào?' },
    ],
    'canh-bao': [
        { icon: 'bell', title: 'Cảnh báo đang mở', hint: 'Những cảnh báo chưa được đóng', q: 'Hiện có cảnh báo nào đang mở không?' },
        { icon: 'clock', title: 'Cảnh báo tuần qua', hint: 'Liệt kê theo thiết bị', q: 'Trong 7 ngày qua đã có những cảnh báo nào?' },
        { icon: 'bell', title: 'Thiết bị hay cảnh báo nhất', hint: 'Trong 7 ngày qua', q: 'Thiết bị nào bị cảnh báo nhiều nhất trong 7 ngày qua?' },
    ],
    robot: [
        { icon: 'robot', title: 'Lượt tuần tra gần đây', hint: 'Thời gian và số điểm', q: 'Các lượt tuần tra gần đây của robot diễn ra thế nào?' },
        { icon: 'robot', title: 'Robot có đang chạy không', hint: 'Lượt tuần tra đang diễn ra', q: 'Hiện có lượt tuần tra nào đang chạy không?' },
        { icon: 'air', title: 'Số đo mới nhất của robot', hint: 'Cảm biến trên robot-01', q: 'Số đo mới nhất của robot-01 là bao nhiêu?' },
    ],
    luat: [
        { icon: 'rule', title: 'Ngưỡng TVOC', hint: 'Các bậc đang áp dụng', q: 'Ngưỡng cảnh báo TVOC hiện là bao nhiêu?' },
        { icon: 'rule', title: 'Các bậc eCO2', hint: 'Cận dưới của từng bậc', q: 'Các bậc eCO2 được chia thế nào?' },
        { icon: 'rule', title: 'Luật riêng của Phòng 1', hint: 'Luật ghi đè luật chung', q: 'Phòng 1 có luật cảnh báo riêng nào khác luật chung không?' },
    ],
};

/** pathname và hash của trang hiện tại; hash chỉ có nghĩa ở /dashboard. */
export function suggestionsFor(pathname: string, hash: string): Suggestion[] {
    return pathname.startsWith('/dashboard') ? (BY_TAB[hash.replace(/^#/, '')] ?? GENERAL) : GENERAL;
}
