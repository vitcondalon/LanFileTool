# client.py
# Client: kết nối tới Server, upload/download file, gửi lệnh
# Có Listener thread để nhận file do Server chủ động gửi

import socket
import os
import platform
import threading
from pathlib import Path
from protocol import (
    send_packet, recv_packet,
    CMD_UPLOAD, CMD_DOWNLOAD, CMD_PING, CMD_LIST, CMD_DELETE,
    CMD_MESSAGE, CMD_REGISTER
)

# === Cấu hình ===
DOWNLOADED_DIR = Path.home() / "Downloads"

# === State ===
connected = False
client_socket = None
listener_running = False
listener_thread = None

# === Cơ chế chờ phản hồi (response queue) ===
_resp_queue = []
_resp_lock = threading.Lock()
_resp_event = threading.Event()

# === File do Server chủ động gửi xuống ===
_push_files = []
_push_lock = threading.Lock()

# === Callback cho GUI ===
on_file_received = None   # callback(filename)


def log(message):
    """In log ra console."""
    from datetime import datetime
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}")


# ============================================================
#  LISTENER – lắng nghe liên tục từ Server
# ============================================================

def _listener_loop(sock):
    """Thread chạy nền: nhận mọi gói tin từ Server."""
    global listener_running

    while listener_running and connected:
        try:
            command, filename, data = recv_packet(sock)

            if command == CMD_DOWNLOAD:
                # Server chủ động gửi file xuống -> auto lưu
                DOWNLOADED_DIR.mkdir(exist_ok=True)
                filepath = DOWNLOADED_DIR / filename
                with open(filepath, "wb") as f:
                    f.write(data)
                log(f"[NHẬN FILE] Server gửi '{filename}' ({len(data)} bytes) -> {filepath}")

                # Thêm vào danh sách file mới nhận
                with _push_lock:
                    _push_files.append(filename)

                # Gọi callback để GUI cập nhật
                if on_file_received:
                    on_file_received(filename)

            # Mọi gói tin đều được bỏ vào queue phản hồi
            with _resp_lock:
                _resp_queue.append((command, filename, data))
            _resp_event.set()

        except (ConnectionError, OSError, EOFError):
            break
        except Exception as e:
            log(f"[LISTENER LỖI] {e}")
            break

    listener_running = False
    log("[LISTENER] Đã dừng")


def _wait_response(timeout=30):
    """Chờ lấy phản hồi từ queue."""
    with _resp_lock:
        if _resp_queue:
            return _resp_queue.pop(0)

    _resp_event.wait(timeout=timeout)
    _resp_event.clear()

    with _resp_lock:
        if _resp_queue:
            return _resp_queue.pop(0)

    return (CMD_MESSAGE, "", "Hết thời gian chờ Server".encode('utf-8'))


# ============================================================
#  API CHÍNH
# ============================================================

def connect_to_server(host, port):
    """Kết nối tới Server và khởi động listener."""
    global connected, client_socket, listener_running, listener_thread

    if connected:
        log("[LỖI] Đã kết nối rồi!")
        return False

    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.settimeout(10.0)
        client_socket.connect((host, int(port)))
        client_socket.settimeout(None)
        connected = True

        log(f"[KẾT NỐI] Đã kết nối tới {host}:{port}")

        # Khởi động listener thread
        listener_running = True
        listener_thread = threading.Thread(
            target=_listener_loop, args=(client_socket,), daemon=True
        )
        listener_thread.start()

        # Đăng ký tên máy
        hostname = platform.node()
        send_packet(client_socket, CMD_REGISTER, "", hostname.encode('utf-8'))

        # Nhận phản hồi đăng ký
        command, filename, data = _wait_response(10)
        if command == CMD_MESSAGE:
            log(f"[SERVER] {data.decode('utf-8')}")

        return True

    except Exception as e:
        log(f"[LỖI] Không thể kết nối: {e}")
        connected = False
        client_socket = None
        return False


def disconnect():
    """Ngắt kết nối khỏi Server."""
    global connected, client_socket, listener_running

    if not connected:
        return

    listener_running = False

    try:
        client_socket.close()
    except:
        pass
    finally:
        connected = False
        client_socket = None
        log("[NGẮT] Đã ngắt kết nối")


def upload_file(filepath):
    """Upload một file lên Server."""
    if not connected:
        return False, "Chưa kết nối tới Server!"

    filepath = Path(filepath)
    if not filepath.exists():
        return False, "File không tồn tại!"

    try:
        with open(filepath, "rb") as f:
            data = f.read()

        send_packet(client_socket, CMD_UPLOAD, filepath.name, data)
        log(f"[UPLOAD] Đã gửi '{filepath.name}' ({len(data)} bytes)")

        command, filename, rd = _wait_response()
        if command == CMD_MESSAGE:
            msg = rd.decode('utf-8')
            log(f"[SERVER] {msg}")
            return True, msg

        return True, "File đã gửi"

    except Exception as e:
        return False, f"Upload thất bại: {e}"


