from core.llm_service import LLMService
from core.scenario_manager import ScenarioManager, Scenario
from core.psychological_engine import PsychologicalEngine
from core.assessment_module import AssessmentModule
from core.report_generator import ReportGenerator
from typing import List, Dict, Optional
import json

def select_scenario(manager: ScenarioManager) -> Optional[Scenario]:
    """
    显示可用场景列表并让用户选择一个。

    Args:
        manager: ScenarioManager 实例。

    Returns:
        用户选择的场景对象，如果用户选择退出或没有可用场景则返回 None。
    """
    available_scenarios = manager.list_scenarios()
    if not available_scenarios:
        print("错误：找不到任何可用的场景文件。")
        return None

    print("\n请选择一个模拟场景：")
    for i, scenario in enumerate(available_scenarios):
        print(f"{i + 1}. {scenario['name']} (ID: {scenario['id']}, 难度: {scenario['difficulty']})")

    while True:
        try:
            choice = input(f"请输入场景编号 (1-{len(available_scenarios)}) 或输入 'q' 退出: ")
            if choice.lower() == 'q':
                return None
            choice_index = int(choice) - 1
            if 0 <= choice_index < len(available_scenarios):
                selected_scenario = available_scenarios[choice_index]
                return selected_scenario
            else:
                print(f"无效的选择，请输入 1 到 {len(available_scenarios)} 之间的数字。")
        except ValueError:
            print("无效的输入，请输入数字编号。")
        except EOFError:
            print("\n检测到输入结束，退出选择。")
            return None


def run_simulation():
    """运行一次模拟对话"""
    print("--- 小学生心理委员 AI 培训系统 ---")
    print("="*30)

    # --- 1. 初始化服务 ---
    llm_service = None
    scenario_manager = None
    psy_engine = None
    assessment_module = None
    report_generator = None

    try:
        print("初始化主对话 LLM 服务...")
        llm_service = LLMService(model_name="deepseek-chat")

        print("\n初始化场景管理器...")
        scenario_manager = ScenarioManager(scenario_dir="scenarios")

        print("\n初始化 AI 心理引擎 (使用 LLM 分析)...")
        psy_engine = PsychologicalEngine(initial_trust=3.0, initial_emotion_valence=-2.0)

        print("\n初始化评估模块...")
        assessment_module = AssessmentModule()

        print("\n初始化报告生成器...")
        report_generator = ReportGenerator()

    except ConnectionError as e:
        print(f"服务初始化过程中断: {e}")
        return
    except Exception as e:
        print(f"服务初始化失败: {e}")
        return

    if not all([llm_service, scenario_manager, psy_engine, assessment_module, report_generator]):
         print("错误：部分核心服务未能成功初始化，程序退出。")
         return


    # --- 2. 选择场景 ---
    current_scenario = select_scenario(scenario_manager)
    if not current_scenario:
        print("未选择场景或选择退出。程序结束。")
        return

    print(f"\n已选择场景: {current_scenario['name']} (难度: {current_scenario['difficulty']})")
    print(f"场景描述: {current_scenario['description']}")
    print("-" * 20)

    # --- 3. 设置 AI 角色和基础 Prompt ---
    ai_role = current_scenario['ai_role']
    ai_name = ai_role['name']
    base_system_prompt = f"角色背景：{ai_role['background']}\n{ai_role['personality_prompt']}"

    # --- 4. 对话循环 ---
    conversation_history: List[Dict[str, str]] = []
    print(f"AI ({ai_name}): {ai_role['initial_state']}")

    while True:
        try:
            user_input = input(f"你 (心理委员): ")
        except EOFError:
             print("\n检测到输入结束，退出对话。")
             break

        if user_input.lower() in ["结束", "退出", "end", "quit"]:
            print("\n--- 对话结束 ---")
            break

        conversation_history.append({"role": "user", "content": user_input})
        psy_engine.update_state(conversation_history, ai_role)
        current_state_desc = psy_engine.get_state_description()
        final_system_prompt = f"{base_system_prompt}\n\n[重要内部状态 - 请据此调整回应]\n{current_state_desc}\n请自然地在回应的语气、内容和行为倾向中体现这些内部状态..."
        ai_response = llm_service.get_ai_response(prompt=final_system_prompt, conversation_history=conversation_history)
        conversation_history.append({"role": "assistant", "content": ai_response})
        print(f"AI ({ai_name}): {ai_response}")

    # --- 5. 对话结束后进行评估 ---
    assessment_result = None
    if assessment_module:
        final_state_desc_for_assessment = psy_engine.get_state_summary_for_prompt()
        assessment_result = assessment_module.assess_conversation(
            conversation_history=conversation_history,
            scenario=current_scenario,
            final_psychological_state=final_state_desc_for_assessment
        )
    else:
        print("\n评估模块未初始化，跳过评估步骤。")

    # --- 6. 生成并显示训练总结报告 ---
    if report_generator and assessment_result:
        print("\n\n--- 生成训练总结报告 ---")
        report_string = report_generator.generate_report(
            assessment_result=assessment_result,
            scenario_info=current_scenario
        )
        print(report_string)
    elif report_generator and not assessment_result:
        print("\n评估未能成功完成，无法生成报告。")
    else:
        print("\n报告生成器未初始化，跳过报告生成步骤。")

    print("\n训练会话结束。")


if __name__ == "__main__":
    run_simulation() 