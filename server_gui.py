# server_gui.py
# GUI cho Server (tkinter)

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import os
from pathlib import Path

# Import từ project
from server import (
    start_server, stop_server, get_clients_list, get_received_files,
    send_packet, clients, clients_lock, RECEIVED_DIR, CMD_DOWNLOAD
)


class ServerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("LAN File Tool - Server")
        self.root.geometry("800x600")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Biến trạng thái
        self.server_thread = None
        self.running = False

        # Tạo các tab
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Tab chính
        self.main_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.main_frame, text="Điều khiển")

        # Tab file
        self.files_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.files_frame, text="File đã nhận")

        # Tab client
        self.clients_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.clients_frame, text="Client")

        # === TAB ĐIỀU KHIỂN ===
        self.setup_main_tab()

        # === TAB FILE ĐÃ NHẬN ===
        self.setup_files_tab()

        # === TAB CLIENT ===
        self.setup_clients_tab()

        # Auto-refresh
        self.refresh_timer()

    def setup_main_tab(self):
        """Thiết lập tab điều khiển chính."""
        # Frame cấu hình
        config_frame = ttk.LabelFrame(self.main_frame, text="Cấu hình Server", padding=10)
        config_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(config_frame, text="Host:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.host_var = tk.StringVar(value="0.0.0.0")
        ttk.Entry(config_frame, textvariable=self.host_var, width=20).grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)

        ttk.Label(config_frame, text="Port:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.port_var = tk.StringVar(value="9000")
        ttk.Entry(config_frame, textvariable=self.port_var, width=20).grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)

        # Nút Start/Stop
        btn_frame = ttk.Frame(config_frame)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=5)

        self.start_btn = ttk.Button(btn_frame, text="▶ Start Server", command=self.toggle_server)
        self.start_btn.pack(side=tk.LEFT, padx=5)

        # Frame log
        log_frame = ttk.LabelFrame(self.main_frame, text="Log hoạt động", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=15, font=("Consolas", 9),
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="white"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # Ghi đè hàm log của server
        self.redirect_server_log()

    def setup_files_tab(self):
        """Thiết lập tab file đã nhận."""
        # Frame danh sách file
        list_frame = ttk.Frame(self.files_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        ttk.Label(list_frame, text="Danh sách file đã nhận:", font=("Arial", 10, "bold")).pack(anchor=tk.W)

        self.files_listbox = tk.Listbox(list_frame, font=("Consolas", 10))
        self.files_listbox.pack(fill=tk.BOTH, expand=True, pady=5)

        # Frame nút chức năng
        btn_frame = ttk.Frame(self.files_frame)
        btn_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(btn_frame, text="Chọn Client để gửi:").pack(side=tk.LEFT, padx=5)
        self.send_client_var = tk.StringVar()
        self.send_client_combo = ttk.Combobox(btn_frame, textvariable=self.send_client_var, width=25, state="readonly")
        self.send_client_combo.pack(side=tk.LEFT, padx=5)

        self.send_btn = ttk.Button(btn_frame, text="📤 Gửi file đến Client", command=self.send_file_to_client)
        self.send_btn.pack(side=tk.LEFT, padx=5)

        self.refresh_files_btn = ttk.Button(btn_frame, text="🔄 Làm mới", command=self.refresh_files_list)
        self.refresh_files_btn.pack(side=tk.LEFT, padx=5)

    def setup_clients_tab(self):
        """Thiết lập tab danh sách client."""
        cl_frame = ttk.Frame(self.clients_frame)
        cl_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        ttk.Label(cl_frame, text="Danh sách Client đang kết nối:", font=("Arial", 10, "bold")).pack(anchor=tk.W)

        # Treeview
        columns = ("id", "name", "address", "port")
        self.client_tree = ttk.Treeview(cl_frame, columns=columns, show="headings", height=10)
        self.client_tree.heading("id", text="ID")
        self.client_tree.heading("name", text="Tên máy")
        self.client_tree.heading("address", text="Địa chỉ IP")
        self.client_tree.heading("port", text="Port")

        self.client_tree.column("id", width=120)
        self.client_tree.column("name", width=100)
        self.client_tree.column("address", width=120)
        self.client_tree.column("port", width=80)

        self.client_tree.pack(fill=tk.BOTH, expand=True, pady=5)

        scrollbar = ttk.Scrollbar(cl_frame, orient=tk.VERTICAL, command=self.client_tree.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.client_tree.configure(yscrollcommand=scrollbar.set)

        self.refresh_clients_btn = ttk.Button(cl_frame, text="🔄 Làm mới", command=self.refresh_clients_list)
        self.refresh_clients_btn.pack(pady=5)

    def redirect_server_log(self):
        """Chuyển hướng log của server vào GUI."""
        from server import log as server_log
        original_log = server_log

        def gui_log(message):
            original_log(message)
            self.root.after(0, lambda: self._append_log(message + "\n"))

        import server
        server.log = gui_log

    def _append_log(self, message):
        """Thêm dòng log vào text widget."""
        self.log_text.insert(tk.END, message)
        self.log_text.see(tk.END)

    def toggle_server(self):
        """Bật/tắt Server."""
        if self.running:
            self.stop_server()
        else:
            self.start_server()

    def start_server(self):
        """Khởi động Server trong thread riêng."""
        host = self.host_var.get().strip()
        port = self.port_var.get().strip()

        if not port.isdigit():
            messagebox.showerror("Lỗi", "Port phải là số!")
            return

        port = int(port)

        def run():
            success = start_server(host, port)
            if success:
                self.root.after(0, self._on_server_started)

        self.server_thread = threading.Thread(target=run, daemon=True)
        self.server_thread.start()

    def _on_server_started(self):
        """Callback khi Server khởi động thành công."""
        self.running = True
        self.start_btn.configure(text="⏹ Stop Server")
        self.host_var.set("0.0.0.0")
        self.port_var.set(str(int(self.port_var.get())))

    def stop_server(self):
        """Dừng Server."""
        stop_server()
        self.running = False
        self.start_btn.configure(text="▶ Start Server")
        self._append_log("[GUI] Server đã dừng\n")

    def refresh_files_list(self):
        """Làm mới danh sách file."""
        self.files_listbox.delete(0, tk.END)
        try:
            files = get_received_files()
            for f in files:
                filepath = RECEIVED_DIR / f
                size = filepath.stat().st_size if filepath.exists() else 0
                size_str = self._format_size(size)
                self.files_listbox.insert(tk.END, f"  {f}  ({size_str})")
        except:
            pass

        # Cập nhật danh sách client
        self.refresh_client_combo()

    def refresh_client_combo(self):
        """Cập nhật combobox chọn client."""
        clients_list = get_clients_list()
        client_names = [
            f"{c['name']} ({c['addr'][0]}:{c['addr'][1]})"
            for c in clients_list
        ]
        self.send_client_combo['values'] = client_names
        if client_names:
            self.send_client_combo.current(0)

    def refresh_clients_list(self):
        """Làm mới danh sách client trong tab Client."""
        for item in self.client_tree.get_children():
            self.client_tree.delete(item)

        clients_list = get_clients_list()
        for c in clients_list:
            self.client_tree.insert("", tk.END, values=(
                c["id"], c["name"], c["addr"][0], c["addr"][1]
            ))

    def send_file_to_client(self):
        """Gửi file đã chọn đến client đã chọn."""
        selection = self.files_listbox.curselection()
        if not selection:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn file để gửi!")
            return

        client_sel = self.send_client_var.get()
        if not client_sel:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn Client để gửi!")
            return

        # Lấy tên file từ listbox
        file_text = self.files_listbox.get(selection[0]).strip()
        filename = file_text.split("  (")[0].strip()

        # Lấy client socket
        clients_list = get_clients_list()
        selected_client = None
        for c in clients_list:
            display = f"{c['name']} ({c['addr'][0]}:{c['addr'][1]})"
            if display == client_sel:
                selected_client = c
                break

        if not selected_client:
            messagebox.showerror("Lỗi", "Không tìm thấy client đã chọn!")
            return

        # Gửi file trong thread riêng
        def send_thread():
            try:
                client_id = selected_client["id"]
                with clients_lock:
                    if client_id not in clients:
                        self.root.after(0, lambda: messagebox.showerror("Lỗi", "Client đã ngắt kết nối!"))
                        return
                    sock = clients[client_id]["socket"]

                filepath = RECEIVED_DIR / filename
                if not filepath.exists():
                    self.root.after(0, lambda: messagebox.showerror("Lỗi", "File không tồn tại!"))
                    return

                with open(filepath, "rb") as f:
                    data = f.read()

                send_packet(sock, CMD_DOWNLOAD, filename, data)
                self.root.after(0, lambda: self._append_log(
                    f"[GUI] Đã gửi file '{filename}' đến {selected_client['name']}\n"
                ))
                self.root.after(0, lambda: messagebox.showinfo(
                    "Thành công", f"Đã gửi '{filename}' đến {selected_client['name']}"
                ))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Lỗi", str(e)))

        threading.Thread(target=send_thread, daemon=True).start()

    def refresh_timer(self):
        """Tự động làm mới mỗi 3 giây."""
        if self.running:
            self.refresh_files_list()
            self.refresh_clients_list()
        self.root.after(3000, self.refresh_timer)

    def _format_size(self, size):
        """Format kích thước file."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def on_close(self):
        """Xử lý khi đóng cửa sổ."""
        if self.running:
            if messagebox.askyesno("Xác nhận", "Server đang chạy. Bạn có muốn dừng Server và thoát?"):
                stop_server()
                self.root.destroy()
        else:
            self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ServerGUI(root)
    root.mainloop()
