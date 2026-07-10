# LanFileTool - Hệ thống Quản lý File Phòng Máy qua LAN/Wi-Fi

## 📋 Tổng quan

LanFileTool là hệ thống gồm 2 thành phần giao tiếp qua **TCP Socket 2 chiều**:

- **Server** - Chạy trên laptop giáo viên/quản lý
- **Client** - Chạy trên các máy trong phòng

Hỗ trợ gửi/nhận file qua lại với nhau qua Wi-Fi/LAN.

## 🚀 Tính năng

- ✅ Upload file từ Client lên Server
- ✅ Download file từ Server về Client
- ✅ Gửi file từ Server đến Client cụ thể (đa client)
- ✅ Xem danh sách file trên Server
- ✅ Xóa file trên Server
- ✅ Ping kiểm tra kết nối
- ✅ Gửi tin nhắn text
- ✅ GUI trực quan (tkinter)
- ✅ Hỗ trợ đa client (dùng threading)
- ✅ Tự động đăng ký tên máy khi kết nối

## 📁 Cấu trúc thư mục

```
LanFileTool/
├── protocol.py          # 4 hàm lõi giao tiếp mạng (dùng chung)
├── server.py            # Logic Server (console)
├── client.py            # Logic Client (console)
├── server_gui.py         # GUI cho Server
├── client_gui.py         # GUI cho Client
├── config.json           # Cấu hình
├── received_files/       # Server lưu file nhận được
├── downloaded_files/     # Client lưu file tải về
├── requirements.txt
└── README.md
```

## 🔧 Cài đặt

### Yêu cầu
- Python 3.10+
- Chỉ dùng thư viện chuẩn của Python (không cần cài thêm)

### Build .exe (tùy chọn)
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "LanFileServer" server_gui.py
pyinstaller --onefile --windowed --name "LanFileClient" client_gui.py
```

## 🎮 Cách sử dụng

### 1. Chạy Server
```bash
# GUI
python server_gui.py

# Hoặc Console
python server.py
```

### 2. Chạy Client
```bash
# GUI
python client_gui.py

# Hoặc Console
python client.py
```

### 3. Kết nối
- Server: Nhấn "▶ Start Server" (mặc định port 9000)
- Client: Nhập IP Server + Port → "🔗 Kết nối"

## 📡 Protocol

Packet format:
```
┌──────────────┬──────────────┬───────────────┬───────────────┬─────────────┐
│ Command (10) │ NameLen (4)  │ FileName (N)  │ FileSize (8)  │ Data (...)  │
└──────────────┴──────────────┴───────────────┴───────────────┴─────────────┘
```

### Các Command
| Command    | Ý nghĩa                        |
|------------|---------------------------------|
| `UPLOAD`   | Client gửi file lên Server      |
| `DOWNLOAD` | Server gửi file xuống Client    |
| `PING`     | Kiểm tra kết nối                |
| `LIST`     | Yêu cầu danh sách file          |
| `DELETE`   | Yêu cầu xóa file               |
| `MESSAGE`  | Gửi tin nhắn text               |
| `REGISTER` | Client đăng ký tên máy          |

## 🛠 Yêu cầu hệ thống

- Hệ điều hành: Windows 10/11 (đã test), Linux, macOS
- Python: 3.10+
- Kết nối: Wi-Fi/LAN (TCP/IP)

## 📝 Ghi chú

- File .exe build bằng PyInstaller có thể bị Windows Defender cảnh báo
- Nên tắt firewall hoặc cho phép app qua firewall khi chạy lần đầu
