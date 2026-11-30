const TZ = 'Asia/Ho_Chi_Minh'; // GMT+7, Việt Nam không dùng giờ mùa hè

const formatter = new Intl.DateTimeFormat('vi-VN', {
    timeZone: TZ,
    weekday: 'long',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
});

/** Ví dụ: "Thứ hai, 30/11/2026, 09:46 (GMT+7)". Luôn theo giờ Việt Nam, không phụ thuộc máy build. */
export function formatPostDate(date: Date): string {
    const p: Record<string, string> = {};
    for (const part of formatter.formatToParts(date)) p[part.type] = part.value;
    const weekday = p.weekday.charAt(0).toUpperCase() + p.weekday.slice(1).toLowerCase();
    return `${weekday}, ${p.day}/${p.month}/${p.year}, ${p.hour}:${p.minute} (GMT+7)`;
}