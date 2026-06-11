"""
ui/main_window.py

پنجره اصلی برنامه با استفاده از CustomTkinter.
این کلاس مسئول:
- ایجاد پنجره اصلی با منوها و تب‌ها
- مدیریت پنل چت (مشابه برنامه قبلی)
- نمایش وضعیت برنامه
- مدیریت رویدادهای UI
- اضافه کردن تب‌های جدید توسط پلاگین‌ها
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog
import threading
import os
import sys
from datetime import datetime
from typing import Optional, Dict, Any, Callable, List
from ui.model_manager_tab import ModelManagerTab
# اضافه کردن مسیر پروژه به sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.event_bus import StandardEvents


    """
    پنجره اصلی برنامه.
    
    ویژگی‌ها:
    - پنل چت برای ارتباط با هوش مصنوعی
    - سیستم تب برای اضافه کردن قابلیت‌های جدید توسط پلاگین‌ها
    - نوار وضعیت برای نمایش اطلاعات
    - منوی اصلی با دسترسی به تنظیمات
    - قابلیت کپی متن (آخرین پاسخ، کل چت، متن انتخابی)
    """
    
    def __init__(self, core):
        """
        مقداردهی اولیه پنجره اصلی.
        
        Args:
            core: نمونه از کلاس Application (هسته اصلی)
        """
        self.core = core
        self.event_bus = core.event_bus
        self.settings_manager = core.settings_manager
        
        # تنظیمات ظاهری
        self._load_ui_settings()
        
        # ایجاد پنجره اصلی
        self.root = ctk.CTk()
        self.root.title(f"{core.name} v{core.version}")
        self.root.geometry("1200x750")
        self.root.minsize(900, 600)
        
        # متغیرهای وضعیت
        self.current_tab_id = "chat"
        self.is_processing = False
        self.conversation_history = []
        self.current_chat_id = None
        self.last_response = ""
        
        # متغیرهای جلوگیری از تکرار
        self._last_response_text = None
        self._last_user_message = None
        
        # دیکشنری تب‌های اضافی (برای پلاگین‌ها)
        self.extra_tabs: Dict[str, Dict[str, Any]] = {}
        
        # راه‌اندازی UI
        self._setup_ui()
        
        # اتصال رویدادها
        self._setup_event_handlers()
        
        # پیام خوش‌آمدگویی
        self._add_system_message("به AI Agent Platform خوش آمدید! 🚀\n\nبرای شروع، کلید API خود را از منوی File > Settings وارد کنید.")
        
        self._log("Main window initialized", "INFO")
    
    def _load_ui_settings(self):
        """بارگذاری تنظیمات UI از settings_manager"""
        # تنظیمات تم
        theme = self.settings_manager.get("ui.theme", "dark")
        ctk.set_appearance_mode(theme)
        
        # تنظیمات تم رنگی
        color_theme = self.settings_manager.get("ui.color_theme", "blue")
        ctk.set_default_color_theme(color_theme)
        
        # تنظیمات فونت
        self.font_family = self.settings_manager.get("ui.font_family", "Segoe UI")
        self.font_size = self.settings_manager.get("ui.font_size", 12)
        self.line_spacing = self.settings_manager.get("ui.line_spacing", 5)
    
    def _setup_ui(self):
        """طراحی کامل رابط کاربری"""
        
        # ========== منوی اصلی ==========
        self._setup_menu()
        
        # ========== فریم اصلی ==========
        self.main_frame = ctk.CTkFrame(self.root)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # ========== پنل سمت چپ (تب‌ها) ==========
        self.left_panel = ctk.CTkFrame(self.main_frame, width=250, corner_radius=10)
        self.left_panel.pack(side="left", fill="y", padx=(0, 10))
        self.left_panel.pack_propagate(False)
        
        # عنوان پنل
        ctk.CTkLabel(
            self.left_panel, 
            text="📂 منوی اصلی", 
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(pady=10)
        
        # دکمه‌های تب‌های اصلی
        self._create_tab_button("💬 چت", "chat")
        self._create_tab_button("📜 تاریخچه", "history")
        self._create_tab_button("⚙️ تنظیمات", "settings")
        
        # جداکننده
        ctk.CTkFrame(self.left_panel, height=2, fg_color="#333333").pack(fill="x", padx=10, pady=10)
        
        # عنوان تب‌های پلاگین
        ctk.CTkLabel(
            self.left_panel, 
            text="🔌 افزونه‌ها", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=15, pady=(0, 5))
        
        # فریم برای دکمه‌های پلاگین
        self.plugins_buttons_frame = ctk.CTkFrame(self.left_panel, fg_color="transparent")
        self.plugins_buttons_frame.pack(fill="x", padx=10, pady=5)
        
        # وضعیت برنامه
        self._setup_status_bar()
        
        # ========== پنل سمت راست (محتوای تب‌ها) ==========
        self.right_panel = ctk.CTkFrame(self.main_frame, corner_radius=10)
        self.right_panel.pack(side="right", fill="both", expand=True)
        
        # هدر تب
        self.tab_header = ctk.CTkFrame(self.right_panel, height=45, corner_radius=0, fg_color="#1a1a2e")
        self.tab_header.pack(fill="x", padx=0, pady=0)
        self.tab_title_label = ctk.CTkLabel(
            self.tab_header, 
            text="💬 گفتگوی هوشمند", 
            font=ctk.CTkFont(size=16, weight="bold")
        )
        self.tab_title_label.pack(side="left", padx=15)
        
        # فریم محتوای تب‌ها (استک)
        self.content_stack = ctk.CTkFrame(self.right_panel, corner_radius=8)
        self.content_stack.pack(fill="both", expand=True, padx=10, pady=10)
        
        # ========== تب چت ==========
        self._setup_chat_tab()
        
        # ========== تب تاریخچه ==========
        self._setup_history_tab()
        
        # ========== تب تنظیمات ==========
        self._setup_settings_tab()
        
        # نمایش تب پیش‌فرض
        self._show_tab("chat")
        
        # ========== تب مدیریت مدل ==========
        self._setup_model_manager_tab()
    
    def _setup_menu(self):
        """ساخت منوی اصلی"""
        self.menu_bar = tk.Menu(self.root)
        self.root.config(menu=self.menu_bar)
        
        # منوی File
        file_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="🔄 New Chat", command=self.new_chat)
        file_menu.add_command(label="📁 Open Workspace", command=self.open_workspace)
        file_menu.add_separator()
        file_menu.add_command(label="⚙️ Settings", command=self.show_settings_tab)
        file_menu.add_separator()
        file_menu.add_command(label="💾 Save Conversation", command=self.save_conversation_to_file)
        file_menu.add_separator()
        file_menu.add_command(label="🧠 Show Memory Stats", command=self.show_memory_stats)
        file_menu.add_separator()
        file_menu.add_command(label="▶️ Run Last Code", command=self.run_last_code)
        file_menu.add_separator()
        file_menu.add_command(label="🚪 Exit", command=self.on_closing)
        
        # منوی Edit
        edit_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="Edit", menu=edit_menu)
        edit_menu.add_command(label="📋 Copy Last Response", command=self.copy_last_response)
        edit_menu.add_command(label="📋 Copy All Chat", command=self.copy_all_chat)
        edit_menu.add_separator()
        edit_menu.add_command(label="🗑️ Clear Chat", command=self.clear_chat_display)
        
        # منوی View
        view_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="View", menu=view_menu)
        view_menu.add_command(label="🎨 Toggle Theme", command=self.toggle_theme)
        view_menu.add_command(label="📏 Increase Font", command=self.increase_font)
        view_menu.add_command(label="📏 Decrease Font", command=self.decrease_font)
        
        # منوی Help
        help_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="📖 Documentation", command=self.show_documentation)
        help_menu.add_command(label="ℹ️ About", command=self.show_about)
    
    def _create_tab_button(self, text: str, tab_id: str):
        """ساخت دکمه برای هر تب"""
            self.left_panel,
            text=text,
            command=lambda: self._show_tab(tab_id),
            height=40,
            font=ctk.CTkFont(size=13),
            fg_color="transparent",
            hover_color="#2d2d3d",
            anchor="w"
        )
        btn.pack(fill="x", padx=10, pady=2)
        
        # ذخیره دکمه برای تغییر ظاهر
        if not hasattr(self, '_tab_buttons'):
            self._tab_buttons = {}
        self._tab_buttons[tab_id] = btn
    
    def _setup_status_bar(self):
        """ساخت نوار وضعیت پایین صفحه"""
        self.status_frame = ctk.CTkFrame(self.left_panel, corner_radius=8, fg_color="#1a1a2e")
        self.status_frame.pack(fill="x", padx=10, pady=10, side="bottom")
        
        # نشانگر وضعیت
        self.status_indicator = ctk.CTkLabel(self.status_frame, text="🟢", font=ctk.CTkFont(size=12))
        self.status_indicator.pack(side="left", padx=5)
        
        self.status_label = ctk.CTkLabel(
            self.status_frame, 
            text="آماده", 
            font=ctk.CTkFont(size=11),
            anchor="w"
        )
        self.status_label.pack(side="left", padx=5, fill="x", expand=True)
        
        # مدل فعلی
        current_model = self.settings_manager.get("ai.default_model", "gpt-4o")
        self.model_label = ctk.CTkLabel(
            self.status_frame, 
            text=f"🧠 {current_model}", 
            font=ctk.CTkFont(size=10),
            text_color="#888888"
        )
        self.model_label.pack(side="right", padx=5)
    
    def _setup_chat_tab(self):
        """ساخت تب چت پیشرفته با قابلیت ارسال با Enter و کپی/پیست حرفه‌ای"""
        self.chat_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        # ========== نمایشگر چت (خروجی) ==========
        self.chat_display = tk.Text(
            self.chat_frame,
            wrap="word",
            bg="#0d1117",
            fg="#e6edf3",
            font=(self.font_family, self.font_size),
            insertbackground="white",
            relief="flat",
            borderwidth=0,
            padx=20,
            pady=15,
            spacing1=5,
            spacing2=5,
            spacing3=8
        )
        self.chat_display.pack(fill="both", expand=True)
        
        # اسکرول بار
        scrollbar = tk.Scrollbar(self.chat_display, command=self.chat_display.yview)
        self.chat_display.config(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        
        # تنظیم تگ‌های رنگی
        self.chat_display.tag_configure("user", foreground="#3fb950", font=(self.font_family, self.font_size, "bold"), justify="right", lmargin1=100, lmargin2=100, rmargin=20)
        self.chat_display.tag_configure("assistant", foreground="#58a6ff", font=(self.font_family, self.font_size), justify="left", lmargin1=20, lmargin2=20, rmargin=100)
        self.chat_display.tag_configure("system", foreground="#d29922", font=(self.font_family, self.font_size-2, "italic"), justify="center")
        
        # ========== فریم ورودی (پایین صفحه) ==========
        input_frame = ctk.CTkFrame(self.chat_frame, height=100, corner_radius=8)
        input_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        # ویجت ورودی متن (پشتیبانی از چند خط)
        self.input_text = ctk.CTkTextbox(input_frame, height=80, font=ctk.CTkFont(size=13, family="Segoe UI"), wrap="word")
        
        # پشتیبانی از کپی/پیست پیشرفته
        self.input_text._textbox.bind("<Control-v>", self._paste_with_encoding)
        self.input_text._textbox.bind("<Control-V>", self._paste_with_encoding)
        
        # پشتیبانی از ارسال با Enter (بدون Shift)
        self.input_text._textbox.bind("<Return>", self._on_enter_key)
        self.input_text._textbox.bind("<KP_Enter>", self._on_enter_key)
        
        # پشتیبانی از Shift+Enter برای خط جدید
        self.input_text._textbox.bind("<Shift-Return>", self._on_shift_enter)
        self.input_text._textbox.bind("<Shift-KP_Enter>", self._on_shift_enter)
        
        # منوی راست کلیک برای پیست
        def show_paste_menu(event):
            menu = tk.Menu(self.input_text._textbox, tearoff=False)
            menu.add_command(label="چسباندن (Paste)", command=self._force_paste)
            menu.add_separator()
            menu.add_command(label="برش (Cut)", command=lambda: self.input_text._textbox.event_generate("<<Cut>>"))
            menu.add_command(label="کپی (Copy)", command=lambda: self.input_text._textbox.event_generate("<<Copy>>"))
            menu.post(event.x_root, event.y_root)
        
        self.input_text._textbox.bind("<Button-3>", show_paste_menu)
        
        self.input_text.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        # ========== دکمه‌های کناری ==========
        button_frame = ctk.CTkFrame(input_frame, width=140, fg_color="transparent")
        button_frame.pack(side="right", fill="y", padx=(0, 10), pady=10)
        
        # دکمه ارسال (با آیکون و رنگ برجسته)
        self.send_btn = ctk.CTkButton(
            button_frame, text="📤 ارسال", command=self.send_message,
            height=40, font=ctk.CTkFont(size=12, weight="bold"), fg_color="#1f6feb", hover_color="#0d4ea8"
        )
        self.send_btn.pack(fill="x", pady=2)
        
        # دکمه پاک کردن ورودی
        self.clear_input_btn = ctk.CTkButton(
            button_frame, text="🗑️ پاک کردن", command=self.clear_input,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.clear_input_btn.pack(fill="x", pady=2)
        
        # جداکننده
        ctk.CTkFrame(button_frame, height=1, fg_color="#555555").pack(fill="x", pady=5)
        
        # دکمه‌های کپی
        self.copy_btn = ctk.CTkButton(
            button_frame, text="📋 کپی آخرین", command=self.copy_last_response,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.copy_btn.pack(fill="x", pady=2)
        
        self.copy_all_btn = ctk.CTkButton(
            button_frame, text="📋 کپی همه", command=self.copy_all_chat,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.copy_all_btn.pack(fill="x", pady=2)
        
        # دکمه پاک کردن چت
        self.clear_btn = ctk.CTkButton(
            button_frame, text="🗑️ پاک کردن چت", command=self.clear_chat_display,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.clear_btn.pack(fill="x", pady=2)
        
        # ========== منوی راست کلیک برای کپی انتخابی در چت ==========
        self._setup_copy_context_menu()
    
    def _on_enter_key(self, event):
        """ارسال پیام با فشردن Enter"""
        self.send_message()
        return "break"  # جلوگیری از درج خط جدید
    
    def _on_shift_enter(self, event):
        """درج خط جدید با Shift+Enter"""
        # اجازه می‌دهیم خط جدید درج شود
        return None
    
    def clear_input(self):
        """پاک کردن محتوای ورودی"""
        self.input_text.delete("1.0", "end")
    
    def _setup_copy_context_menu(self):
        """ایجاد منوی راست کلیک برای کپی متن انتخابی"""
        
        def show_context_menu(event):
            """نمایش منوی راست کلیک"""
            menu = tk.Menu(self.chat_display, tearoff=False)
            menu.add_command(label="📋 کپی متن انتخاب شده", command=self.copy_selected_text)
            menu.add_command(label="📋 کپی آخرین پاسخ", command=self.copy_last_response)
            menu.add_command(label="📋 کپی کل چت", command=self.copy_all_chat)
            menu.add_separator()
            menu.add_command(label="🗑️ پاک کردن چت", command=self.clear_chat_display)
            menu.post(event.x_root, event.y_root)
        
        #绑定 راست کلیک
        self.chat_display.bind("<Button-3>", show_context_menu)
        #绑定 Ctrl+C برای کپی
        self.chat_display.bind("<Control-c>", lambda e: self.copy_selected_text())
        #绑定 Ctrl+A برای انتخاب همه
        self.chat_display.bind("<Control-a>", lambda e: self.select_all_text())
    
    def copy_selected_text(self):
        """کپی متن انتخاب شده توسط کاربر"""
        try:
            selected = self.chat_display.get("sel.first", "sel.last")
            if selected and selected.strip():
                self.root.clipboard_clear()
                self.root.clipboard_append(selected)
                self._add_system_message(f"✅ {len(selected)} کاراکتر کپی شد!")
                self._log(f"Copied {len(selected)} characters from selection", "DEBUG")
            else:
                self._add_system_message("⚠️ متنی انتخاب نشده است.")
        except tk.TclError:
            self._add_system_message("⚠️ لطفاً ابتدا متن مورد نظر را انتخاب کنید.")
        except Exception as e:
            self._log(f"Error copying selected text: {e}", "ERROR")
            self._add_system_message(f"❌ خطا در کپی: {str(e)}")
    
    def select_all_text(self):
        """انتخاب تمام متن چت"""
        self.chat_display.tag_add("sel", "1.0", "end-1c")
        return "break"
    
    def copy_all_chat(self):
        """کپی تمام متن چت"""
        all_text = self.chat_display.get("1.0", "end-1c")
        if all_text and all_text.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(all_text)
            line_count = len(all_text.splitlines())
            self._add_system_message(f"✅ تمام متن چت کپی شد! ({line_count} خط)")
            self._log(f"Copied entire chat: {line_count} lines", "DEBUG")
        else:
            self._add_system_message("⚠️ چت خالی است، متنی برای کپی وجود ندارد.")
    
    def copy_last_response(self):
        """کپی آخرین پاسخ هوش مصنوعی"""
        if self.last_response and self.last_response.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(self.last_response)
            self._add_system_message(f"✅ آخرین پاسخ کپی شد! ({len(self.last_response)} کاراکتر)")
            self._log(f"Copied last response: {len(self.last_response)} chars", "DEBUG")
        else:
            self._add_system_message("⚠️ آخرین پاسخی برای کپی وجود ندارد.")
    
    def save_conversation_to_file(self):
        """ذخیره کل مکالمه در فایل"""
        all_text = self.chat_display.get("1.0", "end-1c")
        if not all_text or not all_text.strip():
            self._add_system_message("⚠️ چت خالی است، چیزی برای ذخیره وجود ندارد.")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"conversation_{timestamp}.txt"
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("Markdown files", "*.md"), ("All files", "*.*")],
            initialfile=default_filename,
            title="ذخیره مکالمه"
        )
        
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(f"AI Agent Platform - Conversation\n")
                    f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("="*50 + "\n\n")
                    f.write(all_text)
                
                self._add_system_message(f"✅ مکالمه در {os.path.basename(file_path)} ذخیره شد!")
                self._log(f"Conversation saved to {file_path}", "INFO")
            except Exception as e:
                self._add_system_message(f"❌ خطا در ذخیره: {str(e)}")
                self._log(f"Error saving conversation: {e}", "ERROR")
    
    def show_memory_stats(self):
        """نمایش آمار حافظه AI"""
        if hasattr(self.core, 'memory') and self.core.memory:
            stats = self.core.memory.get_statistics()
            
            stats_text = f"""
