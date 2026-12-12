---
title: "Dashboard theo dõi trực tiếp: đọc chất lượng không khí từng phòng"
description: "Dashboard EpiSense cho xem AQI, TVOC, eCO2, nhiệt độ và độ ẩm của từng phòng ngay trên trình duyệt, cập nhật liên tục và đánh dấu rõ thiết bị mất kết nối."
date: 2026-11-30T09:46:00+07:00
---

Dashboard của EpiSense hiển thị số đo mới nhất của từng thiết bị và tự cập nhật, bạn không cần tải lại trang. Mỗi phòng và mỗi robot có một ô riêng, nhìn lướt là biết chỗ nào đang ổn, chỗ nào cần chú ý.

![Thang 5 bậc chất lượng không khí trên dashboard](/news/thang-5-bac.svg)

*Hình: thang 5 bậc dùng xuyên suốt dashboard.*

## Các tab

- **Tổng quan.** Mỗi thiết bị một ô: AQI dạng đồng hồ 5 cung, TVOC và eCO2 dạng thanh có vạch ngưỡng, nhiệt độ, độ ẩm và các cảnh báo đang mở. Thiết bị mất kết nối được vẽ khác hẳn (viền đứt), vẫn giữ số đo cũ kèm thời điểm đo để bạn biết số liệu đã cũ đến đâu.
- **Lịch sử.** Biểu đồ AQI, TVOC, eCO2, nhiệt độ và độ ẩm theo khoảng thời gian bạn chọn, từ 1 giờ đến 7 ngày. Các đợt cảnh báo được tô ngay trên đường cong.
- **Cảnh báo.** Danh sách các đợt cảnh báo: thời điểm bắt đầu, kết thúc và diễn biến.
- **Robot.** Bản đồ khu vực, vệt đường tuần tra tô màu theo bậc chất lượng không khí dọc đường đi, và thanh tua để xem lại từng thời điểm.
- **Luật cảnh báo** và **Người dùng.** Dành cho người vận hành và quản trị viên, hiện theo quyền được cấp.

## Đọc màu thế nào

Chất lượng không khí được chia 5 bậc từ "Rất tốt" đến "Không lành mạnh". Màu chỉ là phần hỗ trợ: mỗi nhãn luôn đi kèm số bậc và tên bậc, để người khó phân biệt màu vẫn đọc được. Bộ màu cho nền sáng và nền tối được chọn riêng để đủ tương phản.

## Cảnh báo không nhấp nháy

Khi một chỉ số lên bậc 4 (Kém) trở lên, hệ thống gửi thông báo qua Telegram. Để cảnh báo không bật tắt liên tục khi số đo dao động quanh ngưỡng, hệ thống chỉ mở cảnh báo sau khi vượt ngưỡng đủ lâu, chỉ đóng khi số đo xuống hẳn dưới ngưỡng thấp hơn, và có thời gian nghỉ giữa hai lần báo.

Nếu một thiết bị ngừng gửi dữ liệu, đường biểu đồ bị ngắt thay vì nối liền, vì khoảng trống cũng là thông tin.

## Truy cập

Dashboard yêu cầu tài khoản. Nếu bạn cần quyền xem, hãy gửi yêu cầu qua trang [Liên hệ](/lien-he/). Sau khi đăng nhập, nút tròn ở góc dưới bên phải mở trợ lý AI, nơi bạn có thể hỏi bằng tiếng Việt về số đo và cảnh báo hiện tại.
