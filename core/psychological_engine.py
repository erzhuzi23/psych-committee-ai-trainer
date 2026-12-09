import os
import json
import random
import openai
from typing import List, Dict, Any, Optional

# --- 配置 ---
# 密钥一律从环境变量读取，不要写死在代码里。
# 注意：运行时实际使用的是 AppController 从 config.json 传入的 api_key，
# 下面这几个常量仅为兼容旧代码保留，未配置也不会报错。
ANALYSIS_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
ANALYSIS_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")

class PsychologicalEngine:
    """
    管理和模拟 AI 角色的心理状态，使用 LLM 进行分析更新。
    状态维度灵感来源于 CBT 模型 (思想-情绪-行为)。
    """
    def __init__(self, api_key: str, model_name: str, base_url: str, # 新增配置参数
                 initial_trust: float = 3.0, initial_emotion_valence: float = -2.0):
        """
        初始化心理引擎。

        Args:
            api_key (str): 分析 LLM 的 API Key。
            model_name (str): 分析 LLM 的模型名称。
            base_url (str): 分析 LLM 的基础 URL。
            initial_trust (float): 初始信任度 (0-10)。
            initial_emotion_valence (float): 初始核心情绪效价 (-5 到 +5)。
        """
        # --- 核心状态 ---
        self.trust: float = max(0.0, min(10.0, initial_trust))
        self.emotion_valence: float = max(-5.0, min(5.0, initial_emotion_valence))
        self.dominant_emotion: str = "中性" # 例如: 伤心, 焦虑, 迷茫, 平静, 有点开心, 期待
        self.cognitive_state: str = "观察中" # 例如: 负面自我评价, 灾难化思考, 犹豫不决, 寻求理解, 尝试积极思考
        self.behavioral_inclination: str = "被动回应" # 例如: 退缩, 防御, 试探, 主动分享, 寻求合作

        print(f"心理引擎初始化：信任度={self.trust:.1f}, 情绪效价={self.emotion_valence:.1f}")
        print(f"  初始主导情绪: {self.dominant_emotion}, 认知状态: {self.cognitive_state}, 行为倾向: {self.behavioral_inclination}")

        # --- 初始化分析 LLM 客户端 ---
        self.analysis_client = None
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url
        print(f"分析 LLM 配置: 模型={self.model_name}, URL={self.base_url}")

        if not self.api_key or "YOUR_" in self.api_key:
            print("警告：分析用 LLM API Key 无效或未配置。")
            return

        try:
            self.analysis_client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
            # 可选：测试连接
            # self.analysis_client.models.list()
            print("分析用 LLM 客户端初始化成功。")
        except Exception as e:
            print(f"初始化分析用 LLM 客户端时出错: {e}")
            self.analysis_client = None
            # 根据需要决定是否抛出异常阻止程序运行
            # raise ConnectionError("无法初始化分析 LLM 服务")

        # --- 调用新的重置方法来设置初始状态 ---
        self.reset_state(initial_trust, initial_emotion_valence)

    def _get_last_turn(self, conversation_history: List[Dict[str, str]]) -> Dict[str, Any]:
        """ 获取最近的对话轮次 (用户输入 + AI 可能的上一句回复) """
        last_user_utterance = None
        last_ai_utterance = None
        if conversation_history:
            if conversation_history[-1]['role'] == 'user':
                last_user_utterance = conversation_history[-1]['content']
                if len(conversation_history) > 1 and conversation_history[-2]['role'] == 'assistant':
                    last_ai_utterance = conversation_history[-2]['content']
            elif conversation_history[-1]['role'] == 'assistant': # 不太可能在调用 update 前发生，但也处理下
                 last_ai_utterance = conversation_history[-1]['content']
                 if len(conversation_history) > 1 and conversation_history[-2]['role'] == 'user':
                     last_user_utterance = conversation_history[-2]['content'] # 用户上一句

        return {
            "user": last_user_utterance,
            "assistant": last_ai_utterance
        }

    def update_state(self, conversation_history: List[Dict[str, str]], ai_persona: Dict[str, str]):
        """
        使用分析 LLM 更新心理状态。

        Args:
            conversation_history: 当前完整的对话历史。
            ai_persona: AI 角色的静态信息 (背景, 基础个性)。
        """
        if not self.analysis_client:
            print("错误：分析 LLM 服务未初始化，无法更新状态。")
            return

        last_turn = self._get_last_turn(conversation_history)
        if not last_turn.get("user"):
            print("警告：未能获取到用户的最新发言，跳过状态更新。")
            return

        current_state_summary = self.get_state_summary_for_prompt()

        # --- 构建给分析 LLM 的 Prompt ---
        analysis_prompt = f"""
任务：你是一个心理状态分析器。请基于以下信息，分析小学生角色'{ai_persona.get('name', 'AI')}'在与心理委员对话后的心理状态变化。请结合认知行为理论的基本思路（用户的行为/语言如何影响AI的想法，进而影响情绪和行为倾向）进行评估。

AI角色信息：
- 背景: {ai_persona.get('background', '未提供')}
- 基础个性/行为指南: {ai_persona.get('personality_prompt', '未提供')}

当前心理状态（更新前）：
{current_state_summary}

最近的对话交互：
- AI的上一句回应 (如果有): {last_turn.get('assistant') or '无'}
- 心理委员的最新发言: {last_turn['user']}

分析要求：
1.  评估心理委员的最新发言对AI角色的潜在影响（是支持性的、挑战性的、中性的、还是可能引发负面想法的？）。
2.  结合AI的背景和当前状态，判断其可能的内部想法变化（认知状态）。
3.  基于想法变化，判断其核心情绪效价（变得更积极还是更消极）和最突出的主导情绪。
4.  评估其对心理委员的信任度变化。
5.  推断其可能的行为倾向（更愿意交流、退缩、防御等）。

输出格式：请严格以 JSON 格式返回更新后的心理状态，包含以下键值对：
{{
  "trust": <float, 0-10 范围内的信任度评分>,
  "emotion_valence": <float, -5 到 +5 范围内的情绪效价评分>,
  "dominant_emotion": "<string, 最显著的情绪描述，如：焦虑、困惑、略感安慰、有点生气>",
  "cognitive_state": "<string, 当前主要的思维活动描述，如：反复思考问题、开始质疑负面想法、感到被误解、期待解决方案>",
  "behavioral_inclination": "<string, 下一步最可能的行为倾向，如：沉默、谨慎回答、尝试倾诉、转移话题>"
}}
"""
        # --- 调用分析 LLM ---
        print(">>> 正在调用分析 LLM 更新心理状态...")
        try:
            response = self.analysis_client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": analysis_prompt},
                    # 可以考虑只给最近几轮对话历史作为上下文，避免 token 过多
                    # {"role": "user", "content": f"最近对话历史:\n{conversation_history[-4:]}"}
                ],
                response_format={"type": "json_object"}, # 请求 JSON 输出
                temperature=0.5, # 分析任务不需要太高的创造性
                max_tokens=300, # 限制输出长度
                timeout=20.0 # 设置超时
            )
            analysis_result_json = response.choices[0].message.content
            print(f"<<< 分析 LLM 返回原始结果: {analysis_result_json}")

            # --- 解析并更新状态 ---
            new_state = json.loads(analysis_result_json)

            # 安全地更新状态值，并进行范围检查
            self.trust = max(0.0, min(10.0, float(new_state.get('trust', self.trust))))
            self.emotion_valence = max(-5.0, min(5.0, float(new_state.get('emotion_valence', self.emotion_valence))))
            self.dominant_emotion = new_state.get('dominant_emotion', self.dominant_emotion)
            self.cognitive_state = new_state.get('cognitive_state', self.cognitive_state)
            self.behavioral_inclination = new_state.get('behavioral_inclination', self.behavioral_inclination)

            print(f"  [心理引擎] LLM分析后状态更新：信任度={self.trust:.1f}, 情绪效价={self.emotion_valence:.1f}")
            print(f"    主导情绪: {self.dominant_emotion}, 认知状态: {self.cognitive_state}, 行为倾向: {self.behavioral_inclination}")

        except json.JSONDecodeError:
            print("错误：分析 LLM 返回的不是有效的 JSON 格式。")
        except openai.APITimeoutError:
            print("错误：分析 LLM 请求超时。")
        except Exception as e:
            print(f"处理分析 LLM 响应时发生错误: {e}")
            # 这里可以选择不更新状态或回退到某种默认状态

    def get_state_summary_for_prompt(self) -> str:
         """为 Prompt 生成当前状态的文本摘要"""
         return f"""
- 信任度: {self.trust:.1f}/10
- 情绪效价: {self.emotion_valence:.1f}/(-5到+5)
- 主导情绪: {self.dominant_emotion}
- 认知状态: {self.cognitive_state}
- 行为倾向: {self.behavioral_inclination}
"""

    def get_state_dict(self) -> Dict[str, Any]:
        """返回包含当前各状态值的字典"""
        return {
            "trust": self.trust,
            "emotion_valence": self.emotion_valence,
            "dominant_emotion": self.dominant_emotion,
            "cognitive_state": self.cognitive_state,
            "behavioral_inclination": self.behavioral_inclination,
        }

    def get_state_description(self) -> str:
        """
        生成当前心理状态的文本描述，用于主对话 LLM 的 Prompt。
        重点描述对行为有指导意义的部分。
        """
        trust_level = "中等"
        if self.trust <= 2: trust_level = "非常低 (防御/怀疑)"
        elif self.trust <= 4: trust_level = "较低 (犹豫/不确定)"
        elif self.trust <= 6: trust_level = "中等 (试探/保留)"
        elif self.trust <= 8: trust_level = "较高 (信任/愿意分享)"
        else: trust_level = "非常高 (开放/依赖)"

        emotion_level = "中性"
        if self.emotion_valence <= -3: emotion_level = "非常负面"
        elif self.emotion_valence <= -1: emotion_level = "偏负面"
        elif self.emotion_valence < 1: emotion_level = "中性"
        elif self.emotion_valence < 3: emotion_level = "偏正面"
        else: emotion_level = "非常正面"


        # 组合更丰富的描述给对话 LLM
        return f"""当前内部心理状态:
- 信任水平: {trust_level} ({self.trust:.1f}/10)
- 整体情绪感受: {emotion_level} ({self.emotion_valence:.1f})，当前最突出的情绪是 '{self.dominant_emotion}'。
- 内心想法大致是: '{self.cognitive_state}'。
- 因此，更倾向于表现出 '{self.behavioral_inclination}' 的行为。"""

    # 保留获取单个状态值的方法（如果外部需要）
    def get_trust(self) -> float: return self.trust
    def get_emotion_valence(self) -> float: return self.emotion_valence
    # ... 可以添加获取其他新状态的方法 ... 

    # --- **新增**: 重置心理状态的方法 ---
    def reset_state(self, initial_trust: float = 3.0, initial_emotion_valence: float = -2.0):
        """重置核心心理状态变量到初始值"""
        self.trust: float = max(0.0, min(10.0, initial_trust))
        self.emotion_valence: float = max(-5.0, min(5.0, initial_emotion_valence))
        self.dominant_emotion: str = "中性"
        self.cognitive_state: str = "观察中"
        self.behavioral_inclination: str = "被动回应"
        print(f"心理引擎状态已重置：信任度={self.trust:.1f}, 情绪效价={self.emotion_valence:.1f}")
        # 可以考虑将其他状态的初始值也作为参数传入

    # ... (_get_last_turn, update_state, get_state_summary_for_prompt, get_state_dict, get_state_description, getters remain the same) ... 