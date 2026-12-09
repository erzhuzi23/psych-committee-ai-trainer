import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox # 用于显示错误弹窗
from threading import Thread
import queue
from core.app_controller import AppController # 导入控制器
from core.config_manager import DEFAULT_CONFIG # 导入默认配置结构
from typing import List, Dict, Callable, Any, Optional # Add Any and Optional
import webbrowser # 用于打开 DeepSeek 链接

# --- 外观设置 (可选) ---
ctk.set_appearance_mode("System")  # Modes: "System" (default), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (default), "green", "dark-blue"

# --- 场景选择对话框 ---
class ScenarioSelectionDialog(ctk.CTkToplevel):
    def __init__(self, parent, scenarios: List[Dict[str, str]], callback: Callable[[str], None]):
        super().__init__(parent)
        self.title("选择模拟场景")
        # 调整大小以适应内容，设置最小尺寸
        self.geometry("450x350")
        self.minsize(400, 300)
        self.callback = callback
        self.selected_scenario_id = None

        # 使窗口成为模态窗口，阻止与父窗口交互
        self.grab_set()
        self.transient(parent) # 依附于父窗口

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        label = ctk.CTkLabel(self, text="请选择一个场景开始训练:", font=ctk.CTkFont(size=14, weight="bold"))
        label.grid(row=0, column=0, padx=20, pady=(20, 10))

        scrollable_frame = ctk.CTkScrollableFrame(self, label_text="可用场景")
        scrollable_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        scrollable_frame.grid_columnconfigure(0, weight=1) # 让按钮宽度自适应

        if not scenarios:
             no_scenario_label = ctk.CTkLabel(scrollable_frame, text="错误：未找到任何场景文件！")
             no_scenario_label.grid(row=0, column=0, padx=10, pady=10)
        else:
            for i, scenario in enumerate(scenarios):
                button_text = f"{scenario['name']} (难度: {scenario.get('difficulty', '未知')})"
                button = ctk.CTkButton(
                    scrollable_frame,
                    text=button_text,
                    # 使用 lambda 将场景 ID 传递给选择函数
                    command=lambda s_id=scenario['id']: self.select_scenario(s_id)
                )
                button.grid(row=i, column=0, padx=10, pady=5, sticky="ew")

        cancel_button = ctk.CTkButton(self, text="取消", command=self.destroy)
        cancel_button.grid(row=2, column=0, padx=20, pady=(10, 20), sticky="e")

    def select_scenario(self, scenario_id: str):
        self.selected_scenario_id = scenario_id
        self.callback(self.selected_scenario_id) # 调用回调函数启动场景
        self.destroy() # 关闭对话框