def download_file(filename):
    """Yêu cầu Server gửi file (Server chủ động gửi xuống)."""
    if not connected:
        return False, "Chưa kết nối!"

    try:
        send_packet(client_socket, CMD_DOWNLOAD, filename, b"")
        log(f"[DOWNLOAD] Yêu cầu file '{filename}'")

        command, recv_filename, data = _wait_response(30)

        if command == CMD_MESSAGE:
            msg = data.decode('utf-8')
            return False, msg

        if command == CMD_DOWNLOAD:
            DOWNLOADED_DIR.mkdir(exist_ok=True)
            filepath = DOWNLOADED_DIR / recv_filename
            with open(filepath, "wb") as f:
                f.write(data)
            log(f"[NHẬN FILE] Đã tải '{recv_filename}' ({len(data)} bytes)")
            return True, f"Đã tải '{recv_filename}' thành công!"

        return False, f"Phản hồi lạ: {command}"

    except Exception as e:
        return False, f"Download thất bại: {e}"


def ping_server():
    """Kiểm tra kết nối với Server."""
    if not connected:
        return False, "Chưa kết nối!"

    try:
        send_packet(client_socket, CMD_PING, "", b"")
        command, filename, data = _wait_response(10)
        if command == CMD_PING and data == b"PONG":
            return True, "PONG - Kết nối tốt!"
        return True, f"Phản hồi: {command}"
    except Exception as e:
        return False, f"Lỗi PING: {e}"


def list_server_files():
    """Lấy danh sách file trên Server."""
    if not connected:
        return False, "Chưa kết nối!"

    try:
        send_packet(client_socket, CMD_LIST, "", b"")
        command, filename, data = _wait_response(10)
        if command == CMD_LIST:
            return True, data.decode('utf-8')
        return False, f"Phản hồi: {command}"
    except Exception as e:
        return False, f"Lỗi: {e}"


def delete_server_file(filename):
    """Yêu cầu Server xóa file."""
    if not connected:
        return False, "Chưa kết nối!"

    try:
        send_packet(client_socket, CMD_DELETE, filename, b"")
        command, fn, data = _wait_response(10)
        if command == CMD_MESSAGE:
            return True, data.decode('utf-8')
        return False, f"Phản hồi: {command}"
    except Exception as e:
        return False, f"Lỗi xóa: {e}"


def send_message(message):
    """Gửi tin nhắn text tới Server."""
    if not connected:
        return False, "Chưa kết nối!"

    try:
        send_packet(client_socket, CMD_MESSAGE, "", message.encode('utf-8'))
        log(f"[GỬI] Tin nhắn: {message}")
        return True, "Tin nhắn đã gửi"
    except Exception as e:
        return False, f"Lỗi gửi: {e}"


def get_downloaded_files():
    """Trả về danh sách file đã tải trong Downloads."""
    DOWNLOADED_DIR.mkdir(exist_ok=True)
    return sorted([f.name for f in DOWNLOADED_DIR.iterdir() if f.is_file()])


def pop_push_files():
    """Lấy danh sách file vừa được Server đẩy xuống."""
    with _push_lock:
        files = list(_push_files)
        _push_files.clear()
    return files


# ============================================================
#  CHẠY CLI
# ============================================================

if __name__ == "__main__":
    print("=== LAN File Tool - Client ===")
    host = input("Nhập IP Server: ").strip() or "127.0.0.1"
    port = input("Nhập Port: ").strip() or "9000"

    if connect_to_server(host, port):
        print("\nKết nối thành công! Các lệnh:")
        print("  /upload <path>  - Upload file")
        print("  /download <tên> - Download file")
        print("  /list           - Xem danh sách file trên Server")
        print("  /ping           - Kiểm tra kết nối")
        print("  /delete <tên>   - Xóa file trên Server")
        print("  /msg <nội dung> - Gửi tin nhắn")
        print("  /quit           - Thoát\n")

        try:
            while True:
                cmd = input(">>> ").strip()
                if not cmd:
                    continue
                if cmd == "/quit":
                    break
                elif cmd.startswith("/upload "):
                    path = cmd[8:].strip().strip('"').strip("'")
                    success, msg = upload_file(path)
                    print(f"  -> {msg}")
                elif cmd.startswith("/download "):
                    fname = cmd[10:].strip()
                    success, msg = download_file(fname)
                    print(f"  -> {msg}")
                elif cmd == "/list":
                    success, msg = list_server_files()
                    if success:
                        print(f"  -> Danh sach file tren Server:\n{msg}")
                    else:
                        print(f"  -> {msg}")
                elif cmd == "/ping":
                    success, msg = ping_server()
                    print(f"  -> {msg}")
                elif cmd.startswith("/delete "):
                    fname = cmd[8:].strip()
                    success, msg = delete_server_file(fname)
                    print(f"  -> {msg}")
                elif cmd.startswith("/msg "):
                    text = cmd[5:].strip()
                    success, msg = send_message(text)
                    print(f"  -> {msg}")
                else:
                    print("  -> Lenh khong hop le!")
        except KeyboardInterrupt:
            print("\nThoat...")
        finally:
            disconnect()
    else:
        print("Ket noi that bai!")
