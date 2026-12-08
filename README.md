<div align="center">
  <img src="app/assets/logo_master.png" width="96" height="96" alt="Soundcore PC Logo" />
  <h1>Soundcore PC</h1>
  <p><strong>Giao diện Windows chuẩn app di động cho tai nghe Anker Soundcore (R60i NC, R50i NC và 40+ dòng khác)</strong></p>
  <p><em>An unofficial, mobile-inspired Windows desktop companion UI for Anker Soundcore earbuds &amp; headphones, powered by <a href="https://github.com/Oppzippy/OpenSCQ30">OpenSCQ30</a>.</em></p>
  <p>
    <a href="https://github.com/dao-phu-cuong/soundcore-pc-ui/releases/download/v2.0.0/SoundcorePC.exe"><strong>⬇ Tải nhanh SoundcorePC.exe (v2.0.0 - 21.3 MB)</strong></a>
    &nbsp;•&nbsp;
    <a href="https://dao-phu-cuong.github.io"><strong>🚀 Kho toàn bộ App Free (dao-phu-cuong.github.io)</strong></a>
  </p>
</div>

> **Tuyên bố miễn trừ trách nhiệm / Disclaimer:**  
> Đây là ứng dụng mã nguồn mở **không chính thức (Unofficial)** do cộng đồng phát triển, **không liên kết, không được tài trợ hay đại diện cho Anker Innovations / Soundcore**. Lõi giao tiếp Bluetooth được xây dựng trên nền tảng mã nguồn mở [Oppzippy/OpenSCQ30](https://github.com/Oppzippy/OpenSCQ30) (giấy phép **GPL-3.0**).

---

## ✨ Tính năng nổi bật

- **Giao diện trực quan chuẩn app Soundcore trên điện thoại (100% tiếng Việt):**
  - Nền OLED đen thuần `#000000`, thẻ bo tròn mượt, hiển thị **pin từng bên L / R và hộp sạc**.
  - **Âm thanh xung quanh:** 3 nút tròn **Chống ồn / Bình thường / Xuyên âm**, chỉnh mức chống ồn thủ công **Lv(1–5)** / **Thích ứng** / **Đa bối cảnh** (*Giao thông · Ngoài trời · Trong nhà*), **ANC thích ứng thời gian thực**, **Giảm tiếng gió**, **Xuyên âm giọng nói**.
  - **Hiệu ứng âm thanh & EQ:** **Âm thanh không gian 3D** (*Nhạc / Phim / Chơi game*), đủ **22 Preset Soundcore**, và **Bộ cân bằng EQ 8 dải tần** kéo thả trực tiếp + lưu hồ sơ EQ cá nhân.
  - **Điều khiển cảm ứng:** Tùy chỉnh **Nhấn 1 / 2 / 3 lần & Nhấn giữ** riêng cho **Tai trái / Tai phải**.
  - **Cài đặt chuyên sâu:** Kết nối kép (*Dual Connections*), **LDAC**, Giới hạn âm lượng an toàn (dB), Tự động tắt nguồn, Âm báo chạm, Lời nhắc pin yếu.
- **Tối ưu trải nghiệm phần mềm Windows (PC Native):**
  - **Phím tắt toàn cục:** `Ctrl + Alt + A` đổi nhanh vòng **Chống ồn ↔ Xuyên âm ↔ Bình thường** (kèm thông báo ngay cả khi đang chơi game/họp toàn màn hình); `Ctrl + Alt + S` bật/ẩn nhanh cửa sổ.
  - **Khay hệ thống (System Tray) thông minh:** Bấm `X` tự thu gọn xuống khay hệ thống; di chuột xem **% pin & chế độ hiện tại**; chuột phải đổi nhanh chế độ hoặc bật **Chế độ nhanh 1 chạm**.
  - **Ghim cửa sổ nổi trên cùng (Always on Top)**, tự nhớ vị trí cửa sổ, điều hướng bằng `Esc` / `Alt + ←` / nút hông chuột, **lăn con lăn chuột** trực tiếp trên thanh trượt EQ/ANC, và tùy chọn **Tự khởi động cùng Windows**.
  - **Tự nhận diện 40+ dòng Anker Soundcore** qua Win32 Bluetooth API (`bthprops.cpl`) siêu nhanh (~100 ms): `R60i NC`, `R50i NC / P30i`, `R50i / P20i / P25i`, `P31i`, `P40i`, `Liberty 3/4/4 NC/4 Pro/5`, `Space One / One Pro / Q45 / A40`, `Life Q30 / Q35 / P3`, `Q20i`, `Sport X20`, `Sleep A30`, `AeroClip`, `Motion+`...

---

## 📸 Giao diện thực tế

| Thiết bị của tôi | Màn hình chính & Chống ồn | Hiệu ứng âm thanh & EQ | Điều khiển cảm ứng |
| :---: | :---: | :---: | :---: |
| <img src="docs/screenshots/devices.png" width="200" alt="Thiết bị của tôi"/> | <img src="docs/screenshots/home.png" width="200" alt="Màn hình chính R60i NC"/> | <img src="docs/screenshots/eq_preset.png" width="200" alt="Hiệu ứng âm thanh và EQ"/> | <img src="docs/screenshots/controls.png" width="200" alt="Điều khiển cảm ứng"/> |

---

## 🚀 Tải về & Sử dụng ngay (Không cần cài Python)

1. Vào mục **[Releases](../../releases)** bên phải và tải file **`SoundcorePC.exe`** (~21 MB).
2. Kết nối tai nghe Soundcore với Windows qua Bluetooth.
3. Mở thẳng **`SoundcorePC.exe`** và sử dụng.  
   *(Lần mở đầu trên Windows, nếu SmartScreen hiện cảnh báo do file không có chữ ký số thương mại, bấm **More info** → **Run anyway**).*

> **Mẹo nếu kết nối bị báo bận / không phản hồi:**  
> Mỗi tai nghe Soundcore chỉ cho phép **1 ứng dụng giữ kênh điều khiển Bluetooth (RFCOMM)** cùng lúc. Hãy vuốt tắt app **soundcore** trên điện thoại (nếu đang bật Kết nối kép) và đóng `OpenSCQ30` bản gốc trước khi bấm **Kết nối lại**.

---

## 🛠️ Chạy hoặc tự đóng gói `.exe` từ mã nguồn

**Yêu cầu:** Windows 10/11 (có sẵn Edge WebView2), Python 3.11+.

```powershell
# 1. Cài thư viện Python
pip install -r requirements.txt

# 2. Tải lõi openscq30-cli.exe chính thức từ Oppzippy/OpenSCQ30
python scripts/download_cli.py

# 3. Chạy ứng dụng trực tiếp
python main.py

# 4. Chạy kiểm thử đơn vị
python -m unittest discover -s tests -v

# 5. Đóng gói thành 1 file SoundcorePC.exe duy nhất (xuất ra dist\SoundcorePC.exe)
python -m PyInstaller --noconfirm SoundcorePC.spec
```

---

## 🙏 Ghi nguồn & Giấy phép

- Lõi giao tiếp Bluetooth Soundcore: **[Oppzippy/OpenSCQ30](https://github.com/Oppzippy/OpenSCQ30)** (GNU GPL v3.0).
- Phát hành dưới giấy phép **[GNU General Public License v3.0](LICENSE)**.