# --- **新增**: 设置窗口 ---
class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, parent, controller: AppController):
        super().__init__(parent)
        self.controller = controller
        self.title("设置")
        self.geometry("600x300") # Adjust size as needed
        self.minsize(550, 280)

        self.grab_set() # Make modal
        self.transient(parent)

        self.grid_columnconfigure(1, weight=1) # Allow entry fields to expand

        # --- UI Elements moved here ---
        # DeepSeek 链接
        deepseek_link = ctk.CTkLabel(self, text="获取 DeepSeek API Key", text_color="lightblue", cursor="hand2", font=ctk.CTkFont(underline=True))
        deepseek_link.grid(row=0, column=0, columnspan=3, padx=10, pady=(10, 15), sticky="w")
        deepseek_link.bind("<Button-1>", lambda e: webbrowser.open_new("https://platform.deepseek.com/api_keys"))

        # Dialogue LLM Settings
        ctk.CTkLabel(self, text="主对话模型:").grid(row=1, column=0, padx=(10,5), pady=5, sticky="w")
        self.dialogue_api_key_entry = ctk.CTkEntry(self, placeholder_text="DeepSeek API Key", show="*", width=350)
        self.dialogue_api_key_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        self.dialogue_model_entry = ctk.CTkEntry(self, placeholder_text="模型名称 (e.g., deepseek-chat)", width=150)
        self.dialogue_model_entry.grid(row=1, column=2, padx=(5,10), pady=5, sticky="ew")

        # Analysis/Assessment LLM Settings
        ctk.CTkLabel(self, text="分析/评估模型:").grid(row=2, column=0, padx=(10,5), pady=5, sticky="w")
        self.analysis_api_key_entry = ctk.CTkEntry(self, placeholder_text="DeepSeek API Key", show="*", width=350)
        self.analysis_api_key_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")
        self.analysis_model_entry = ctk.CTkEntry(self, placeholder_text="模型名称 (e.g., deepseek-chat)", width=150)
        self.analysis_model_entry.grid(row=2, column=2, padx=(5,10), pady=5, sticky="ew")

        # Buttons and Status
        button_frame = ctk.CTkFrame(self, fg_color="transparent")
        button_frame.grid(row=3, column=0, columnspan=3, pady=(20, 10), sticky="ew")
        button_frame.grid_columnconfigure(2, weight=1) # Push buttons left

        self.save_button = ctk.CTkButton(button_frame, text="保存并重启提示", command=self.save_settings_action)
        self.save_button.grid(row=0, column=0, padx=(10, 5), pady=5)

        self.validate_button = ctk.CTkButton(button_frame, text="验证 API Keys", command=self.validate_keys_action)
        self.validate_button.grid(row=0, column=1, padx=5, pady=5)

        self.validation_status_label = ctk.CTkLabel(button_frame, text="", text_color="gray")
        self.validation_status_label.grid(row=0, column=2, padx=(10, 10), pady=5, sticky="w")

        # Load current settings when window opens
        self.load_settings()

    def load_settings(self):
        """Load current configuration into entry fields"""
        config = self.controller.get_current_configuration()
        dialogue_cfg = config.get("dialogue_llm", DEFAULT_CONFIG["dialogue_llm"])
        analysis_cfg = config.get("analysis_llm", DEFAULT_CONFIG["analysis_llm"])

        self.dialogue_api_key_entry.delete(0, tk.END)
        self.dialogue_api_key_entry.insert(0, dialogue_cfg.get("api_key", ""))
        self.dialogue_model_entry.delete(0, tk.END)
        self.dialogue_model_entry.insert(0, dialogue_cfg.get("model_name", ""))

        self.analysis_api_key_entry.delete(0, tk.END)
        self.analysis_api_key_entry.insert(0, analysis_cfg.get("api_key", ""))
        self.analysis_model_entry.delete(0, tk.END)
        self.analysis_model_entry.insert(0, analysis_cfg.get("model_name", ""))
        self.validation_status_label.configure(text="") # Clear validation status

    def save_settings_action(self):
        """Save the settings entered in the UI"""
        new_config = {
            "dialogue_llm": {
                "api_key": self.dialogue_api_key_entry.get().strip(),
                "model_name": self.dialogue_model_entry.get().strip(),
                "base_url": DEFAULT_CONFIG["dialogue_llm"]["base_url"]
            },
            "analysis_llm": {
                "api_key": self.analysis_api_key_entry.get().strip(),
                "model_name": self.analysis_model_entry.get().strip(),
                "base_url": DEFAULT_CONFIG["analysis_llm"]["base_url"]
            }
        }
        if self.controller.save_configuration(new_config):
             messagebox.showinfo("保存成功", "配置已保存。\n请重启应用程序以使更改生效。", parent=self) # Make messagebox child of this window
             self.destroy() # Close settings window after saving
        else:
             messagebox.showerror("保存失败", "无法保存配置文件，请查看控制台日志。", parent=self)

    def validate_keys_action(self):
        """Trigger API key validation"""
        self.validation_status_label.configure(text="正在验证...", text_color="orange")
        self.update_idletasks() # Ensure label update is visible
        # Pass the callback function to update the status label in this window
        thread = Thread(target=self.controller.validate_all_keys_thread_target,
                        args=(self.update_validation_status,), # Pass the callback method
                        daemon=True)
        thread.start()

    def update_validation_status(self, results: Dict[str, bool]):
        """Callback function to update the validation status label"""
        results_text = []
        dialogue_status = "有效" if results.get("dialogue") else "无效/失败"
        analysis_status = "有效" if results.get("analysis") else "无效/失败"
        results_text.append(f"主对话 Key: {dialogue_status}")
        results_text.append(f"分析/评估 Key: {analysis_status}")

        final_text = " | ".join(results_text)
        color = "green" if all(results.values()) else "red"
        self.validation_status_label.configure(text=final_text, text_color=color)
