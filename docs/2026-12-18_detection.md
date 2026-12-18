# Đề xuất: topic `detection` (số muỗi kèm vị trí robot)

> Trạng thái: **ĐÃ DUYỆT, phía server đã làm xong trong repo (2026-12-18)**, chờ deploy: ACL, migration `011`, `ingestor`, mục 4.5 của `docs/MQTT_CONTRACT.md`.
> Chưa làm: heatmap (API + web). Ghi chú gốc của phía robot: phía robot chưa bật gửi lên broker thật: `bridge.launch` mặc định
> `detection:=false`, và nếu chưa có quyền ACL thì broker sẽ bỏ tin mà không báo lỗi.
> Khi được duyệt: chép mục 4.5 vào `docs/MQTT_CONTRACT.md` của repo episense, rồi chép bản đó lại sang repo robot.

## Vì sao cần
Heatmap mật độ muỗi (ROADMAP 2.6, 5) cần **số muỗi gắn với vị trí**. Hiện `robot-01-ros` chỉ được ghi `pose`, và trong
hợp đồng chưa có chỗ nào chứa số muỗi. Không gửi qua `telemetry` của `robot-01`: hợp đồng mục 3 tách riêng hai nguồn,
và `alerter2` đang đọc topic này để xử lý chất lượng không khí.

## Cách đếm: theo cửa sổ thời gian, gửi cả khi không thấy muỗi
- Detector chạy khoảng 5 khung/giây. Đếm cộng dồn từng khung sẽ tính một con muỗi nhiều lần, nên robot gom theo
  **cửa sổ `window_s` giây** (mặc định 5 s) và gửi **một tin cho mỗi cửa sổ**.
- `count` = **số muỗi lớn nhất thấy được trong cùng một khung** của cửa sổ. Đây là cận dưới của số muỗi có mặt,
  không bị đếm trùng khi một con xuất hiện ở nhiều khung.
- **Cửa sổ không thấy muỗi vẫn gửi, với `count = 0`.** Heatmap cần phân biệt "đã quan sát, không có muỗi" với
  "chưa quan sát". Nếu không có tin 0 thì không chia được mật độ theo số lần quan sát.
- Vị trí là pose của robot (TF `map → base_footprint`) **tại khung có `count` lớn nhất**, hoặc tại khung cuối của cửa sổ
  nếu `count = 0`. Robot đi tối đa 0.5 m/s, nên trong 5 s có thể đi được 2.5 m. Muốn vị trí chính xác hơn thì giảm `window_s`.
- Không gửi khi: cửa sổ không có khung hình nào (camera hoặc detector chết), hoặc không có TF còn mới (≤ 5 s, giống `pose`).

## Mục đề xuất cho hợp đồng

### 4.5 `detection` (v1, `episense_bridge` phía robot)

```json
{"v":1,"ts":1765700005.0,"seq":3,"device_id":"robot-01",
 "run_id":"20261218-093000","map_id":"hospital","x":1.234,"y":-0.5,"yaw":1.5708,
 "count":2,"conf_max":0.81,"frames":24,"window_s":5.0,"model":"mosq_y26n_e50_640"}
```

| Trường | Ràng buộc | Ý nghĩa |
|---|---|---|
| `v` | phải bằng 1 | |
| `ts` | số thực, 0..4102444800, lệch ≤ 24 giờ so với server | Giờ thật (UTC) lúc **kết thúc** cửa sổ |
| `seq` | số nguyên ≥ 0 | Tăng dần trong một `run_id`, để phát hiện mất tin |
| `device_id` | chuỗi | Chỉ để đối chiếu; server dùng tên trong topic |
| `run_id`, `map_id` | `[A-Za-z0-9][A-Za-z0-9_-]{0,63}` | Như `pose`. Cùng `run_id` với `pose` của lượt đó |
| `x`, `y`, `yaw` | như `pose` | Vị trí robot (không phải vị trí con muỗi) |
| `count` | số nguyên 0..100 | Số muỗi lớn nhất trong một khung của cửa sổ |
| `conf_max` | 0..1, hoặc `null` khi `count = 0` | Độ tin cậy cao nhất của các phát hiện trong cửa sổ |
| `frames` | số nguyên 1..10000 | Số khung detector đã xử lý trong cửa sổ, dùng để biết độ phủ quan sát |
| `window_s` | số thực, 0 < `window_s` ≤ 600 | Độ dài thật của cửa sổ, tính bằng giây |
| `model` | chuỗi ≤ 64 ký tự, cùng regex với `map_id` | Tên model ONNX, để so sánh kết quả giữa các model |

- Gửi QoS 1, không retain, chung kết nối với `pose` (`client_id = robot-01-ros-pose`).
- Tần suất: một tin mỗi `window_s` giây khi detector đang chạy. Với 5 s là 720 tin/giờ, mỗi tin khoảng 230 byte.
- Mất mạng: dùng chung hàng đợi 3600 tin với `pose`. QoS 1 có thể gửi trùng, nên DB chặn trùng theo `(device_id, ts)`.
- `conf` tối thiểu để tính là một phát hiện do robot quyết định (`mosquito_detector/config/detector.yaml`, hiện là 0.2).

## Việc cần làm phía episense
1. **ACL** (`mosquito/config/acl`):
   ```
   user robot-01-ros
   topic write iot/v1/home/robot-01/pose
   topic write iot/v1/home/robot-01/detection      # thêm

   user ingestor
   topic read iot/v1/+/+/detection                  # thêm vào các dòng read hiện có
   ```
2. **DB** (TimescaleDB): bảng mới, ví dụ `robot_detection` với các cột `time` (từ `ts`), `device_id` (từ topic), `run_id`,
   `map_id`, `seq`, `x`, `y`, `yaw`, `count`, `conf_max` (cho phép NULL), `frames`, `window_s`, `model`. Hypertable theo
   `time`, khóa duy nhất `(device_id, time)` như `robot_pose`. Role `ingestor` được quyền INSERT.
3. **ingestor:** subscribe thêm `iot/v1/+/+/detection` ở QoS 1. Kiểm tra theo bảng trên, tin sai thì ghi `bad message`
   như các loại khác.
4. **Hợp đồng:** thêm mục 4.5. Thêm `detection` vào bảng mục 2 (robot-01-ros → ingestor, QoS 1, không retain), vào bảng
   ACL mục 3 và bảng service mục 5. Sửa nguồn của `pose` (4.3) từ `robot/pose_bridge.py` thành `episense_bridge`.
5. **Test:** thêm một kịch bản kiểu `tools/test-pose.sh` cho `detection`.
6. **Heatmap (gợi ý, mục 5 ROADMAP):** chia map thành ô, mỗi ô tính `sum(count) / số tin` (số muỗi trung bình mỗi
   lần quan sát). Ô có ít tin thì vẽ mờ hoặc ẩn. Có thể lọc theo `run_id`, khoảng thời gian, `model`.

## Câu hỏi cho phía episense
- Có cần hiện **ảnh** của phát hiện không? Đề xuất này **không gửi ảnh**, chỉ gửi số. Muốn có ảnh thì cần kênh khác
  (HTTP upload), không nên đẩy qua MQTT.
- `window_s` 5 s có hợp với độ phân giải heatmap dự định không?
