# client_gui.py
# GUI cho Client (tkinter) - GỘP TAB Download + File đã tải

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
from pathlib import Path

# Import từ project
from client import (
    connect_to_server, disconnect, upload_file, download_file,
    ping_server, list_server_files, delete_server_file, send_message,
    get_downloaded_files, pop_push_files, log as client_log,
    on_file_received, DOWNLOADED_DIR
)


class ClientGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("LAN File Tool - Client")
        self.root.geometry("800x600")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Biến trạng thái
        self.connected = False

        # === Gán callback cho file từ Server đẩy xuống ===
        import client
        client.on_file_received = self._on_push_file

        # === TAB ===
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Tab kết nối
        self.conn_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.conn_frame, text="Kết nối")

        # Tab Upload
        self.upload_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.upload_frame, text="Upload")

        # Tab File (gộp Download + File đã tải)
        self.file_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.file_frame, text="File")

        # Thiết lập các tab
        self.setup_conn_tab()
        self.setup_upload_tab()
        self.setup_file_tab()

        # Chuyển hướng log
        self.redirect_client_log()

        # Timer refresh
        self.refresh_timer()

    # ================================================================
    #  TAB KẾT NỐI
    # ================================================================

    def setup_conn_tab(self):
        """Thiết lập tab kết nối."""
        conn_config = ttk.LabelFrame(self.conn_frame, text="Kết nối Server", padding=10)
        conn_config.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(conn_config, text="IP Server:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.ip_var = tk.StringVar(value="127.0.0.1")
        ttk.Entry(conn_config, textvariable=self.ip_var, width=25).grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)

        ttk.Label(conn_config, text="Port:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.port_var = tk.StringVar(value="9000")
        ttk.Entry(conn_config, textvariable=self.port_var, width=25).grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)

        btn_frame = ttk.Frame(conn_config)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=5)

        self.connect_btn = ttk.Button(btn_frame, text="🔗 Kết nối", command=self.toggle_connection)
        self.connect_btn.pack(side=tk.LEFT, padx=5)

        ttk.Button(btn_frame, text="🏓 PING", command=self.do_ping).pack(side=tk.LEFT, padx=5)

        # Frame tin nhắn
        msg_frame = ttk.LabelFrame(self.conn_frame, text="Gửi tin nhắn", padding=10)
        msg_frame.pack(fill=tk.X, padx=10, pady=5)

        self.msg_var = tk.StringVar()
        ttk.Entry(msg_frame, textvariable=self.msg_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Button(msg_frame, text="Gửi", command=self.do_send_message).pack(side=tk.LEFT, padx=5)

        # Frame log
        log_frame = ttk.LabelFrame(self.conn_frame, text="Log hoạt động", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=12, font=("Consolas", 9),
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="white"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

    # ================================================================
    #  TAB UPLOAD
    # ================================================================

    def setup_upload_tab(self):
        """Thiết lập tab Upload."""
        select_frame = ttk.LabelFrame(self.upload_frame, text="Chọn file để Upload lên Server", padding=10)
        select_frame.pack(fill=tk.X, padx=10, pady=5)

        self.upload_path_var = tk.StringVar()
        ttk.Entry(select_frame, textvariable=self.upload_path_var, width=60).pack(side=tk.LEFT, padx=5)
        ttk.Button(select_frame, text="📂 Chọn file", command=self.browse_upload_file).pack(side=tk.LEFT, padx=5)
        ttk.Button(select_frame, text="📤 Upload", command=self.do_upload).pack(side=tk.LEFT, padx=5)

        result_frame = ttk.LabelFrame(self.upload_frame, text="Kết quả", padding=5)
        result_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.upload_result_text = scrolledtext.ScrolledText(
            result_frame, height=15, font=("Consolas", 10)
        )
        self.upload_result_text.pack(fill=tk.BOTH, expand=True)

    # ================================================================
    #  TAB FILE – GỘP DOWNLOAD + FILE ĐÃ TẢI
    # ================================================================

    def setup_file_tab(self):
        """Thiết lập tab File: xem file trên Server, tải về, xem file đã tải."""
        # === NÚT CHỨC NĂNG ===
        btn_frame = ttk.Frame(self.file_frame)
        btn_frame.pack(fill=tk.X, padx=10, pady=(10, 2))

        self.refresh_server_btn = ttk.Button(
            btn_frame, text="🔄 Lấy DS file Server", command=self.fetch_server_files
        )
        self.refresh_server_btn.pack(side=tk.LEFT, padx=5)

        self.dl_btn = ttk.Button(
            btn_frame, text="📥 Tải file đã chọn", command=self.do_download_selected
        )
        self.dl_btn.pack(side=tk.LEFT, padx=5)

        self.open_dl_btn = ttk.Button(
            btn_frame, text="📂 Mở Downloads", command=self.open_downloads
        )
        self.open_dl_btn.pack(side=tk.LEFT, padx=5)

        # === DANH SÁCH FILE TRÊN SERVER ===
        server_frame = ttk.LabelFrame(self.file_frame, text="📁 File trên Server (nhấn đúp để tải)", padding=5)
        server_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        self.server_listbox = tk.Listbox(server_frame, font=("Consolas", 10), height=6)
        self.server_listbox.pack(fill=tk.BOTH, expand=True, pady=2)

        # Double-click để tải
        self.server_listbox.bind("<Double-Button-1>", lambda e: self.do_download_selected())

        # === DANH SÁCH FILE ĐÃ TẢI Ở DƯỚI ===
        local_frame = ttk.LabelFrame(self.file_frame, text="💻 File trong Downloads", padding=5)
        local_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        self.local_listbox = tk.Listbox(local_frame, font=("Consolas", 10), height=6)
        self.local_listbox.pack(fill=tk.BOTH, expand=True, pady=2)

        # Double-click để mở file
        self.local_listbox.bind("<Double-Button-1>", lambda e: self.open_selected_file())

    # ================================================================
    #  HÀM XỬ LÝ TAB FILE
    # ================================================================

    def fetch_server_files(self):
        """Lấy danh sách file từ Server."""
        def run():
            success, msg = list_server_files()
            if success:
                files = [f for f in msg.split("\n") if f and f != "(không có file nào)"]
                self.root.after(0, lambda: self._update_server_list(files))
            else:
                self.root.after(0, lambda: messagebox.showerror("Lỗi", msg))

        threading.Thread(target=run, daemon=True).start()

    def _update_server_list(self, files):
        """Cập nhật listbox file Server."""
        self.server_listbox.delete(0, tk.END)
        if not files:
            self.server_listbox.insert(tk.END, "  (không có file nào)")
            return
        for f in files:
            self.server_listbox.insert(tk.END, f"  📄 {f}")

    def do_download_selected(self):
        """Tải file được chọn từ list Server."""
        sel = self.server_listbox.curselection()
        if not sel:
            messagebox.showwarning("Cảnh báo", "Hãy chọn file từ danh sách Server!")
            return

        raw = self.server_listbox.get(sel[0]).strip()
        filename = raw.replace("📄 ", "").strip()
        if not filename or filename.startswith("("):
            return

        def run():
            success, msg = download_file(filename)
            if success:
                self.root.after(0, lambda: self.refresh_local_files())
            self.root.after(0, lambda: self._append_log(
                f"[DOWNLOAD] {'✅' if success else '❌'} {msg}\n"
            ))

        threading.Thread(target=run, daemon=True).start()

    def refresh_local_files(self):
        """Cập nhật danh sách file trong Downloads."""
        self.local_listbox.delete(0, tk.END)
        try:
            files = get_downloaded_files()
            if not files:
                self.local_listbox.insert(tk.END, "  (chưa có file nào)")
                return
            for f in files:
                fp = DOWNLOADED_DIR / f
                size = fp.stat().st_size if fp.exists() else 0
                size_str = self._format_size(size)
                self.local_listbox.insert(tk.END, f"  ✅ {f}  ({size_str})")
        except:
            self.local_listbox.insert(tk.END, "  (chưa có file nào)")

    def open_selected_file(self):
        """Mở file được chọn trong Downloads."""
        sel = self.local_listbox.curselection()
        if not sel:
            return

        raw = self.local_listbox.get(sel[0]).strip()
        # Parse tên file: "✅ filename.ext  (1.2 MB)"
        if raw.startswith("✅ "):
            filename = raw[2:].split("  (")[0].strip()
        elif raw.startswith("(chưa"):
            return
        else:
            return

        filepath = DOWNLOADED_DIR / filename
        if filepath.exists():
            import os
            os.startfile(str(filepath))
        else:
            messagebox.showwarning("Lỗi", f"File không tìm thấy:\n{filepath}")

    def open_downloads(self):
        """Mở thư mục Downloads."""
        import os
        os.startfile(str(DOWNLOADED_DIR))

    def _on_push_file(self, filename):
        """Callback khi Server chủ động gửi file."""
        self.root.after(0, self.refresh_local_files)
        self.root.after(0, lambda: self._append_log(
            f"[SERVER GỬI] ✅ Đã nhận file '{filename}' từ Server\n"
        ))

    # ================================================================
    #  CÁC HÀM CHUNG
    # ================================================================

    def redirect_client_log(self):
        """Chuyển hướng log client vào GUI."""
        original_log = client_log

        def gui_log(message):
            original_log(message)
            self.root.after(0, lambda: self._append_log(message + "\n"))

        import client
        client.log = gui_log

    def _append_log(self, message):
        self.log_text.insert(tk.END, message)
        self.log_text.see(tk.END)

    def _append_upload_result(self, message):
        self.upload_result_text.insert(tk.END, message + "\n")
        self.upload_result_text.see(tk.END)

    def toggle_connection(self):
        if self.connected:
            self.disconnect_from_server()
        else:
            self.connect_to_server()

    def connect_to_server(self):
        host = self.ip_var.get().strip()
        port = self.port_var.get().strip()

        if not port.isdigit():
            messagebox.showerror("Lỗi", "Port phải là số!")
            return

        def run():
            success = connect_to_server(host, port)
            if success:
                self.root.after(0, self._on_connected)

        threading.Thread(target=run, daemon=True).start()

    def _on_connected(self):
        self.connected = True
        self.connect_btn.configure(text="🔌 Ngắt kết nối")
        self._append_log("[GUI] ✅ Đã kết nối tới Server!\n")
        # Tự động lấy danh sách file
        self.fetch_server_files()
        self.refresh_local_files()

    def disconnect_from_server(self):
        disconnect()
        self.connected = False
        self.connect_btn.configure(text="🔗 Kết nối")
        self._append_log("[GUI] Đã ngắt kết nối\n")

    def browse_upload_file(self):
        filepath = filedialog.askopenfilename(
            title="Chọn file để Upload",
            filetypes=[("All files", "*.*"), ("Excel files", "*.xlsx *.xls"), ("Text files", "*.txt")]
        )
        if filepath:
            self.upload_path_var.set(filepath)
            self._append_upload_result(f"Đã chọn: {filepath}")

    def do_upload(self):
        filepath = self.upload_path_var.get().strip()
        if not filepath:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn file để upload!")
            return

        def run():
            success, msg = upload_file(filepath)
            self.root.after(0, lambda: self._append_upload_result(
                f"{'✅' if success else '❌'} {msg}"
            ))

        threading.Thread(target=run, daemon=True).start()

    def do_ping(self):
        def run():
            success, msg = ping_server()
            self.root.after(0, lambda: self._append_log(
                f"[PING] {'✅' if success else '❌'} {msg}\n"
            ))

        threading.Thread(target=run, daemon=True).start()

    def do_send_message(self):
        msg = self.msg_var.get().strip()
        if not msg:
            return

        def run():
            success, result = send_message(msg)
            self.root.after(0, lambda: self._append_log(
                f"[MSG] {'✅' if success else '❌'} {result}\n"
            ))

        threading.Thread(target=run, daemon=True).start()
        self.msg_var.set("")

    def refresh_timer(self):
        """Tự động làm mới mỗi 5 giây."""
        if self.connected:
            self.refresh_local_files()
        self.root.after(5000, self.refresh_timer)

    def _format_size(self, size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def on_close(self):
        if self.connected:
            disconnect()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ClientGUI(root)
    root.mainloop()