📊 **آمار حافظه AI:**

┌─────────────────────────────────────┐
│  **حافظه اپیزودیک (تجربیات):**      
│  • کل تجربیات: {stats['episodic']['total_episodes']}
│  • توزیع نتایج: {stats['episodic'].get('results_distribution', {})}
│
│  **حافظه معنایی (دانش):**           
│  • کل دانش: {stats['semantic']['total_knowledge']}
│  • میانگین اعتماد: {stats['semantic']['avg_confidence']:.2f}
│  • دسته‌بندی‌ها: {stats['semantic']['categories']}
└─────────────────────────────────────┘
"""
            self._add_system_message(stats_text)
        else:
            self._add_system_message("⚠️ سیستم حافظه فعال نیست. لطفاً ابتدا حافظه را راه‌اندازی کنید.")
    
    def run_last_code(self):
        """اجرای آخرین کد با استفاده از Agentها"""
        if not hasattr(self, '_last_response_text') or not self._last_response_text:
            self._add_system_message("⚠️ هیچ کدی برای اجرا وجود ندارد.")
            return
        
        import re
        pattern = r"```python\n(.*?)```"
        matches = re.findall(pattern, self._last_response_text, re.DOTALL)
        
        code = None
        if matches:
            code = matches[0].strip()
        
        if hasattr(self.core, 'orchestrator'):
            self._add_system_message("🚀 شروع چرخه توسعه با Agentها...")
            
            if hasattr(self.core.orchestrator, 'set_ai_response'):
                self.core.orchestrator.set_ai_response(self._last_response_text)
            
            def run_with_agents():
                result = self.core.orchestrator.execute_development_cycle(
                    request=self._last_user_message if hasattr(self, '_last_user_message') else "کدنویسی",
                    code=code,
                    ai_response=self._last_response_text
                )
                self.root.after(0, lambda: self._show_agent_result(result))
            
            import threading
            threading.Thread(target=run_with_agents, daemon=True).start()
        
        elif hasattr(self.core, 'code_executor'):
            if not code:
                self._add_system_message("⚠️ کدی برای اجرا یافت نشد.")
                return
            
            self._add_system_message("⏳ در حال اجرای کد...")
            
            def run():
                result = self.core.code_executor.execute_code(code)
                self.root.after(0, lambda: self._show_execution_result(result))
            
            import threading
            threading.Thread(target=run, daemon=True).start()
        else:
            self._add_system_message("⚠️ سیستم اجرای کد فعال نیست.")
    
    def _show_execution_result(self, result: dict):
        """نمایش نتیجه اجرای کد"""
        if result["success"]:
            output = result["output"].strip()
            if output:
                self._add_system_message(f"✅ **خروجی اجرا:**\n```\n{output}\n```")
            else:
                self._add_system_message("✅ کد با موفقیت اجرا شد (بدون خروجی)")
            
            if result.get("file_saved"):
                self._add_system_message(f"📁 فایل ذخیره شد: `{result['file_saved']}`")
        else:
            error = result["error"].strip()
            self._add_system_message(f"❌ **خطا در اجرا:**\n```\n{error}\n```")
        
        self._add_system_message(f"⏱️ زمان اجرا: {result['execution_time']:.2f} ثانیه")
    
    def _show_agent_result(self, result: dict):
        """نمایش نتیجه اجرای Agentها با ذخیره خودکار فایل"""
        if result.get("success", False):
            self._add_system_message(f"✅ **چرخه توسعه با موفقیت کامل شد!**")
            self._add_system_message(f"📊 تعداد تکرار: {result.get('iterations', 1)}")
            
            final_code = result.get("final_code")
            if final_code:
                try:
                    workspace_dir = "workspace"
                    os.makedirs(workspace_dir, exist_ok=True)
                    
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"generated_code_{timestamp}.py"
                    filepath = os.path.join(workspace_dir, filename)
                    
                    with open(filepath, "w", encoding="utf-8") as f:
                        f.write(final_code)
                    
                    self._add_system_message(f"📁 کد نهایی ذخیره شد: `{filepath}`")
                except Exception as e:
                    self._add_system_message(f"⚠️ خطا در ذخیره فایل: {e}")
            
            if result.get("review"):
                review = result["review"]
                self._add_system_message(f"⭐ امتیاز بازبینی: {review.get('score', 0)}/100")
                
                if review.get("strengths"):
                    strengths_text = "\n".join([f"  • {s}" for s in review["strengths"]])
                    self._add_system_message(f"💪 **نقاط قوت:**\n{strengths_text}")
                
                if review.get("suggestions"):
                    suggestions_text = "\n".join([f"  • {s}" for s in review["suggestions"][:3]])
                    self._add_system_message(f"📌 **پیشنهادات:**\n{suggestions_text}")
        else:
            self._add_system_message(f"❌ چرخه توسعه با خطا مواجه شد")
            
            if result.get("errors"):
                errors_text = "\n".join([f"  • {e}" for e in result["errors"][:3]])
                self._add_system_message(f"📋 خطاها:\n{errors_text}")

    def _setup_history_tab(self):
        """ساخت تب تاریخچه"""
        self.history_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        ctk.CTkLabel(
            self.history_frame, 
            text="📜 تاریخچه گفتگوها", 
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(pady=20)
        
        ctk.CTkLabel(
            self.history_frame, 
            text="در حال توسعه...", 
            font=ctk.CTkFont(size=12),
            text_color="#888888"
        ).pack()
    
    def _setup_settings_tab(self):
        """ساخت تب تنظیمات پیشرفته با تمام قابلیت‌ها"""
        self.settings_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        # عنوان اصلی
        ctk.CTkLabel(
            self.settings_frame, 
            text="⚙️ تنظیمات پیشرفته NEXUS", 
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=15)
        
        # ========== ایجاد Notebook (زیر-تب‌ها) ==========
        tabview = ctk.CTkTabview(self.settings_frame)
        tabview.pack(fill="both", expand=True, padx=15, pady=10)
        
        # اضافه کردن زیر-تب‌ها
        tabview.add("📡 Provider")
        tabview.add("🧠 مدل‌ها")
        tabview.add("🎨 ظاهر")
        tabview.add("🔒 امنیت")
        tabview.add("📊 آمار")
        tabview.add("💾 پشتیبان")
        tabview.add("🧪 توسعه")
        
        # ========== تب 1: Provider ==========
        provider_tab = tabview.tab("📡 Provider")
        
        # انتخاب نوع provider
        ctk.CTkLabel(provider_tab, text="ارائه‌دهنده هوش مصنوعی", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        self.provider_var = ctk.StringVar(value=self.settings_manager.get("ai.provider", "gapapi"))
        
        provider_frame = ctk.CTkFrame(provider_tab)
        provider_frame.pack(fill="x", padx=15, pady=5)
        
        providers = [
            ("🌐 GapAPI (ابر - آنلاین)", "gapapi"),
            ("🦙 Ollama (محلی - آفلاین)", "ollama"),
            ("🧠 DeepSeek (ابر - آنلاین)", "deepseek"),
            ("🤖 Claude (ابر - آنلاین)", "claude")
        ]
        
        for text, value in providers:
            rb = ctk.CTkRadioButton(
                provider_frame, text=text, variable=self.provider_var, 
                value=value, command=self._on_provider_changed
            )
            rb.pack(anchor="w", padx=15, pady=5)
        
        # ========== تست اتصال خودکار ==========
        ctk.CTkLabel(provider_tab, text="⚡ تست اتصال", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=(20, 10))
        
        self.connection_status_text = ctk.CTkTextbox(provider_tab, height=100, font=ctk.CTkFont(size=12))
        self.connection_status_text.pack(fill="x", padx=15, pady=5)
        
        ctk.CTkButton(provider_tab, text="🔄 تست همه اتصال‌ها", command=self._test_all_connections, width=200).pack(anchor="w", padx=15, pady=5)
        
        # انتخاب خودکار هوشمند
        self.auto_select_var = tk.BooleanVar(value=self.settings_manager.get("ai.auto_select", False))
        auto_check = ctk.CTkCheckBox(
            provider_tab, text="🤖 انتخاب خودکار هوشمند (AI بهترین provider را انتخاب می‌کند)", 
            variable=self.auto_select_var, command=self._on_auto_select_changed
        )
        auto_check.pack(anchor="w", padx=15, pady=10)
        
        # ========== تب 2: مدل‌ها ==========
        models_tab = tabview.tab("🧠 مدل‌ها")
        
        ctk.CTkLabel(models_tab, text="مدل‌های نصب شده", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        self.models_listbox = tk.Listbox(models_tab, height=6, bg="#1e1e1e", fg="white", font=("Segoe UI", 11))
        self.models_listbox.pack(fill="x", padx=15, pady=5)
        
        # وضعیت Ollama
        ollama_frame = ctk.CTkFrame(models_tab)
        ollama_frame.pack(fill="x", padx=15, pady=10)
        
        self.ollama_status_label = ctk.CTkLabel(ollama_frame, text="🦙 وضعیت Ollama: در حال بررسی...", font=ctk.CTkFont(size=13))
        self.ollama_status_label.pack(anchor="w")
        
        btn_frame = ctk.CTkFrame(ollama_frame)
        btn_frame.pack(fill="x", pady=10)
        
        self.install_ollama_btn = ctk.CTkButton(btn_frame, text="📥 نصب Ollama", command=self._install_ollama, width=120, fg_color="#2d6a4f")
        self.install_ollama_btn.pack(side="left", padx=5)
        
        self.download_model_btn = ctk.CTkButton(btn_frame, text="📥 دانلود مدل (qwen2.5-coder)", command=self._download_model, width=200, fg_color="#1f6feb")
        self.download_model_btn.pack(side="left", padx=5)
        
        self.start_ollama_btn = ctk.CTkButton(btn_frame, text="▶️ راه‌اندازی سرور", command=self._start_ollama, width=120)
        self.start_ollama_btn.pack(side="left", padx=5)
        
        # نوار پیشرفت دانلود
        self.progress_bar = ctk.CTkProgressBar(ollama_frame, width=400)
        self.progress_bar.pack(pady=10)
        self.progress_bar.set(0)
        
        self.progress_label = ctk.CTkLabel(ollama_frame, text="")
        self.progress_label.pack()
        
        # ========== تب 3: ظاهر ==========
        appearance_tab = tabview.tab("🎨 ظاهر")
        
        ctk.CTkLabel(appearance_tab, text="🎨 تنظیمات ظاهری", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        # تم
        ctk.CTkLabel(appearance_tab, text="تم برنامه:").pack(anchor="w", padx=15)
        self.theme_var = ctk.StringVar(value=self.settings_manager.get("ui.theme", "dark"))
        theme_combo = ctk.CTkComboBox(appearance_tab, values=["dark", "light"], variable=self.theme_var, command=self._on_theme_changed, width=150)
        theme_combo.pack(anchor="w", padx=15, pady=5)
        
        # فونت
        ctk.CTkLabel(appearance_tab, text="سایز فونت:").pack(anchor="w", padx=15, pady=(10, 0))
        self.font_size_var = tk.IntVar(value=self.settings_manager.get("ui.font_size", 12))
        font_slider = ctk.CTkSlider(appearance_tab, from_=8, to=20, variable=self.font_size_var, command=self._on_font_size_changed, width=300)
        font_slider.pack(anchor="w", padx=15, pady=5)
        self.font_size_label = ctk.CTkLabel(appearance_tab, text=f"سایز فعلی: {self.font_size_var.get()}")
        self.font_size_label.pack(anchor="w", padx=15)
        
        # ========== تب 4: امنیت ==========
        security_tab = tabview.tab("🔒 امنیت")
        
        ctk.CTkLabel(security_tab, text="🔒 تنظیمات امنیتی", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        # رمزگذاری کلیدهای API
        self.encrypt_keys_var = tk.BooleanVar(value=self.settings_manager.get("security.encrypt_keys", True))
        encrypt_check = ctk.CTkCheckBox(security_tab, text="🔐 رمزگذاری کلیدهای API", variable=self.encrypt_keys_var)
        encrypt_check.pack(anchor="w", padx=15, pady=5)
        
        # قفل برنامه
        self.lock_app_var = tk.BooleanVar(value=self.settings_manager.get("security.lock_app", False))
        lock_check = ctk.CTkCheckBox(security_tab, text="🔒 قفل برنامه با رمز عبور", variable=self.lock_app_var)
        lock_check.pack(anchor="w", padx=15, pady=5)
        
        # حالت مهمان
        self.guest_mode_var = tk.BooleanVar(value=self.settings_manager.get("security.guest_mode", False))
        guest_check = ctk.CTkCheckBox(security_tab, text="👤 حالت مهمان (عدم ذخیره تاریخچه)", variable=self.guest_mode_var)
        guest_check.pack(anchor="w", padx=15, pady=5)
        
        # ========== تب 5: آمار ==========
        stats_tab = tabview.tab("📊 آمار")
        
        ctk.CTkLabel(stats_tab, text="📊 آمار و عملکرد", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        self.stats_text = ctk.CTkTextbox(stats_tab, height=200, font=ctk.CTkFont(size=12))
        self.stats_text.pack(fill="both", expand=True, padx=15, pady=10)
        
        ctk.CTkButton(stats_tab, text="🔄 به‌روزرسانی آمار", command=self._update_stats_display, width=200).pack(pady=10)
        
        # ========== تب 6: پشتیبان ==========
        backup_tab = tabview.tab("💾 پشتیبان")
        
        ctk.CTkLabel(backup_tab, text="💾 پشتیبان‌گیری و بازیابی", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        ctk.CTkButton(backup_tab, text="💾 ایجاد پشتیبان", command=self._create_backup, width=200).pack(pady=5)
        ctk.CTkButton(backup_tab, text="🔄 بازیابی از پشتیبان", command=self._restore_backup, width=200).pack(pady=5)
        
        # ========== تب 7: توسعه ==========
        dev_tab = tabview.tab("🧪 توسعه")
        
        ctk.CTkLabel(dev_tab, text="🧪 حالت توسعه‌دهنده", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        # نمایش لاگ لحظه‌ای
        self.dev_log_text = ctk.CTkTextbox(dev_tab, height=150, font=ctk.CTkFont(size=10))
        self.dev_log_text.pack(fill="x", padx=15, pady=10)
        
        ctk.CTkButton(dev_tab, text="🧪 اجرای تست‌های خودکار", command=self._run_auto_tests, width=200).pack(pady=5)
        ctk.CTkButton(dev_tab, text="📋 نمایش درخواست‌های API", command=self._show_api_logs, width=200).pack(pady=5)
        
        # دکمه ذخیره کلی
        save_btn = ctk.CTkButton(self.settings_frame, text="💾 ذخیره همه تنظیمات", command=self.save_all_settings, width=200, height=40)
        save_btn.pack(pady=20)
        
        # بررسی اولیه وضعیت
        self.root.after(1000, self._check_ollama_status)
        self.root.after(2000, self._update_stats_display)
    
    def _setup_model_manager_tab(self):
        """ساخت تب مدیریت مدل‌ها"""
        self.model_manager_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        # ایجاد دکمه در پنل چپ
        btn = ctk.CTkButton(
            self.plugins_buttons_frame,
            text="🤖 مدیریت مدل",
            command=lambda: self._show_tab("model_manager"),
            height=35,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color="#2d2d3d",
            anchor="w"
        )
        btn.pack(fill="x", pady=2)
        
        self.extra_tabs["model_manager"] = {
            "button": btn,
            "frame": self.model_manager_frame,
            "title": "مدیریت مدل‌های هوش مصنوعی"
        }
        
        model_manager = ModelManagerTab(self.model_manager_frame, self.core)
        model_manager.get_frame().pack(fill="both", expand=True)
        
        # ذخیره دکمه برای تغییر ظاهر
        if not hasattr(self, '_tab_buttons'):
            self._tab_buttons = {}
        self._tab_buttons["model_manager"] = btn
    
    # ====================== متدهای کمکی ======================
    
    def _on_provider_changed(self):
        """تغییر provider"""
        provider = self.provider_var.get()
        self.settings_manager.set("ai.provider", provider)
        self._add_system_message(f"📡 ارائه‌دهنده به {provider} تغییر کرد")
    
    def _on_auto_select_changed(self):
        """تغییر حالت انتخاب خودکار"""
        self.settings_manager.set("ai.auto_select", self.auto_select_var.get())
    
    def _test_all_connections(self):
        """تست اتصال همه providerها"""
        self.connection_status_text.delete("1.0", "end")
        self.connection_status_text.insert("end", "🔄 در حال تست اتصال‌ها...\n\n")
        
        def test():
            results = []
            # تست GapAPI
            if hasattr(self.core, 'settings_manager'):
                api_key = self.core.settings_manager.get_secret("gapapi_key")
                if api_key:
                    results.append("✅ GapAPI: کلید API وجود دارد")
                else:
                    results.append("❌ GapAPI: کلید API وارد نشده")
            
            # تست Ollama
            if hasattr(self.core, 'ollama_manager'):
                if self.core.ollama_manager.is_running():
                    results.append("✅ Ollama: سرور در حال اجرا است")
                elif self.core.ollama_manager.is_installed():
                    results.append("⚠️ Ollama: نصب شده ولی در حال اجرا نیست")
                else:
                    results.append("❌ Ollama: نصب نشده")
            
            self.root.after(0, lambda: self._update_connection_status(results))
        
        threading.Thread(target=test, daemon=True).start()
    
    def _update_connection_status(self, results):
        """به‌روزرسانی وضعیت اتصال"""
        self.connection_status_text.delete("1.0", "end")
        for r in results:
            self.connection_status_text.insert("end", r + "\n")
    
    def _check_ollama_status(self):
        """بررسی وضعیت Ollama"""
        if hasattr(self.core, 'ollama_manager') and self.core.ollama_manager:
            status = self.core.ollama_manager.get_status()
            
            if status.get("installed") and status.get("running"):
                self.ollama_status_label.configure(text="🟢 وضعیت Ollama: نصب شده و در حال اجرا", text_color="#2d6a4f")
                self.install_ollama_btn.configure(state="disabled")
                self.start_ollama_btn.configure(state="disabled")
            elif status.get("installed"):
                self.ollama_status_label.configure(text="🟡 وضعیت Ollama: نصب شده ولی در حال اجرا نیست", text_color="#e9c46a")
                self.install_ollama_btn.configure(state="disabled")
                self.start_ollama_btn.configure(state="normal")
            else:
                self.ollama_status_label.configure(text="🔴 وضعیت Ollama: نصب نشده", text_color="#d62828")
                self.install_ollama_btn.configure(state="normal")
                self.start_ollama_btn.configure(state="disabled")
            
            # به‌روزرسانی لیست مدل‌ها
            self._update_models_list()
    
    def _update_models_list(self):
        """به‌روزرسانی لیست مدل‌ها"""
        self.models_listbox.delete(0, "end")
        
        if hasattr(self.core, 'ollama_manager') and self.core.ollama_manager:
            models = self.core.ollama_manager.get_installed_models()
            if models:
                for m in models:
                    self.models_listbox.insert("end", f"🦙 {m}")
            else:
                self.models_listbox.insert("end", "هیچ مدلی نصب نشده است")
        
        # اضافه کردن مدل‌های GapAPI
        self.models_listbox.insert("end", "🌐 gpt-4o (GapAPI)")
        self.models_listbox.insert("end", "🌐 gpt-3.5-turbo (GapAPI)")
        self.models_listbox.insert("end", "🌐 gemini-2.5-pro (GapAPI)")
    
    def _install_ollama(self):
        """نصب Ollama"""
        import threading
        self._add_system_message("📥 شروع نصب Ollama...")
        self.progress_label.configure(text="در حال دانلود Ollama...")
        
        def install():
            if hasattr(self.core, 'ollama_manager') and self.core.ollama_manager:
                success = self.core.ollama_manager._download_ollama()
                if success:
                    self.root.after(0, lambda: self._add_system_message("✅ Ollama با موفقیت نصب شد!"))
                    self.progress_label.configure(text="نصب کامل شد!")
                    self.root.after(0, self._check_ollama_status)
                else:
                    self.root.after(0, lambda: self._add_system_message("❌ خطا در نصب Ollama"))
                    self.progress_label.configure(text="خطا در نصب")
        
        threading.Thread(target=install, daemon=True).start()
    
    def _download_model(self):
        """دانلود مدل"""
        import threading
        self._add_system_message("📥 شروع دانلود مدل (حدود 1GB)...")
        self.progress_label.configure(text="در حال دانلود مدل...")
        
        def download():
            if hasattr(self.core, 'ollama_manager') and self.core.ollama_manager:
                success = self.core.ollama_manager._pull_model("qwen2.5-coder:1.5b")
                if success:
                    self.root.after(0, lambda: self._add_system_message("✅ مدل با موفقیت دانلود شد!"))
                    self.progress_label.configure(text="دانلود کامل شد!")
                    self.root.after(0, self._update_models_list)
                else:
                    self.root.after(0, lambda: self._add_system_message("❌ خطا در دانلود مدل"))
                    self.progress_label.configure(text="خطا در دانلود")
        
        threading.Thread(target=download, daemon=True).start()
    
    def _start_ollama(self):
        """راه‌اندازی سرور Ollama"""
        if hasattr(self.core, 'ollama_manager') and self.core.ollama_manager:
            if self.core.ollama_manager.start_server():
                self._add_system_message("✅ سرور Ollama راه‌اندازی شد!")
                self._check_ollama_status()
            else:
                self._add_system_message("❌ خطا در راه‌اندازی سرور Ollama")
    
    def _on_theme_changed(self, choice):
        """تغییر تم"""
        ctk.set_appearance_mode(choice)
        self.settings_manager.set("ui.theme", choice)
    
    def _on_font_size_changed(self, value):
        """تغییر سایز فونت"""
        self.font_size = int(value)
        self.font_size_label.configure(text=f"سایز فعلی: {self.font_size}")
        self.chat_display.configure(font=(self.font_family, self.font_size))
        self.settings_manager.set("ui.font_size", self.font_size)
    
    def _update_stats_display(self):
        """به‌روزرسانی نمایش آمار"""
        stats = self.core.get_status() if hasattr(self.core, 'get_status') else {}
        
        stats_text = f"""
