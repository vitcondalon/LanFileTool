# server.py
# Server chính: nhận kết nối từ Client, quản lý đa client bằng threading

import socket
import threading
import os
from pathlib import Path
from protocol import (
    send_packet, recv_packet,
    CMD_UPLOAD, CMD_DOWNLOAD, CMD_PING, CMD_LIST, CMD_DELETE,
    CMD_MESSAGE, CMD_REGISTER
)

# === Cấu hình ===
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 9000
BUFFER_SIZE = 65536
# Lưu file thẳng vào Downloads luôn
RECEIVED_DIR = Path.home() / "Downloads"

# === Quản lý Client ===
clients = {}              # { client_id: {"socket": sock, "addr": addr, "name": "PC203"} }
clients_lock = threading.Lock()
server_running = False
server_socket = None


def get_client_id(addr):
    return f"{addr[0]}:{addr[1]}"


def handle_client(sock, addr):
    """Xử lý một client trong thread riêng."""
    client_id = get_client_id(addr)
    client_name = client_id  # fallback nếu client chưa gửi tên

    with clients_lock:
        clients[client_id] = {"socket": sock, "addr": addr, "name": client_name}

    log(f"[KẾT NỐI] Client mới: {addr[0]}:{addr[1]}")

    try:
        while True:
            command, filename, data = recv_packet(sock)

            if command == CMD_UPLOAD:
                handle_upload(sock, client_id, filename, data)
            elif command == CMD_DOWNLOAD:
                handle_download(sock, client_id, filename)
            elif command == CMD_PING:
                handle_ping(sock)
            elif command == CMD_LIST:
                handle_list(sock, client_id)
            elif command == CMD_DELETE:
                handle_delete(sock, client_id, filename)
            elif command == CMD_MESSAGE:
                handle_message(sock, client_id, data)
            elif command == CMD_REGISTER:
                client_name = data.decode('utf-8').strip()
                with clients_lock:
                    clients[client_id]["name"] = client_name
                log(f"[ĐĂNG KÝ] Client {client_id} đặt tên: {client_name}")
                send_packet(sock, CMD_MESSAGE, "", f"Đã đăng ký với tên '{client_name}'".encode('utf-8'))
            else:
                log(f"[LỖI] Command không hợp lệ từ {client_id}: {command}")
                send_packet(sock, CMD_MESSAGE, "", f"Unknown command: {command}".encode('utf-8'))

    except ConnectionError:
        log(f"[MẤT KẾT NỐI] Client {client_id} ({client_name})")
    except Exception as e:
        log(f"[LỖI] Client {client_id}: {e}")
    finally:
        with clients_lock:
            clients.pop(client_id, None)
        try:
            sock.close()
        except:
            pass
        log(f"[ĐÃ NGẮT] {client_id} ({client_name})")


def handle_upload(sock, client_id, filename, data):
    """Xử lý Client upload file lên Server."""
    # Đảm bảo thư mục nhận file tồn tại
    RECEIVED_DIR.mkdir(exist_ok=True)

    filepath = RECEIVED_DIR / filename
    try:
        with open(filepath, "wb") as f:
            f.write(data)
        log(f"[NHẬN FILE] Từ {client_id}: {filename} ({len(data)} bytes)")
        send_packet(sock, CMD_MESSAGE, "", f"Đã nhận file '{filename}' thành công!".encode('utf-8'))
    except Exception as e:
        log(f"[LỖI] Lưu file {filename}: {e}")
        send_packet(sock, CMD_MESSAGE, "", f"Lỗi khi lưu file: {e}".encode('utf-8'))


def handle_download(sock, client_id, filename):
    """Xử lý Server gửi file xuống Client."""
    filepath = RECEIVED_DIR / filename
    if not filepath.exists():
        log(f"[LỖI] File {filename} không tồn tại (yêu cầu từ {client_id})")
        send_packet(sock, CMD_MESSAGE, "", f"File '{filename}' không tồn tại trên Server".encode('utf-8'))
        return

    try:
        with open(filepath, "rb") as f:
            data = f.read()
        send_packet(sock, CMD_DOWNLOAD, filename, data)
        log(f"[GỬI FILE] Đến {client_id}: {filename} ({len(data)} bytes)")
    except Exception as e:
        log(f"[LỖI] Đọc file {filename}: {e}")
        send_packet(sock, CMD_MESSAGE, "", f"Lỗi khi đọc file: {e}".encode('utf-8'))


