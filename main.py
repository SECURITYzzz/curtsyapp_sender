import asyncio
import json
import os
import threading
import tkinter as tk
from tkinter import filedialog, ttk, messagebox

from loguru import logger

from curtsyapp_sender import CurtsyappSender
from utils import get_abspath, create_resource_in_executable_dir


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Crustyapp Sender")
        self.resizable(False, False)
        self.configure(bg='#f0f0f0')

        try:
            self.iconbitmap('icon.ico')
        except Exception:
            pass

        default_settings = {
            'message': '',
            'cookie': '',
            'proxies': [],
            'proxies_filename': 'Select file'
        }

        # Styling
        self.setup_styles()

        # Load settings
        settings_path = get_abspath('settings/settings.json')
        try:
            with open(settings_path, 'r') as file:
                settings_json = file.read()
                if settings_json:
                    self.settings = json.loads(settings_json)
                else:
                    self.settings = default_settings
        except Exception:
            self.settings = default_settings

        for i in range(2):
            try:
                self.message = self.settings['message']
                self.cookie = self.settings['cookie']
                self.proxies = self.settings['proxies']
                self.proxies_filename = tk.StringVar(value=self.settings['proxies_filename'])
            except KeyError:
                self.settings = default_settings

        self.sender: CurtsyappSender | None = None
        self.sender_thread: threading.Thread | None = None

        self.create_widgets()

    def setup_styles(self) -> None:
        style = ttk.Style()
        style.theme_use('clam')

        self.colors = {
            'bg': '#f5f5f5',
            'fg': '#333333',
            'accent': '#2196F3',
            'success': '#4CAF50',
            'error': '#f44336',
            'border': '#e0e0e0'
        }

        # LabelFrame style
        style.configure('Card.TLabelframe',
                        background=self.colors['bg'],
                        borderwidth=1,
                        relief='solid')
        style.configure('Card.TLabelframe.Label',
                        background=self.colors['bg'],
                        foreground=self.colors['fg'],
                        font=('Segoe UI', 10, 'bold'))

        # Button style
        style.configure('Action.TButton',
                        background=self.colors['accent'],
                        foreground='white',
                        borderwidth=0,
                        focuscolor='none',
                        font=('Segoe UI', 10))
        style.map('Action.TButton',
                  background=[('active', '#1976D2'),
                              ('pressed', '#1565C0')])

        style.configure('Secondary.TButton',
                        background='#757575',
                        foreground='white',
                        borderwidth=0,
                        font=('Segoe UI', 10))
        style.map('Secondary.TButton',
                  background=[('active', '#616161'),
                              ('pressed', '#424242')])

    def create_widgets(self) -> None:
        # Main container with padding
        main_frame = tk.Frame(self, bg=self.colors['bg'], padx=20, pady=20)
        main_frame.pack(fill='both', expand=True)

        # Message card
        message_card = ttk.LabelFrame(main_frame, text=" 📝 Message ",
                                      style='Card.TLabelframe', padding=15)
        message_card.grid(row=0, column=0, sticky='nsew', padx=(0, 10), pady=(0, 10))

        self.message_entry = tk.Text(message_card,
                                     height=6,
                                     width=45,
                                     font=('Segoe UI', 10),
                                     bg='white',
                                     fg=self.colors['fg'],
                                     relief='flat',
                                     borderwidth=1,
                                     highlightthickness=1,
                                     highlightcolor=self.colors['accent'],
                                     highlightbackground=self.colors['border'])
        self.message_entry.insert('1.0', self.message)

        message_scroll = ttk.Scrollbar(message_card, orient='vertical',
                                       command=self.message_entry.yview)
        self.message_entry.configure(yscrollcommand=message_scroll.set)

        self.message_entry.pack(side='left', fill='both', expand=True)
        message_scroll.pack(side='right', fill='y')

        # Cookie card
        cookie_card = ttk.LabelFrame(main_frame, text=" 🍪 Cookie ",
                                     style='Card.TLabelframe', padding=15)
        cookie_card.grid(row=0, column=1, sticky='nsew', padx=(10, 0), pady=(0, 10))

        self.cookie_entry = tk.Text(cookie_card,
                                    height=6,
                                    width=45,
                                    font=('Segoe UI', 10),
                                    bg='white',
                                    fg=self.colors['fg'],
                                    relief='flat',
                                    borderwidth=1,
                                    highlightthickness=1,
                                    highlightcolor=self.colors['accent'],
                                    highlightbackground=self.colors['border'])
        self.cookie_entry.insert('1.0', self.cookie)

        cookie_scroll = ttk.Scrollbar(cookie_card, orient='vertical',
                                      command=self.cookie_entry.yview)
        self.cookie_entry.configure(yscrollcommand=cookie_scroll.set)

        self.cookie_entry.pack(side='left', fill='both', expand=True)
        cookie_scroll.pack(side='right', fill='y')

        # Control panel
        control_frame = tk.Frame(main_frame, bg=self.colors['bg'])
        control_frame.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(5, 0))

        # Proxy (left side)
        self.proxy_button = tk.Button(control_frame,
                                      textvariable=self.proxies_filename,
                                      command=self.select_proxies_file,
                                      bg='white',
                                      fg=self.colors['fg'],
                                      font=('Segoe UI', 9),
                                      relief='flat',
                                      borderwidth=1,
                                      cursor='hand2',
                                      padx=10,
                                      pady=6)
        self.proxy_button.pack(side='left')

        self.proxy_count_label = tk.Label(control_frame,
                                          text="",
                                          bg=self.colors['bg'],
                                          fg='#757575',
                                          font=('Segoe UI', 9))
        self.proxy_count_label.pack(side='left', padx=(5, 0))
        self.update_proxy_count()

        # Status (center)
        self.status_label = tk.Label(control_frame,
                                     text="● Ready",
                                     bg=self.colors['bg'],
                                     fg=self.colors['success'],
                                     font=('Segoe UI', 9))
        self.status_label.pack(side='left', padx=(20, 0), expand=True)

        # Buttons (right side)
        self.save_button = tk.Button(control_frame,
                                     text="💾 Save",
                                     command=self.save_settings,
                                     bg='#757575',
                                     fg='white',
                                     font=('Segoe UI', 10, 'bold'),
                                     relief='flat',
                                     borderwidth=0,
                                     cursor='hand2',
                                     padx=20,
                                     pady=8)
        self.save_button.pack(side='right', padx=(10, 0))

        self.stop_button = tk.Button(control_frame,
                                     text="⏹ Stop",
                                     command=self.stop_sending,
                                     bg=self.colors['error'],
                                     fg='white',
                                     font=('Segoe UI', 10, 'bold'),
                                     relief='flat',
                                     borderwidth=0,
                                     cursor='hand2',
                                     padx=20,
                                     pady=8,
                                     state='disabled')
        self.stop_button.pack(side='right', padx=(10, 0))

        self.start_button = tk.Button(control_frame,
                                      text="🚀 Start",
                                      command=self.start_sending,
                                      bg=self.colors['accent'],
                                      fg='white',
                                      font=('Segoe UI', 10, 'bold'),
                                      relief='flat',
                                      borderwidth=0,
                                      cursor='hand2',
                                      padx=20,
                                      pady=8)
        self.start_button.pack(side='right')

        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_columnconfigure(1, weight=1)

        self._add_hover_effects()

    def _add_hover_effects(self) -> None:
        def on_enter_save(e):
            self.save_button['bg'] = '#616161'

        def on_leave_save(e):
            self.save_button['bg'] = '#757575'

        def on_enter_start(e):
            self.start_button['bg'] = '#1976D2'

        def on_leave_start(e):
            self.start_button['bg'] = self.colors['accent']

        def on_enter_proxy(e):
            self.proxy_button['bg'] = '#f5f5f5'

        def on_leave_proxy(e):
            self.proxy_button['bg'] = 'white'

        self.save_button.bind("<Enter>", on_enter_save)
        self.save_button.bind("<Leave>", on_leave_save)
        self.start_button.bind("<Enter>", on_enter_start)
        self.start_button.bind("<Leave>", on_leave_start)
        def on_enter_stop(e):
            if self.stop_button['state'] != 'disabled':
                self.stop_button['bg'] = '#d32f2f'

        def on_leave_stop(e):
            if self.stop_button['state'] != 'disabled':
                self.stop_button['bg'] = self.colors['error']

        self.proxy_button.bind("<Enter>", on_enter_proxy)
        self.proxy_button.bind("<Leave>", on_leave_proxy)
        self.stop_button.bind("<Enter>", on_enter_stop)
        self.stop_button.bind("<Leave>", on_leave_stop)

    def update_proxy_count(self) -> None:
        if self.proxies:
            self.proxy_count_label.config(text=f"({len(self.proxies)})")
        else:
            self.proxy_count_label.config(text="")

    def update_status(self, status: str, is_error: bool = False) -> None:
        self.status_label.config(
            text=status,
            fg=self.colors['error'] if is_error else self.colors['success']
        )

    def _set_sending_state(self, sending: bool) -> None:
        if sending:
            self.start_button.config(state='disabled', bg='#90CAF9')
            self.stop_button.config(state='normal', bg=self.colors['error'])
        else:
            self.start_button.config(state='normal', bg=self.colors['accent'])
            self.stop_button.config(state='disabled', bg='#ef9a9a')

    def start_sending(self) -> None:
        message = self.message_entry.get('1.0', 'end').strip()
        cookie = self.cookie_entry.get('1.0', 'end').strip()
        proxies = self.proxies

        if not (message and cookie and proxies):
            self.update_status("● Error: not all fields are filled", True)
            self._error_dialog('Not all required data provided.')
            return

        self.update_status("● Sending messages...")
        self._set_sending_state(True)

        self.sender = CurtsyappSender(proxies=proxies, cookie=cookie)

        def thread():
            asyncio.run(self.sender.start_sender_loop(message=message))
            self.after(0, self._on_sending_finished)

        self.sender_thread = threading.Thread(target=thread, daemon=True)
        self.sender_thread.start()

    def stop_sending(self) -> None:
        if self.sender:
            self.sender.request_stop()
        self.update_status("● Stopping...")

    def _on_sending_finished(self) -> None:
        self._set_sending_state(False)
        self.update_status("● Stopped")
        self.sender = None
        self.sender_thread = None

    def select_proxies_file(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Select proxy text file",
            filetypes=(("Text files", "*.txt"), ("All files", "*.*"))
        )
        if filepath:
            with open(filepath, 'r') as file:
                self.proxies = [line.strip() for line in file if line.strip()]
            self.proxies_filename.set(filepath.split('/')[-1])
            self.update_proxy_count()

            if self.proxies:
                self.update_status(f"● Proxies loaded: {len(self.proxies)}")

    def save_settings(self) -> None:
        self.settings = {
            'message': self.message_entry.get("1.0", tk.END).strip(),
            'cookie': self.cookie_entry.get("1.0", tk.END).strip(),
            'proxies': self.proxies,
            'proxies_filename': self.proxies_filename.get()
        }
        with open('settings/settings.json', 'w', encoding='utf-8') as file:
            file.write(json.dumps(self.settings, ensure_ascii=False, indent=2))
        self.update_status("● Settings saved")
        logger.info("Settings saved")

    @staticmethod
    def _error_dialog(error: str) -> None:
        messagebox.showerror("Error", error)
        logger.error(error)


def main() -> None:
    if not os.path.exists('settings/settings.json'):
        create_resource_in_executable_dir('settings/settings.json')
    app = App()
    app.mainloop()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        logger.error(exc)
