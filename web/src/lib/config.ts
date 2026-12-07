// Ràng buộc của API: bucketS >= 10 và hours*3600/bucketS <= 2000
export const RANGES = [
    { id: '1h', label: '1 giờ', hours: 1, bucketS: 30 },
    { id: '6h', label: '6 giờ', hours: 6, bucketS: 120 },
    { id: '24h', label: '24 giờ', hours: 24, bucketS: 300 },
    { id: '7d', label: '7 ngày', hours: 168, bucketS: 900 },
] as const;