def handle_ping(sock):
    """Trả lời PING."""
    send_packet(sock, CMD_PING, "", b"PONG")


def handle_list(sock, client_id):
    """Gửi danh sách file trong thư mục received_files."""
    RECEIVED_DIR.mkdir(exist_ok=True)
    file_list = "\n".join([f.name for f in sorted(RECEIVED_DIR.iterdir()) if f.is_file()])
    if not file_list:
        file_list = "(không có file nào)"
    send_packet(sock, CMD_LIST, "", file_list.encode('utf-8'))
    log(f"[DANH SÁCH] Đã gửi danh sách file cho {client_id}")


def handle_delete(sock, client_id, filename):
    """Xóa file trên Server."""
    filepath = RECEIVED_DIR / filename
    if filepath.exists():
        try:
            filepath.unlink()
            log(f"[XÓA FILE] {filename} (yêu cầu từ {client_id})")
            send_packet(sock, CMD_MESSAGE, "", f"Đã xóa file '{filename}'".encode('utf-8'))
        except Exception as e:
            send_packet(sock, CMD_MESSAGE, "", f"Lỗi xóa file: {e}".encode('utf-8'))
    else:
        send_packet(sock, CMD_MESSAGE, "", f"File '{filename}' không tồn tại".encode('utf-8'))


def handle_message(sock, client_id, data):
    """Xử lý tin nhắn từ Client."""
    msg = data.decode('utf-8')
    log(f"[TIN NHẮN] Từ {client_id}: {msg}")


def log(message):
    """In log ra console."""
    from datetime import datetime
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}")


def start_server(host=DEFAULT_HOST, port=DEFAULT_PORT):
    """Khởi động Server."""
    global server_running, server_socket

    if server_running:
        log("[LỖI] Server đã chạy rồi!")
        return False

    try:
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((host, port))
        server_socket.listen(10)
        server_socket.settimeout(1.0)  # timeout để có thể kiểm tra server_running
        server_running = True

        log(f"[KHỞI ĐỘNG] Server đang lắng nghe tại {host}:{port}")

        RECEIVED_DIR.mkdir(exist_ok=True)

        while server_running:
            try:
                client_sock, addr = server_socket.accept()
                thread = threading.Thread(
                    target=handle_client,
                    args=(client_sock, addr),
                    daemon=True
                )
                thread.start()
            except socket.timeout:
                continue
            except OSError:
                break

        return True
    except Exception as e:
        log(f"[LỖI] Không thể khởi động Server: {e}")
        return False
    finally:
        server_running = False


def stop_server():
    """Dừng Server."""
    global server_running, server_socket

    server_running = False
    log("[DỪNG] Server đang dừng lại...")

    # Đóng tất cả kết nối client
    with clients_lock:
        for client_id, client_info in list(clients.items()):
            try:
                client_info["socket"].close()
            except:
                pass
        clients.clear()

    # Đóng server socket
    if server_socket:
        try:
            server_socket.close()
        except:
            pass
        server_socket = None

    log("[DỪNG] Server đã dừng hoàn toàn")


def get_clients_list():
    """Trả về danh sách client hiện tại."""
    with clients_lock:
        return [
            {"id": cid, "name": info["name"], "addr": info["addr"]}
            for cid, info in clients.items()
        ]


def get_received_files():
    """Trả về danh sách file đã nhận."""
    RECEIVED_DIR.mkdir(exist_ok=True)
    return [f.name for f in sorted(RECEIVED_DIR.iterdir()) if f.is_file()]


if __name__ == "__main__":
    print("=== LAN File Tool - Server ===")
    print(f"Host mặc định: {DEFAULT_HOST}")
    print(f"Port mặc định: {DEFAULT_PORT}")
    print("Nhấn Ctrl+C để dừng Server\n")

    try:
        start_server()
    except KeyboardInterrupt:
        print("\nĐang dừng Server...")
    finally:
        stop_server()