📊 آمار سیستم NEXUS:

┌─────────────────────────────────────────────────────────────┐
│  🚀 زمان اجرا: {stats.get('uptime', 'نامشخص')}
│  🧠 حافظه مصرفی: {self.core.stats.get('peak_memory_mb', 0):.1f} MB
│  💬 کل درخواست‌ها: {self.core.stats.get('total_queries', 0)}
│  📝 کدهای تولید شده: {self.core.stats.get('total_code_generations', 0)}
│  🔌 پلاگین‌های فعال: {stats.get('plugins', 0)}
│  🌙 بازتاب‌های روزانه: {self.core.stats.get('total_reflections', 0)}
│  ❌ خطاها: {self.core.stats.get('total_errors', 0)}
└─────────────────────────────────────────────────────────────┘
"""
        self.stats_text.delete("1.0", "end")
        self.stats_text.insert("1.0", stats_text)
    
    def _create_backup(self):
        """ایجاد پشتیبان"""
        import shutil
        import zipfile
        from datetime import datetime
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"nexus_backup_{timestamp}.zip"
        
        try:
            with zipfile.ZipFile(backup_name, 'w') as backup:
                # پشتیبان از تنظیمات
                if os.path.exists("config/settings.json"):
                    backup.write("config/settings.json")
                # پشتیبان از حافظه
                if os.path.exists("data/memories"):
                    for root, dirs, files in os.walk("data/memories"):
                        for file in files:
                            backup.write(os.path.join(root, file))
            
            self._add_system_message(f"✅ پشتیبان با موفقیت ایجاد شد: {backup_name}")
        except Exception as e:
            self._add_system_message(f"❌ خطا در ایجاد پشتیبان: {e}")
    
    def _restore_backup(self):
        """بازیابی از پشتیبان"""
        file_path = filedialog.askopenfilename(
            title="انتخاب فایل پشتیبان",
            filetypes=[("Zip files", "*.zip")]
        )
        if file_path:
            # TODO: پیاده‌سازی بازیابی
            self._add_system_message("🔄 قابلیت بازیابی در حال توسعه است")
    
    def _run_auto_tests(self):
        """اجرای تست‌های خودکار"""
        self._add_system_message("🧪 اجرای تست‌های خودکار...")
        # TODO: پیاده‌سازی تست‌های خودکار
    
    def _show_api_logs(self):
        """نمایش لاگ‌های API"""
        self._add_system_message("📋 نمایش لاگ‌های API در حال توسعه است")
    
    def save_all_settings(self):
        """ذخیره همه تنظیمات"""
        self.settings_manager.set("ai.provider", self.provider_var.get())
        self.settings_manager.set("ai.auto_select", self.auto_select_var.get())
        self.settings_manager.set("ui.theme", self.theme_var.get())
        self.settings_manager.set("ui.font_size", self.font_size_var.get())
        self.settings_manager.set("security.encrypt_keys", self.encrypt_keys_var.get())
        self.settings_manager.set("security.lock_app", self.lock_app_var.get())
        self.settings_manager.set("security.guest_mode", self.guest_mode_var.get())
        self.settings_manager.save()
        
        self._add_system_message("✅ همه تنظیمات ذخیره شد!")
    
    def _show_tab(self, tab_id: str):
        """نمایش تب انتخاب شده"""
        self.current_tab_id = tab_id
        
        for tid, btn in getattr(self, '_tab_buttons', {}).items():
            if tid == tab_id:
                btn.configure(fg_color="#2d2d3d")
            else:
                btn.configure(fg_color="transparent")
        
        for widget in self.content_stack.winfo_children():
            widget.pack_forget()
        
        if tab_id == "chat":
            self.chat_frame.pack(fill="both", expand=True)
            self.tab_title_label.configure(text="💬 گفتگوی هوشمند")
        elif tab_id == "history":
            self.history_frame.pack(fill="both", expand=True)
            self.tab_title_label.configure(text="📜 تاریخچه گفتگوها")
        elif tab_id == "settings":
            self.settings_frame.pack(fill="both", expand=True)
            self.tab_title_label.configure(text="⚙️ تنظیمات برنامه")
        elif tab_id in self.extra_tabs:
            self.extra_tabs[tab_id]["frame"].pack(fill="both", expand=True)
            self.tab_title_label.configure(text=self.extra_tabs[tab_id]["title"])
    
    def _setup_event_handlers(self):
        """اتصال رویدادهای برنامه به event_bus"""
        self.event_bus.on("ai.response", self._on_ai_response)
        self.event_bus.on("ai.error", self._on_ai_error)
        self.event_bus.on("plugin.loaded", self._on_plugin_loaded)
    
    def _on_ai_response(self, data):
        """دریافت پاسخ از هوش مصنوعی با جلوگیری از تکرار"""
        
        response_text = data.get("response", "").strip()
        
        if "```python" in response_text or "```" in response_text:
            if hasattr(self.core, 'record_code_written'):
                self.core.record_code_written(
                    code=response_text,
                    task=self._last_user_message if hasattr(self, '_last_user_message') else "unknown",
                    success=True
                )
        
        if hasattr(self, '_last_response_text') and self._last_response_text == response_text:
            self._log("Duplicate response ignored", "WARNING")
            self.is_processing = False
            self.send_btn.configure(state="normal", text="📤 ارسال")
            self.status_indicator.configure(text="🟢")
            self.status_label.configure(text="آماده")
            return
        
        self._last_response_text = response_text
        
        self.root.after(0, lambda: self._add_message("دستیار", response_text, "assistant"))
        
        self.is_processing = False
        self.send_btn.configure(state="normal", text="📤 ارسال")
        self.status_indicator.configure(text="🟢")
        self.status_label.configure(text="آماده")
    
    def _on_ai_error(self, data):
        """دریافت خطا از هوش مصنوعی"""
        if hasattr(self.core, 'memory') and self.core.memory:
            self.core.memory.episodic.remember_error(
                error_type="ai_error",
                error_message=data.get("error", "Unknown error"),
                context={"chat_id": self.current_chat_id}
            )
        
        self.root.after(0, lambda: self._add_system_message(f"❌ خطا: {data['error']}"))
        self.is_processing = False
        self.send_btn.configure(state="normal", text="📤 ارسال")
        self.status_indicator.configure(text="🔴")
        self.status_label.configure(text="خطا")
    
    def _on_plugin_loaded(self, data):
        """وقتی پلاگین جدید بارگذاری شد"""
        plugin_id = data.get("plugin_id")
        self._log(f"Plugin loaded event received: {plugin_id}", "DEBUG")
    
    def _add_message(self, sender: str, message: str, msg_type: str):
        """اضافه کردن پیام به نمایشگر چت"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        if msg_type == "user":
            self.chat_display.insert("end", f"[{timestamp}] 👤 {sender}:\n", msg_type)
            self.chat_display.insert("end", f"{message}\n\n", msg_type)
            self.conversation_history.append({"user": message, "assistant": ""})
        elif msg_type == "assistant":
            self.chat_display.insert("end", f"[{timestamp}] 🤖 {sender}:\n", msg_type)
            self.chat_display.insert("end", f"{message}\n\n", msg_type)
            if self.conversation_history:
                self.conversation_history[-1]["assistant"] = message
            self.last_response = message
        else:
            self.chat_display.insert("end", f"[{timestamp}] {message}\n\n", msg_type)
        
        self.chat_display.see("end")
    
    def _add_system_message(self, message: str):
        """اضافه کردن پیام سیستمی"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_display.insert("end", f"[{timestamp}] 💡 {message}\n\n", "system")
        self.chat_display.see("end")
    
    def _log(self, message: str, level: str = "INFO"):
        """ثبت لاگ"""
        if self.core:
            self.core.log(message, level)
        else:
            print(f"[{level}] {message}")
    
    def _paste_with_encoding(self, event):
        """پشتیبانی از کپی/پیست متن ترکیبی انگلیسی+فارسی"""
        try:
            text = self.root.clipboard_get()
            if text:
                text = text.replace('\r\n', '\n').replace('\r', '\n')
                try:
                    text = text.encode('latin1').decode('utf-8')
                except:
                    try:
                        text = text.encode('cp1252').decode('utf-8')
                    except:
                        pass
                self.input_text.insert("insert", text)
            return "break"
        except Exception as e:
            self._log(f"Paste error: {e}", "DEBUG")
            return None
    
    def _force_paste(self):
        """اجبار به چسباندن متن با encoding صحیح"""
        try:
            text = self.root.clipboard_get()
            if text:
                text = text.encode('utf-8', errors='ignore').decode('utf-8')
                self.input_text.insert("insert", text)
        except:
            pass
    
    # ========== متدهای عمومی ==========
    
    def add_tab(self, tab_id: str, tab_title: str, widget_factory: Callable):
        """اضافه کردن تب جدید به برنامه (توسط پلاگین‌ها)"""
        if tab_id in self.extra_tabs:
            self._log(f"Tab {tab_id} already exists", "WARNING")
            return
        
        btn = ctk.CTkButton(
            self.plugins_buttons_frame,
            text=tab_title,
            command=lambda: self._show_tab(tab_id),
            height=35,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color="#2d2d3d",
            anchor="w"
        )
        btn.pack(fill="x", pady=2)
        
        frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        if widget_factory:
            widget_factory(frame)
        
        self.extra_tabs[tab_id] = {
            "button": btn,
            "frame": frame,
            "title": tab_title
        }
        
        if not hasattr(self, '_tab_buttons'):
            self._tab_buttons = {}
        self._tab_buttons[tab_id] = btn
        
        self._log(f"Added tab: {tab_title} ({tab_id})", "INFO")
    
    def remove_tab(self, tab_id: str):
        """حذف یک تب"""
        if tab_id not in self.extra_tabs:
            return
        
        tab = self.extra_tabs[tab_id]
        tab["button"].destroy()
        tab["frame"].destroy()
        del self.extra_tabs[tab_id]
        
        if tab_id in self._tab_buttons:
            del self._tab_buttons[tab_id]
        
        self._log(f"Removed tab: {tab_id}", "INFO")
    
    # ========== متدهای چت ==========
    
    def send_message(self):
        """ارسال پیام به هوش مصنوعی با جلوگیری از تکرار"""
        
        if self.is_processing:
            self._add_system_message("⏳ لطفاً صبر کنید، درخواست قبلی در حال پردازش است...")
            return
        
        user_message = self.input_text.get("1.0", "end-1c").strip()
        if not user_message:
            self._add_system_message("⚠️ لطفاً متنی وارد کنید.")
            return
        
        if hasattr(self, '_last_user_message') and self._last_user_message == user_message:
            self._add_system_message("⚠️ این پیام قبلاً ارسال شده است.")
            return
        
        self._last_user_message = user_message
        
        api_key = self.settings_manager.get_secret("gapapi_key")
        if not api_key:
            self._add_system_message("⚠️ لطفاً ابتدا کلید API را در تنظیمات وارد کنید.")
            self._show_tab("settings")
            return
        
        self._add_message("شما", user_message, "user")
        self.input_text.delete("1.0", "end")
        
        self.is_processing = True
        self.send_btn.configure(state="disabled", text="🔄 در حال ارسال...")
        self.status_indicator.configure(text="🟡")
        self.status_label.configure(text="در حال پردازش...")
        
        self.event_bus.emit("user.message", {
            "text": user_message,
            "history": self.conversation_history
        })
    
    def clear_chat_display(self):
        """پاک کردن صفحه چت"""
        self.chat_display.delete("1.0", "end")
        self.conversation_history = []
        self.last_response = ""
        self._last_response_text = None
        self._last_user_message = None
        self._add_system_message("🗑️ تاریخچه چت پاک شد.")
    
    def new_chat(self):
        """شروع چت جدید"""
        self.clear_chat_display()
        self._add_system_message("✨ گفتگوی جدید شروع شد. سوال خود را بپرسید! 🚀")
    
    # ========== متدهای تنظیمات ==========
    
    def toggle_theme(self):
        """تغییر تم (روشن/تاریک)"""
        current = ctk.get_appearance_mode()
        new_theme = "Light" if current == "Dark" else "Dark"
        ctk.set_appearance_mode(new_theme)
        self.settings_manager.set("ui.theme", new_theme.lower())
        self._add_system_message(f"🎨 تم به {new_theme} تغییر کرد.")
    
    def increase_font(self):
        """افزایش سایز فونت"""
        self.font_size = min(self.font_size + 1, 20)
        self.chat_display.configure(font=(self.font_family, self.font_size))
        self._update_chat_tags()
        self._add_system_message(f"🔠 سایز فونت: {self.font_size}")
    
    def decrease_font(self):
        """کاهش سایز فونت"""
        self.font_size = max(self.font_size - 1, 8)
        self.chat_display.configure(font=(self.font_family, self.font_size))
        self._update_chat_tags()
        self._add_system_message(f"🔠 سایز فونت: {self.font_size}")
    
    def _update_chat_tags(self):
        """به‌روزرسانی تگ‌های چت با فونت جدید"""
        self.chat_display.tag_config("user", font=(self.font_family, self.font_size, "bold"))
        self.chat_display.tag_config("assistant", font=(self.font_family, self.font_size))
        self.chat_display.tag_config("system", font=(self.font_family, self.font_size-2, "italic"))
    
    def show_settings_tab(self):
        """نمایش تب تنظیمات"""
        self._show_tab("settings")
    
    def open_workspace(self):
        """باز کردن پوشه workspace"""
        workspace_path = self.settings_manager.get("workspace.default_path", "")
        if os.path.exists(workspace_path):
            os.startfile(workspace_path)
        else:
            self._add_system_message(f"⚠️ پوشه workspace پیدا نشد: {workspace_path}")
    
    def show_documentation(self):
        """نمایش مستندات"""
        self._add_system_message("📖 مستندات در حال توسعه...")
    
    def show_about(self):
        """نمایش درباره برنامه"""
        about_text = f"""AI Agent Platform
