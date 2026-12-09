import os
from typing import List, Dict, Any
# from dotenv import load_dotenv # 不再需要 dotenv
import openai # 导入 openai 库

# 移除硬编码的 Key 和 URL

class LLMService:
    """
    封装与 DeepSeek 大语言模型交互的类。
    """

    def __init__(self, api_key: str, model_name: str, base_url: str): # 接收配置参数
        """
        初始化 DeepSeek LLM 服务，并测试 API 连接。
        """
        self.model_name = model_name
        self.api_key = api_key
        self.base_url = base_url
        print(f"初始化主对话 LLM 服务: 模型={self.model_name}, URL={self.base_url}")
        self.client = None

        if not self.api_key or "YOUR_" in self.api_key: # 检查是否为有效 Key
            print("警告：主对话 LLM API Key 无效或未配置。")
            # 初始化失败，但不抛出异常，让控制器处理
            return

        try:
            self.client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
            # 可选：测试连接，但更好的做法是在控制器中进行显式验证
            # self.client.models.list()
            print("主对话 LLM 客户端初始化成功。")
        except Exception as e:
            print(f"初始化主对话 LLM 客户端时出错: {e}")
            self.client = None # 标记为初始化失败


    def get_ai_response(self, prompt: str, conversation_history: List[Dict[str, str]]) -> str:
        """
        根据提供的提示和对话历史获取 AI 的回应。

        Args:
            prompt (str): 当前轮次的系统提示或背景信息。
            conversation_history (List[Dict[str, str]]): 之前的对话历史。

        Returns:
            str: AI 生成的回应文本。
        """
        if not self.client:
             # 返回错误信息，GUI 会显示
             return "错误：主对话 LLM 服务未成功初始化，请检查 API Key 配置。"

        print("-" * 20)
        print(f"发送给主对话 LLM 的 Prompt (简化): {prompt[:100]}...")
        print(f"历史 (最近): {conversation_history[-2:] if len(conversation_history) >= 2 else conversation_history}")
        print("-" * 20)

        # 构建发送给 API 的消息列表
        messages = [{"role": "system", "content": prompt}] + conversation_history
        ai_message = "抱歉，处理请求时发生错误。" # 默认错误消息

        try:
            print(">>> 正在调用主对话 LLM API...")
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=200,
                temperature=0.7,
                timeout=30.0, # 新增：设置 30 秒超时
            )
            print("<<< 主对话 LLM API 调用完成。") # 新增打印
            ai_message = response.choices[0].message.content.strip()

        except openai.APITimeoutError as e: # 捕获超时错误
            print(f"主对话 LLM API 请求超时: {e}")
            ai_message = "抱歉，请求 AI 回应超时了。"
        except openai.AuthenticationError as e:
             print(f"主对话 LLM API 认证错误: {e}")
             ai_message = "抱歉，主对话 API Key 验证失败。"
        except openai.RateLimitError as e:
            print(f"DeepSeek API 请求频率超限: {e}")
            ai_message = "抱歉，请求太频繁了，请稍后再试。"
        except openai.APIConnectionError as e:
            print(f"无法连接到 DeepSeek API: {e}")
            ai_message = "抱歉，暂时无法连接到 AI 服务，请检查网络连接或稍后再试。"
        except Exception as e:
            print(f"调用主对话 LLM API 时发生未知错误: {e}")
            # 保留默认错误消息或设置特定的未知错误消息
            ai_message = f"抱歉，主对话 LLM 出错 ({type(e).__name__})。"

        # 无论成功或失败，都打印最终的 ai_message
        print(f"主对话 LLM 回应: {ai_message}")
        return ai_message 