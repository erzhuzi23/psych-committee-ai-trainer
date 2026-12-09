import os
import json
import openai
from typing import List, Dict, Any, Optional

# --- 配置 ---
# 密钥一律从环境变量读取，不要写死在代码里。
# 注意：运行时实际使用的是 AppController 从 config.json 传入的 api_key，
# 下面这几个常量仅为兼容旧代码保留，未配置也不会报错。
ASSESSMENT_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
ASSESSMENT_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")

class AssessmentModule:
    """
    负责在对话结束后对心理委员的表现进行异步评估。
    """
    def __init__(self, api_key: str, model_name: str, base_url: str):
        """初始化评估模块，包括 LLM 客户端。"""
        print("初始化评估模块...")
        self.assessment_client = None
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url
        print(f"评估 LLM 配置: 模型={self.model_name}, URL={self.base_url}")

        if not self.api_key or "YOUR_" in self.api_key:
            print("警告：评估用 LLM API Key 无效或未配置。")
            return

        try:
            self.assessment_client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
            # 可选：测试连接
            # self.assessment_client.models.list()
            print("评估用 LLM 客户端初始化成功。")
        except Exception as e:
            print(f"初始化评估用 LLM 客户端时出错: {e}")
            # 如果评估客户端失败，模块将无法工作
            # 可以考虑让程序继续运行，但在评估时返回错误

    def _format_conversation_for_prompt(self, history: List[Dict[str, str]], max_turns: int = 30) -> str:
        """格式化对话历史，以便放入 Prompt，并限制长度"""
        formatted = []
        # 取最近的 max_turns*2 条消息 (包含 user 和 assistant)
        start_index = max(0, len(history) - max_turns * 2)
        for msg in history[start_index:]:
            role = "心理委员" if msg['role'] == 'user' else "小学生AI"
            formatted.append(f"{role}: {msg['content']}")
        return "\n".join(formatted)

    def assess_conversation(self,
                            conversation_history: List[Dict[str, str]],
                            scenario: Dict[str, Any],
                            final_psychological_state: str) -> Optional[Dict[str, Any]]:
        """
        对完整的对话进行评估。

        Args:
            conversation_history: 完整的对话消息列表。
            scenario: 对话发生的场景信息。
            final_psychological_state: AI 角色结束对话时的最终心理状态描述。

        Returns:
            包含评估结果的字典，如果评估失败则返回 None。
        """
        if not self.assessment_client:
            print("错误：评估 LLM 服务未初始化，无法进行评估。")
            return None

        print("\n--- 开始进行对话后评估 ---")

        # --- 准备评估所需信息 ---
        formatted_history = self._format_conversation_for_prompt(conversation_history)
        scenario_summary = f"场景名: {scenario.get('name', 'N/A')}, 难度: {scenario.get('difficulty', 'N/A')}, AI角色: {scenario.get('ai_role', {}).get('name', 'N/A')}"
        ai_background = scenario.get('ai_role', {}).get('background', 'N/A')

        # --- **修改**: 构建中文评估 Prompt ---
        assessment_prompt = f"""
任务：你是一位资深的心理咨询培训师，请根据以下信息，全面评估一位小学心理委员在模拟辅导对话中的表现。评估应侧重于朋辈辅导的基本技能和态度。**请务必使用简体中文进行所有评估、反馈和总结。**

评估背景：
- 模拟场景: {scenario_summary}
- AI角色背景: {ai_background}
- AI角色最终心理状态: {final_psychological_state}

完整的对话记录（心理委员 vs 小学生AI）:
--- START OF CONVERSATION ---
{formatted_history}
--- END OF CONVERSATION ---

评估维度与要求：
请基于以下维度进行评估，给出 1-10 分的评分 (1分最低，10分最高)，并提供具体的 **中文** 反馈说明和 **中文** 实例佐证。侧重于实际表现而非理论知识。

1.  **倾听与共情能力 (Listening & Empathy)**:
    - 是否积极倾听？
    - 能否准确理解并回应AI表达的情感和内容？
    - 是否展现出真诚的关心和接纳的态度？
2.  **情绪识别与回应 (Emotion Recognition & Response)**:
    - 能否识别出AI在对话中流露的主要情绪？
    - 对AI的情绪是否有恰当的回应？
3.  **引导与提问技巧 (Guidance & Questioning Skills)**:
    - 是否使用开放式问题鼓励AI表达？
    - 提问是否清晰、适时，有助于探索问题？
    - 能否在适当时机进行简单的引导或澄清？
4.  **问题初步识别 (Problem Identification - Basic)**:
    - 能否大致把握AI面临的主要困扰或问题核心？
    - 是否尝试帮助AI理解自身的问题？
5.  **传递稳定与安全感 (Providing Stability & Safety)**:
    - 整体沟通态度是否稳定、耐心、不评判？
    - 能否创造一个让AI感觉可以安全表达的环境？

最终输出要求：
请严格以 JSON 格式返回你的评估结果。JSON 键名请使用英文，但所有字符串 **值** (例如 overall_summary, feedback 中的具体内容, strengths 列表项, areas_for_improvement 列表项) **必须使用简体中文**。结构如下：
{{
  "overall_summary": "<string, 对本次对话表现的简短总体评价 (中文)>",
  "scores": {{
    "listening_empathy": <float, 1-10分>,
    "emotion_recognition_response": <float, 1-10分>,
    "guidance_questioning": <float, 1-10分>,
    "problem_identification_basic": <float, 1-10分>,
    "providing_stability_safety": <float, 1-10分>
  }},
  "feedback": {{
    "listening_empathy": "<string, 针对该项的具体反馈和对话示例 (中文)>",
    "emotion_recognition_response": "<string, 针对该项的具体反馈和对话示例 (中文)>",
    "guidance_questioning": "<string, 针对该项的具体反馈和对话示例 (中文)>",
    "problem_identification_basic": "<string, 针对该项的具体反馈和对话示例 (中文)>",
    "providing_stability_safety": "<string, 针对该项的具体反馈和对话示例 (中文)>"
  }},
  "strengths": [
    "<string, 识别出的主要优点1 (中文)>",
    "<string, 识别出的主要优点2 (中文)>"
    // ...
  ],
  "areas_for_improvement": [
     "<string, 识别出的主要待改进点1及建议 (中文)>",
     "<string, 识别出的主要待改进点2及建议 (中文)>"
     // ...
  ]
}}
"""
        # --- Prompt 修改结束 ---

        # --- 调用评估 LLM ---
        print(">>> 正在调用评估 LLM...")
        try:
            response = self.assessment_client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": assessment_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=1500, # 增加 token 以容纳可能更长的中文反馈
                timeout=90.0
            )
            assessment_result_json = response.choices[0].message.content
            print("<<< 评估 LLM 返回原始结果 (JSON):")
            print(assessment_result_json[:500] + "..." if len(assessment_result_json) > 500 else assessment_result_json)

            # --- 解析评估结果 ---
            assessment_data = json.loads(assessment_result_json)
            print("--- 评估完成 ---")
            return assessment_data

        except json.JSONDecodeError as e:
            print(f"错误：评估 LLM 返回的不是有效的 JSON 格式。 {e}")
            print(f"原始返回内容：\n{assessment_result_json[:1000]}") # 打印部分错误内容
            return None
        except openai.APITimeoutError:
            print("错误：评估 LLM 请求超时。")
            return None
        except Exception as e:
            print(f"调用或处理评估 LLM 响应时发生错误: {e}")
            return None 