نسخه {self.core.version}

یک پلتفرم هوشمند برای ساخت و مدیریت Agentهای هوش مصنوعی.

✅ قابلیت کپی:
• کپی متن انتخابی با راست کلیک
• کپی آخرین پاسخ
• کپی کل چت
• ذخیره مکالمه در فایل

⌨️ کلیدهای میانبر:
• Enter: ارسال پیام
• Shift+Enter: خط جدید
• Ctrl+C: کپی متن انتخاب شده
• Ctrl+V: چسباندن متن

🧠 قابلیت حافظه:
• ذخیره تجربیات کدنویسی
• یادگیری از خطاها
• آمار حافظه در منوی File

توسعه یافته با ❤️ برای کاربران حرفه‌ای
"""
        messagebox.showinfo("درباره برنامه", about_text)
    
    def on_closing(self):
        """وقتی پنجره بسته می‌شود"""
        if messagebox.askokcancel("خروج", "آیا از خروج از برنامه مطمئن هستید?"):
            try:
                if hasattr(self.core, 'daily_reflection'):
                    try:
                        self.core.daily_reflection()
                    except Exception as e:
                        self._log(f"Error in daily reflection: {e}", "WARNING")
            except Exception as e:
                self._log(f"Error during shutdown: {e}", "WARNING")
            
            try:
                self.core.shutdown()
            except Exception as e:
                self._log(f"Error in core shutdown: {e}", "WARNING")
            
            try:
                self.root.destroy()
            except:
                pass
    
    def run(self):
        """اجرای حلقه اصلی UI"""
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()