# --- 设置窗口结束 ---


class ChatApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("小学生心理委员 AI 培训系统")
        self.geometry("800x750") # 进一步增加高度

        # --- 界面元素 ---
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1) # **修改**: 让对话区域(现在是row 1)占据主要空间

        # **新增**: 顶部菜单/按钮栏 (未来放 Settings 按钮)
        self.top_frame = ctk.CTkFrame(self, corner_radius=0)
        self.top_frame.grid(row=0, column=0, sticky="ew")
        # TODO: 添加设置按钮到 top_frame

        app_title_label = ctk.CTkLabel(self.top_frame, text=" AI 培训系统", font=ctk.CTkFont(size=14, weight="bold"))
        app_title_label.grid(row=0, column=0, padx=10, pady=5, sticky="w")

        self.settings_button = ctk.CTkButton(self.top_frame, text="设置", width=80, command=self.open_settings_window)
        self.settings_button.grid(row=0, column=1, padx=10, pady=5, sticky="e")
        # --- 顶部框架修改结束 ---

        # --- **新增**: 对话显示容器 ---
        self.conversation_frame = ctk.CTkScrollableFrame(self)
        self.conversation_frame.grid(row=1, column=0, padx=10, pady=(5, 5), sticky="nsew")
        self.conversation_frame.grid_columnconfigure(0, weight=1) # 让内部消息能撑满宽度
        # --- 对话显示区修改结束 ---

        # --- **重做**: 心理状态显示框架 ---
        self.psych_state_frame = ctk.CTkFrame(self, corner_radius=10)
        self.psych_state_frame.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        self.psych_state_frame.grid_columnconfigure((0, 1, 2, 3), weight=1) # 让列平均分配宽度

        # 框架标题
        frame_title = ctk.CTkLabel(self.psych_state_frame, text="AI 心理状态", font=ctk.CTkFont(weight="bold"))
        frame_title.grid(row=0, column=0, columnspan=4, padx=10, pady=(5, 2), sticky="w")

        # 创建状态标签 (初始文本设为占位符)
        label_font = ctk.CTkFont(size=11)
        value_font = ctk.CTkFont(size=11, weight="bold")

        self.trust_label_title = ctk.CTkLabel(self.psych_state_frame, text="信任度:", font=label_font, anchor="e")
        self.trust_label_title.grid(row=1, column=0, padx=(10, 2), pady=1, sticky="ew")
        self.trust_label_value = ctk.CTkLabel(self.psych_state_frame, text="N/A", font=value_font, anchor="w")
        self.trust_label_value.grid(row=1, column=1, padx=(2, 10), pady=1, sticky="ew")

        self.emotion_label_title = ctk.CTkLabel(self.psych_state_frame, text="情绪状态:", font=label_font, anchor="e")
        self.emotion_label_title.grid(row=1, column=2, padx=(10, 2), pady=1, sticky="ew")
        self.emotion_label_value = ctk.CTkLabel(self.psych_state_frame, text="N/A", font=value_font, anchor="w")
        self.emotion_label_value.grid(row=1, column=3, padx=(2, 10), pady=1, sticky="ew")

        self.cognition_label_title = ctk.CTkLabel(self.psych_state_frame, text="认知状态:", font=label_font, anchor="e")
        self.cognition_label_title.grid(row=2, column=0, padx=(10, 2), pady=1, sticky="ew")
        self.cognition_label_value = ctk.CTkLabel(self.psych_state_frame, text="N/A", font=value_font, anchor="w")
        self.cognition_label_value.grid(row=2, column=1, padx=(2, 10), pady=1, sticky="ew")

        self.behavior_label_title = ctk.CTkLabel(self.psych_state_frame, text="行为倾向:", font=label_font, anchor="e")
        self.behavior_label_title.grid(row=2, column=2, padx=(10, 2), pady=1, sticky="ew")
        self.behavior_label_value = ctk.CTkLabel(self.psych_state_frame, text="N/A", font=value_font, anchor="w")
        self.behavior_label_value.grid(row=2, column=3, padx=(2, 10), pady=(1, 5), sticky="ew")
        # --- 心理状态显示结束 ---


        # 输入框和按钮的框架 (现在在 row 3)
        self.input_frame = ctk.CTkFrame(self)
        self.input_frame.grid(row=3, column=0, padx=10, pady=(5, 10), sticky="ew")
        self.input_frame.grid_columnconfigure(0, weight=1)

        # 用户输入框
        self.user_input = ctk.CTkEntry(self.input_frame, placeholder_text="在此输入你的回复...", font=("Arial", 12))
        self.user_input.grid(row=0, column=0, padx=(0, 5), pady=5, sticky="ew")
        self.user_input.bind("<Return>", self.send_message_event)

        # 发送按钮
        self.send_button = ctk.CTkButton(self.input_frame, text="发送", command=self.send_message_event, width=80)
        self.send_button.grid(row=0, column=1, padx=5, pady=5)

        # 结束按钮
        self.end_button = ctk.CTkButton(self.input_frame, text="结束对话", command=self.end_conversation_button_click, width=100)
        self.end_button.grid(row=0, column=2, padx=(5, 0), pady=5)

        # 状态栏 (现在在 row 4)
        self.status_label = ctk.CTkLabel(self, text="准备就绪", anchor="w", font=("Arial", 10))
        self.status_label.grid(row=4, column=0, padx=10, pady=(0, 5), sticky="ew")

        # --- 后端逻辑和线程管理 ---
        self.message_queue = queue.Queue()
        self.controller = AppController(self.message_queue) # 创建控制器实例
        self.ai_name = "AI" # 默认AI名字，会在开始对话时更新
        self.scenario_selection_dialog = None # 用于跟踪选择对话框
        self._settings_window = None # **新增**: 跟踪设置窗口实例

        # 在 App 启动后初始化服务
        self.after(100, self.initialize_backend)

        # 启动时开始处理消息队列
        self.after(200, self.process_message_queue) # 稍晚于初始化调用

    def initialize_backend(self):
        """在单独的线程中初始化后端服务"""
        self.add_message_bubble("系统", "正在初始化 AI 服务...")
        self.set_input_state(False) # 禁用输入直到初始化完成
        thread = Thread(target=self._initialize_services_thread, daemon=True)
        thread.start()

    def _initialize_services_thread(self):
        """初始化服务的线程目标函数"""
        if self.controller.initialize_services():
            # 初始化成功后，显示场景选择对话框 (通过主线程调用)
            self.after(0, self.show_scenario_selection) # 使用 after 确保在主线程执行 GUI 操作
        else:
            # initialize_services 内部会发送错误消息到队列
            # 让用户可以关闭窗口
            pass

    def show_scenario_selection(self):
        """显示场景选择对话框"""
        scenarios = self.controller.get_available_scenarios()
        if self.scenario_selection_dialog is None or not self.scenario_selection_dialog.winfo_exists():
            self.scenario_selection_dialog = ScenarioSelectionDialog(
                self,
                scenarios,
                self.start_selected_scenario # 将启动函数作为回调传递
            )
            self.status_label.configure(text="请选择一个场景")
        else:
            self.scenario_selection_dialog.focus() # 如果已存在则置顶

    def start_selected_scenario(self, scenario_id: str):
        """在线程中启动选定的场景"""
        self.add_message_bubble("系统", f"正在加载场景 (ID: {scenario_id})...")
        self.set_input_state(False) # 禁用输入直到场景加载完成
        thread = Thread(target=self._start_conversation_thread, args=(scenario_id,), daemon=True)
        thread.start()

    def _start_conversation_thread(self, scenario_id: str):
        """启动对话的线程目标函数"""
        if self.controller.start_conversation(scenario_id):
             self.ai_name = self.controller.ai_name
             # 初始消息和状态会通过队列发送并由 process_message_queue 处理
             # 无需在此处显式调用 set_input_state(True)，因为 initial_ai_message 消息会处理
        else:
             # 错误信息已由控制器发送
             self.after(0, lambda: self.set_input_state(True)) # 允许重试或退出

    def add_message_bubble(self, sender: str, message: str, is_user: bool = False):
        """向滚动框架中添加一个消息气泡"""
        # 确定颜色和对齐方式
        if is_user:
            bubble_color = ("#CDE4FF", "#2B5A8C") # 浅蓝/深蓝 (Light/Dark mode)
            text_color = ("black", "white")
            anchor = "e" # 用户消息靠右
            justify = "right"
            padx = (50, 10) # 左边留空，右边靠近边缘
        elif sender == "系统" or sender == "系统错误":
             bubble_color = ("#E0E0E0", "#4A4A4A") # 灰色
             text_color = ("black", "white")
             anchor = "w"
             justify = "left"
             padx = 10
        else: # AI 消息
            bubble_color = ("#F0F0F0", "#3A3A3A") # 浅灰/深灰
            text_color = ("black", "white")
            anchor = "w" # AI 消息靠左
            justify = "left"
            padx = (10, 50) # 右边留空

        # 创建气泡框架 (可选，如果只想用 Label 背景色也行)
        bubble_frame = ctk.CTkFrame(self.conversation_frame, fg_color=bubble_color, corner_radius=10)
        # 使用 anchor 控制框架在网格单元格内的对齐
        bubble_frame.grid(pady=(2, 5), padx=padx, sticky=f"n{anchor[0]}") # sticky='ne' or 'nw'

        # 发送者标签 (可选)
        sender_label_text = "你" if is_user else sender
        sender_label = ctk.CTkLabel(bubble_frame, text=sender_label_text, font=ctk.CTkFont(size=10, weight="bold"), text_color=text_color)
        sender_label.pack(anchor="nw", padx=8, pady=(4, 0)) # 放在气泡内部左上角

        # 消息内容标签
        message_label = ctk.CTkLabel(
            bubble_frame,
            text=message,
            font=ctk.CTkFont(size=12),
            wraplength=500, # 限制宽度自动换行
            justify=justify, # 文本对齐
            text_color=text_color,
            anchor="w" # 标签内容靠左开始
        )
        message_label.pack(anchor="w", padx=8, pady=(0, 6)) # 上边距小，下边距大

        # --- **修改**: 强制更新布局后延迟滚动 ---
        self.update_idletasks() # 强制更新界面布局
        # 使用 after 延迟滚动，确保布局计算完成
        self.after(20, lambda: self.conversation_frame._parent_canvas.yview_moveto(1.0))
        # --- 滚动修改结束 ---

    def send_message_event(self, event=None):
        """处理发送按钮点击或回车事件"""
        user_text = self.user_input.get().strip()
        if not user_text: # 检查是否为空
            return

        if self.controller.is_conversation_active:
            self.user_input.delete(0, tk.END)
            self.add_message_bubble("你 (心理委员)", user_text, is_user=True)
            self.set_input_state(False)
            self.status_label.configure(text="AI 正在思考...") # 明确设置思考状态
            thread = Thread(target=self.controller.process_user_message, args=(user_text,), daemon=True)
            thread.start()
        else:
            self.add_message_bubble("系统", "请先选择一个场景开始对话，或对话已结束。")

    def end_conversation_button_click(self):
        """处理结束对话按钮点击事件"""
        if not self.controller.is_conversation_active:
            self.add_message_bubble("系统", "对话尚未开始或已经结束。")
            return

        # 确认是否结束 (可选)
        # if messagebox.askyesno("确认", "确定要结束当前对话并生成报告吗？"):
        self.add_message_bubble("系统", "正在结束对话并生成评估报告...")
        self.set_input_state(False) # 禁用输入
        # 清空心理状态显示
        self.update_psych_state_display(None) # 传入 None 来清空
        # 在线程中调用结束和评估
        thread = Thread(target=self.controller.end_conversation_and_assess, daemon=True)
        thread.start()

    def update_psych_state_display(self, state_data: Optional[Dict[str, Any]]):
        """更新界面上的心理状态标签"""
        if state_data is None: # 清空状态 (对话结束时调用)
            self.trust_label_value.configure(text="N/A")
            self.emotion_label_value.configure(text="N/A")
            self.cognition_label_value.configure(text="N/A")
            self.behavior_label_value.configure(text="N/A")
            self.status_label.configure(text="对话结束") # 更新状态栏
            return

        # --- 格式化信任度 ---
        trust_score = state_data.get('trust', 0.0)
        trust_level = "未知"
        if trust_score <= 2: trust_level = "非常低"
        elif trust_score <= 4: trust_level = "较低"
        elif trust_score <= 6: trust_level = "中等"
        elif trust_score <= 8: trust_level = "较高"
        else: trust_level = "非常高"
        self.trust_label_value.configure(text=f"{trust_level} ({trust_score:.1f}/10)")

        # --- 格式化情绪 ---
        emotion_valence = state_data.get('emotion_valence', 0.0)
        dominant_emotion = state_data.get('dominant_emotion', '未知')
        emotion_desc = "中性"
        if emotion_valence <= -3: emotion_desc = "非常负面"
        elif emotion_valence <= -1: emotion_desc = "偏负面"
        elif emotion_valence < 1: emotion_desc = "中性"
        elif emotion_valence < 3: emotion_desc = "偏正面"
        else: emotion_desc = "非常正面"
        self.emotion_label_value.configure(text=f"{emotion_desc} ({emotion_valence:.1f}), 主导: {dominant_emotion}")

        # --- 更新认知和行为 ---
        self.cognition_label_value.configure(text=f"{state_data.get('cognitive_state', 'N/A')}")
        self.behavior_label_value.configure(text=f"{state_data.get('behavioral_inclination', 'N/A')}")

    def process_message_queue(self):
        """处理来自后台线程的消息队列，更新 GUI"""
        try:
            while True:
                message_type, data = self.message_queue.get_nowait()

                if message_type == "ai_response":
                    self.add_message_bubble(f"{self.ai_name} (AI)", data, is_user=False)
                    self.status_label.configure(text="等待状态更新...")
                elif message_type == "initial_ai_message":
                     self.add_message_bubble(f"{self.ai_name} (AI)", data, is_user=False)
                elif message_type == "psych_state_data_update":
                    self.update_psych_state_display(data)
                    if self.controller.is_conversation_active:
                         self.set_input_state(True)
                         self.status_label.configure(text="准备就绪")
                elif message_type == "assessment_report":
                    self.add_message_bubble("系统", "评估报告生成完毕：\n" + data, is_user=False)
                    self.status_label.configure(text="评估完成。请选择新场景或关闭。")
                elif message_type == "status_update":
                    self.status_label.configure(text=data)
                elif message_type == "error":
                    self.add_message_bubble("系统错误", data, is_user=False)
                    self.status_label.configure(text="发生错误")
                    self.set_input_state(True)

                self.update_idletasks()

        except queue.Empty:
            pass

        self.after(100, self.process_message_queue)

    def set_input_state(self, enabled: bool):
        """启用或禁用输入框和发送按钮"""
        state = "normal" if enabled else "disabled"
        self.user_input.configure(state=state)
        self.send_button.configure(state=state)
        # 同时启用/禁用结束按钮 (通常在对话激活时启用)
        end_state = "normal" if enabled and self.controller.is_conversation_active else "disabled"
        self.end_button.configure(state=end_state)

    # --- **新增**: 打开设置窗口的方法 ---
    def open_settings_window(self):
        if self._settings_window is None or not self._settings_window.winfo_exists():
            self._settings_window = SettingsWindow(self, self.controller) # 创建新窗口
            self._settings_window.focus() # 尝试将焦点设置到新窗口
        else:
            self._settings_window.focus() # 如果已存在，则将其置于顶层


if __name__ == "__main__":
    app = ChatApp()
    app.mainloop() 