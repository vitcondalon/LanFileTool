# protocol.py
# 4 hàm lõi dùng chung cho cả Server và Client
# Mọi giao tiếp trong hệ thống đều đi qua 4 hàm này

import struct

# === Hằng số Command ===
CMD_UPLOAD = "UPLOAD"
CMD_DOWNLOAD = "DOWNLOAD"
CMD_PING = "PING"
CMD_LIST = "LIST"
CMD_DELETE = "DELETE"
CMD_MESSAGE = "MESSAGE"
CMD_REGISTER = "REGISTER"

# Kích thước các field trong packet
CMD_SIZE = 10       # bytes
NAME_LEN_SIZE = 4   # bytes
FILE_SIZE_SIZE = 8  # bytes

COMMANDS = {
    CMD_UPLOAD: "Client gửi file lên Server",
    CMD_DOWNLOAD: "Server gửi file xuống Client",
    CMD_PING: "Kiểm tra kết nối còn sống không",
    CMD_LIST: "Yêu cầu danh sách file trên máy kia",
    CMD_DELETE: "Yêu cầu xóa file",
    CMD_MESSAGE: "Gửi tin nhắn text ngắn (không kèm file)",
    CMD_REGISTER: "Client đăng ký tên máy với Server",
}


def recv_exact(sock, size):
    """
    Nhận chính xác `size` byte từ socket.
    Dùng vòng lặp để đảm bảo nhận đủ dữ liệu ngay cả khi
    socket.recv() trả về từng phần nhỏ.
    """
    buf = b""
    while len(buf) < size:
        chunk = sock.recv(size - len(buf))
        if not chunk:
            raise ConnectionError("Mất kết nối khi đang nhận dữ liệu")
        buf += chunk
    return buf


def send_packet(sock, command, filename="", data=b""):
    """
    Gửi một packet theo đúng protocol:
    ┌──────────────┬──────────────┬───────────────┬───────────────┬─────────────┐
    │ Command (10) │ NameLen (4)  │ FileName (N)  │ FileSize (8)  │ Data (...)  │
    └──────────────┴──────────────┴───────────────┴───────────────┴─────────────┘
    """
    # Command: 10 bytes, pad bằng space bên phải
    cmd_bytes = command.ljust(CMD_SIZE)[:CMD_SIZE].encode('utf-8')

    # FileName: encode utf-8, gửi kèm độ dài
    name_bytes = filename.encode('utf-8') if filename else b""
    name_len = struct.pack('>I', len(name_bytes))

    # FileSize: 8 byte unsigned long long (hỗ trợ file lớn)
    file_size = struct.pack('>Q', len(data))

    # Gửi toàn bộ packet
    sock.sendall(cmd_bytes + name_len + name_bytes + file_size + data)


def recv_packet(sock):
    """
    Nhận một packet từ socket.
    Trả về tuple (command, filename, data)
    """
    # Đọc 10 byte Command
    command = recv_exact(sock, CMD_SIZE).decode('utf-8').strip()

    # Đọc 4 byte NameLen
    name_len = struct.unpack('>I', recv_exact(sock, NAME_LEN_SIZE))[0]

    # Đọc FileName
    filename = ""
    if name_len > 0:
        filename = recv_exact(sock, name_len).decode('utf-8')

    # Đọc 8 byte FileSize
    file_size = struct.unpack('>Q', recv_exact(sock, FILE_SIZE_SIZE))[0]

    # Đọc Data
    data = b""
    if file_size > 0:
        data = recv_exact(sock, file_size)

    return command, filename, data
