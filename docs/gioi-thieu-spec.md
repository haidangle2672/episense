# Yêu cầu cho Claude Code: Viết lại trang "Giới thiệu" và footer của episense.io.vn

## PHẦN A. Hướng dẫn thực hiện

1. **Phạm vi:** chỉ sửa trang Giới thiệu và `site-footer-inner` trong `web/` (Astro + React islands). Không đụng tới dashboard, API hay các service khác.
2. **Phong cách:** trang giới thiệu sản phẩm, ngắn gọn, hiện đại. Dùng hero, thẻ tính năng có icon, và một sơ đồ "Cách hoạt động". Giữ nguyên hệ thống thiết kế hiện có (màu theo chủ đề dịch tễ học, font, animation, component). Đoạn văn căn đều (`text-align: justify`).
3. **Sơ đồ:** dựng thành SVG inline hoặc component HTML/CSS tĩnh. **Không** tải Mermaid từ CDN (CSP sẽ chặn). Trên mobile xếp dọc, có `aria-label`.
4. **Bảo mật:** không đưa lên trang IP server, số cổng, tên tài khoản hay chi tiết hạ tầng.
5. **Kiểm tra:** `tools/build-web.sh` build không lỗi; trang hiển thị đúng ở chiều rộng 375 px và 1440 px; Console không có lỗi CSP; footer mới hiện trên mọi trang.
6. **Commit:**
   ```bash
   git add web/
   git commit -m "Rewrite About page as product intro and add thesis info to footer"
   ```

---

## PHẦN B. Nội dung trang Giới thiệu

**SEO**
- Title: `Giới thiệu | EpiSense`
- Meta description: `EpiSense kết hợp robot tự hành, cảm biến IoT và AI để giám sát muỗi và môi trường theo thời gian thực, hỗ trợ phòng chống sốt xuất huyết.`

---

### Hero

**Tiêu đề:** EpiSense: Giám sát muỗi thông minh cho cộng đồng khỏe mạnh

**Phụ đề:** Robot tự hành, cảm biến IoT và trí tuệ nhân tạo cùng làm việc để biết muỗi ở đâu, môi trường ra sao, ngay lúc này.

**Nút:** `Xem Dashboard` → `/dashboard/` · `Liên hệ` → trang Liên hệ

---

### 1. Vì sao có EpiSense?

Sốt xuất huyết lây truyền qua muỗi vằn và vẫn là mối lo lớn ở các đô thị nhiệt đới. Hiện nay, việc theo dõi muỗi chủ yếu dựa vào bẫy cố định và lấy mẫu thủ công: tốn công sức, chậm, và bỏ sót nhiều khu vực.

EpiSense tự động hóa công việc này, giúp có thông tin **nhanh hơn, rộng hơn và liên tục hơn**.

---

### 2. EpiSense có gì?

Sáu thẻ tính năng, mỗi thẻ gồm icon, tiêu đề và 1–2 câu mô tả.

**🤖 Robot tuần tra tự hành**
Robot tự vẽ bản đồ, tự tìm đường và né vật cản. Robot ưu tiên đi tới những nơi dễ có muỗi, đồng thời luôn giữ được kết nối mạng.

**🦟 Nhận diện muỗi bằng AI**
Camera trên robot kết hợp mô hình AI nhận diện và đếm muỗi ngay tại chỗ. Robot chỉ gửi về kết quả, không cần gửi cả video.

**🌡️ Trạm cảm biến môi trường**
Các trạm nhỏ gọn đo liên tục nhiệt độ, độ ẩm và chất lượng không khí, những yếu tố ảnh hưởng trực tiếp tới sự phát triển của muỗi.

**📊 Dashboard thời gian thực**
Xem số liệu hiện tại, biểu đồ lịch sử và trạng thái từng thiết bị ngay trên trình duyệt. Số liệu tự cập nhật, không cần tải lại trang.

**🔔 Cảnh báo tự động**
Khi chỉ số vượt ngưỡng, hệ thống gửi thông báo qua Telegram. Cảnh báo được lọc thông minh để không làm phiền người dùng bằng tin báo dồn dập.

**🔒 An toàn và bảo mật**
Dữ liệu được mã hóa trên đường truyền, mỗi thiết bị có định danh riêng, và người dùng phải đăng nhập theo vai trò được cấp.

---

### 3. Cách hoạt động

Một sơ đồ ngang gồm 4 bước, có mũi tên nối giữa các bước. Mỗi bước có icon, tiêu đề ngắn và 1 câu mô tả.

```mermaid
flowchart LR
  A["① Thu thập<br/>Robot và trạm cảm biến<br/>đo môi trường, đếm muỗi"] --> B["② Truyền dữ liệu<br/>Gửi về máy chủ qua Wi-Fi,<br/>mã hóa an toàn"]
  B --> C["③ Phân tích<br/>Lưu trữ, tổng hợp,<br/>phát hiện bất thường"]
  C --> D["④ Hiển thị & cảnh báo<br/>Dashboard trực tuyến,<br/>thông báo Telegram"]
```

---

### 4. Dành cho ai?

Ba thẻ nhỏ:

- **Cơ quan y tế dự phòng:** theo dõi tình hình muỗi và môi trường liên tục, phát hiện điểm nóng sớm.
- **Bệnh viện, trường học, khu dân cư:** giám sát tự động các khu vực cần bảo vệ.
- **Nhà nghiên cứu:** có nguồn dữ liệu môi trường theo thời gian, dùng cho phân tích dịch tễ.

---

### 5. Website có gì?

Danh sách ngắn, mỗi mục là một liên kết:

- **Trang chủ:** tổng quan về EpiSense.
- **Dashboard:** số liệu và biểu đồ thời gian thực (cần đăng nhập).
- **Tin tức:** cập nhật về dự án.
- **Liên hệ:** gửi câu hỏi hoặc đề nghị hợp tác.

---

### 6. Công nghệ

Một hàng nhãn (chip) đơn giản:

`Robot Kobuki / ROS` · `LiDAR` · `YOLO AI` · `ESP32` · `MQTT` · `TLS` · `Docker` · `PostgreSQL / TimescaleDB` · `Astro + React`

---

### 7. Về dự án

Một đoạn ngắn đặt trong khung nổi bật:

EpiSense là sản phẩm nghiên cứu thuộc **Luận văn Thạc sĩ ngành Kỹ thuật Viễn thông** tại **Trường Đại học Tôn Đức Thắng**. Tác giả là **Lê Hải Đăng**, người hướng dẫn là **TS. Lê Anh Vũ**. Đề tài: *Xây dựng hệ thống robot thông minh kiểm soát mật độ muỗi dựa trên công nghệ tự hành và truyền thông IoT.*

---

## PHẦN C. Nội dung `site-footer-inner` (mọi trang)

Giữ style footer hiện có, cùng các liên kết đang có (Giới thiệu, Tin tức, Liên hệ...).

**Dòng 1 (đậm):** EpiSense: Giám sát muỗi thông minh bằng robot tự hành và IoT

**Dòng 2:** Sản phẩm thuộc Luận văn Thạc sĩ ngành Kỹ thuật Viễn thông · Trường Đại học Tôn Đức Thắng

**Dòng 3:** Tác giả: Lê Hải Đăng · Người hướng dẫn: TS. Lê Anh Vũ

**Dòng 4 (chữ nhỏ):** © 2026 Lê Hải Đăng
