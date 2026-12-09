from core.llm_service import LLMService
from core.scenario_manager import ScenarioManager, Scenario
from core.psychological_engine import PsychologicalEngine
from core.assessment_module import AssessmentModule
from core.report_generator import ReportGenerator
from typing import List, Dict, Optional, Any, Callable
import queue
from core.config_manager import ConfigManager
import openai

class AppController:
    """
    管理应用程序状态和后端逻辑。
    """
    def __init__(self, message_queue: queue.Queue):
        self.message_queue = message_queue # 用于向 GUI 发送消息
        self.config_manager = ConfigManager() # 初始化配置管理器
        self.llm_service = None
        self.scenario_manager = None
        self.psy_engine = None
        self.assessment_module = None
        self.report_generator = None
        self.current_scenario: Optional[Scenario] = None
        self.conversation_history: List[Dict[str, str]] = []
        self.is_conversation_active: bool = False
        self.ai_name: str = "AI"

    def initialize_services(self) -> bool:
        """初始化所有后端服务"""
        config = self.config_manager.get_config()
        dialogue_cfg = self.config_manager.get_dialogue_config()
        analysis_cfg = self.config_manager.get_analysis_config()
        # assessment_cfg = analysis_cfg # 当前共享 Key

        all_initialized = True # 跟踪初始化状态

        try:
            self.send_status("正在初始化主对话 LLM...")
            self.llm_service = LLMService(
                api_key=dialogue_cfg.get('api_key', ''),
                model_name=dialogue_cfg.get('model_name', 'default-model'),
                base_url=dialogue_cfg.get('base_url', '')
            )
            if not self.llm_service.client: # 检查内部客户端是否成功初始化
                self.send_error("主对话 LLM 初始化失败，请检查 config.json 中的 API Key。")
                all_initialized = False

            self.send_status("正在初始化场景管理器...")
            self.scenario_manager = ScenarioManager(scenario_dir="scenarios")
            # ScenarioManager 不需要 API Key

            self.send_status("正在初始化心理引擎...")
            self.psy_engine = PsychologicalEngine(
                api_key=analysis_cfg.get('api_key', ''),
                model_name=analysis_cfg.get('model_name', 'default-model'),
                base_url=analysis_cfg.get('base_url', '')
                # initial_trust, initial_emotion...
            )
            if not self.psy_engine.analysis_client:
                self.send_error("心理引擎分析 LLM 初始化失败，请检查 config.json。")
                all_initialized = False


            self.send_status("正在初始化评估模块...")
            self.assessment_module = AssessmentModule(
                 api_key=analysis_cfg.get('api_key', ''), # 使用分析 Key
                 model_name=analysis_cfg.get('model_name', 'default-model'),
                 base_url=analysis_cfg.get('base_url', '')
            )
            if not self.assessment_module.assessment_client:
                 self.send_error("评估模块 LLM 初始化失败，请检查 config.json。")
                 all_initialized = False


            self.send_status("正在初始化报告生成器...")
            self.report_generator = ReportGenerator()
            # ReportGenerator 不需要 API Key

            if not all([self.scenario_manager, self.report_generator]):
                 raise Exception("基础模块（场景/报告）初始化失败。")

            if all_initialized:
                self.send_status("所有服务初始化完成。")
                return True
            else:
                 self.send_status("部分服务初始化失败，请检查配置后重启应用。")
                 return False # 返回 False 表示未完全成功

        except Exception as e:
            self.send_error(f"服务初始化过程中发生意外错误: {e}")
            return False

    def get_current_configuration(self) -> Dict[str, Any]:
        """获取当前配置供 UI 显示"""
        return self.config_manager.get_config()

    def save_configuration(self, new_config_data: Dict[str, Any]) -> bool:
        """保存新的配置"""
        try:
            self.config_manager.save_config(new_config_data)
            self.message_queue.put(("status_update", "配置已保存。请重启应用使更改生效。"))
            return True
        except Exception as e:
            self.send_error(f"保存配置失败: {e}")
            return False

    def validate_api_key(self, api_key: str, base_url: str) -> bool:
        """尝试使用给定的 Key 和 URL 进行简单 API 调用以验证"""
        if not api_key or not base_url or "YOUR_" in api_key:
            return False
        try:
            client = openai.OpenAI(api_key=api_key, base_url=base_url)
            client.models.list(timeout=10.0) # 尝试列出模型，设置超时
            return True
        except openai.AuthenticationError:
            print(f"验证失败: API Key 认证错误 (Key: ...{api_key[-4:]}, URL: {base_url})")
            return False
        except Exception as e:
            print(f"验证 API 时发生错误: {e} (Key: ...{api_key[-4:]}, URL: {base_url})")
            return False

    def validate_all_keys_thread_target(self, update_callback: Optional[Callable[[Dict[str, bool]], None]] = None):
        """在线程中执行所有 Key 的验证，并通过回调报告结果"""
        self.send_status("正在验证 API Keys...") # 发送状态到主窗口状态栏
        config = self.config_manager.get_config()
        dialogue_cfg = config.get("dialogue_llm", {})
        analysis_cfg = config.get("analysis_llm", {})

        dialogue_valid = self.validate_api_key(dialogue_cfg.get('api_key',''), dialogue_cfg.get('base_url',''))
        analysis_valid = self.validate_api_key(analysis_cfg.get('api_key',''), analysis_cfg.get('base_url',''))

        results = {
            "dialogue": dialogue_valid,
            "analysis": analysis_valid
        }

        # *** 修改: 使用回调函数更新状态 ***
        if update_callback:
            # 使用 after 确保回调在主线程执行 (如果回调函数直接操作 GUI)
            # 或者如果回调函数内部处理了线程安全，可以直接调用
            # 这里假设 SettingsWindow 的 update_validation_status 是线程安全的或内部使用了 after
            try:
                 # 直接调用回调，让回调函数处理 GUI 更新
                 update_callback(results)
            except Exception as e:
                 print(f"Error calling validation update callback: {e}")
        else:
             # 如果没有回调，仍然可以发送到主消息队列（作为备用）
             # self.message_queue.put(("validation_results", results))
             print(f"Validation results (no callback): {results}")


        final_status = "API Key 验证完成。" if all(results.values()) else "API Key 验证完成（部分失败）。"
        self.send_status(final_status) # 更新主窗口状态栏

    def get_available_scenarios(self) -> List[Dict[str, str]]:
        """获取可用场景列表 (ID 和 Name)"""
        if not self.scenario_manager:
            return []
        scenarios = self.scenario_manager.list_scenarios()
        return [{"id": s["id"], "name": s["name"], "difficulty": s.get("difficulty", "未知")} for s in scenarios]

    def start_conversation(self, scenario_id: str) -> bool:
        """根据选择的场景 ID 开始一个新的对话"""
        if not self.scenario_manager or not self.psy_engine:
            self.send_error("场景管理器或心理引擎未初始化。")
            return False

        self.current_scenario = self.scenario_manager.get_scenario_by_id(scenario_id)

        if not self.current_scenario:
            self.send_error(f"未能加载场景 ID: {scenario_id}。")
            return False

        self.conversation_history = []
        self.is_conversation_active = True
        ai_role = self.current_scenario['ai_role']
        self.ai_name = ai_role.get('name', 'AI')

        # TODO: 从场景 JSON 加载初始心理状态值
        initial_trust = 3.0 # 示例初始值
        initial_emotion = -2.0 # 示例初始值
        self.psy_engine.reset_state(initial_trust=initial_trust, initial_emotion_valence=initial_emotion)

        # 发送场景信息和 AI 的第一句话到 GUI
        initial_message = ai_role.get('initial_state', '(AI 已准备好)')
        self.message_queue.put(("initial_ai_message", initial_message))

        # 发送初始心理状态字典到 GUI
        initial_state_dict = self.psy_engine.get_state_dict()
        self.message_queue.put(("psych_state_data_update", initial_state_dict))

        self.send_status(f"场景 '{self.current_scenario['name']}' 开始。")
        return True

    def process_user_message(self, user_text: str):
        """处理用户输入，获取 AI 回复"""
        if not self.is_conversation_active or not self.current_scenario or not self.llm_service or not self.psy_engine:
            self.send_error("对话未激活或必要服务未初始化。")
            self.message_queue.put(("ai_response", "抱歉，系统内部错误，无法回应。"))
            return

        # 1. 添加用户消息到历史
        self.conversation_history.append({"role": "user", "content": user_text})

        # 2. 更新心理状态 (LLM 分析)
        # 注意：update_state 现在可能也需要时间，理论上也应放入线程，但暂不改动以简化
        self.psy_engine.update_state(self.conversation_history, self.current_scenario['ai_role'])

        # *** 获取并发送更新后的心理状态字典到 GUI ***
        current_state_dict = self.psy_engine.get_state_dict()
        self.message_queue.put(("psych_state_data_update", current_state_dict))

        # 3. 准备 Prompt (使用刚获取的 current_state_dict)
        current_state_desc_for_llm = self.psy_engine.get_state_description()
        ai_role = self.current_scenario['ai_role']
        base_system_prompt = f"角色背景：{ai_role['background']}\n{ai_role['personality_prompt']}"
        final_system_prompt = f"{base_system_prompt}\n\n[重要内部状态 - 请据此调整回应]\n{current_state_desc_for_llm}\n请自然地在回应的语气、内容和行为倾向中体现这些内部状态..."

        # 4. 调用 LLM 获取回复 (这部分已在 GUI 中放入线程)
        try:
            ai_response = self.llm_service.get_ai_response(
                prompt=final_system_prompt,
                conversation_history=self.conversation_history
            )
            self.conversation_history.append({"role": "assistant", "content": ai_response})
            self.message_queue.put(("ai_response", ai_response))
        except Exception as e:
            error_msg = f"获取 AI 回复时出错: {e}"
            self.send_error(error_msg)
            self.message_queue.put(("ai_response", f"抱歉，处理时发生错误。({error_msg[:50]}...)"))

    def end_conversation_and_assess(self):
        """结束对话并触发评估"""
        if not self.is_conversation_active:
            return # 对话已结束

        self.is_conversation_active = False
        self.send_status("对话结束。正在进行评估...")

        if self.assessment_module and self.report_generator and self.current_scenario and self.psy_engine:
            final_state_desc = self.psy_engine.get_state_summary_for_prompt()
            try:
                assessment_result = self.assessment_module.assess_conversation(
                    conversation_history=self.conversation_history,
                    scenario=self.current_scenario,
                    final_psychological_state=final_state_desc
                )

                if assessment_result:
                    self.send_status("评估完成，正在生成报告...")
                    report_string = self.report_generator.generate_report(
                        assessment_result=assessment_result,
                        scenario_info=self.current_scenario
                    )
                    self.message_queue.put(("assessment_report", report_string))
                else:
                    self.send_error("评估未能成功完成。")
                    self.message_queue.put(("assessment_report", "评估失败，无法生成报告。"))

            except Exception as e:
                 error_msg = f"评估或报告生成过程中出错: {e}"
                 self.send_error(error_msg)
                 self.message_queue.put(("assessment_report", f"评估/报告生成失败。({error_msg[:50]}...)"))
        else:
            self.send_error("必要模块未初始化，无法进行评估和报告生成。")
            self.message_queue.put(("assessment_report", "系统错误，无法生成评估报告。"))


    # --- Helper methods to send messages to GUI via queue ---
    def send_status(self, message: str):
        print(f"[Controller Status] {message}") # 同时打印到控制台
        self.message_queue.put(("status_update", message))

    def send_error(self, message: str):
        print(f"[Controller Error] {message}") # 同时打印到控制台
        self.message_queue.put(("error", message)) 