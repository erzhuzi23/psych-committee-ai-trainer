import json
import os
from typing import Dict, Any

DEFAULT_CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {
    "dialogue_llm": {
        "api_key": "sk-YOUR_DIALOGUE_API_KEY_HERE", # 提示用户替换
        "model_name": "deepseek-flash",
        "base_url": "https://api.deepseek.com/v1"
    },
    "analysis_llm": {
        "api_key": "sk-YOUR_ANALYSIS_API_KEY_HERE", # 提示用户替换
        "model_name": "deepseek-flash",
        "base_url": "https://api.deepseek.com/v1"
        # 注意：当前 PsychologicalEngine 和 AssessmentModule 共享此 Key
        # 如果需要分开，可以添加 "assessment_llm" 部分
    }
    # 可以添加其他配置项，如 temperature, max_tokens 等
}

class ConfigManager:
    """负责加载和保存应用程序配置"""

    def __init__(self, config_file: str = DEFAULT_CONFIG_FILE):
        self.config_file = config_file
        self.config = self._load_or_create_config()

    def _load_or_create_config(self) -> Dict[str, Any]:
        """加载配置文件，如果不存在则创建默认配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # TODO: 可以添加配置项校验或合并默认值
                    print(f"配置已从 '{self.config_file}' 加载。")
                    return config
            except (json.JSONDecodeError, IOError) as e:
                print(f"警告：加载配置文件 '{self.config_file}' 失败 ({e})。将使用默认配置。")
                return DEFAULT_CONFIG.copy() # 返回默认配置的副本
        else:
            print(f"配置文件 '{self.config_file}' 不存在，将创建默认配置。")
            self.save_config(DEFAULT_CONFIG.copy()) # 保存默认配置
            return DEFAULT_CONFIG.copy()

    def get_config(self) -> Dict[str, Any]:
        """获取当前加载的配置"""
        return self.config.copy() # 返回副本以防外部修改

    def save_config(self, config_data: Dict[str, Any]):
        """将配置数据保存到文件"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=4, ensure_ascii=False)
            self.config = config_data # 更新内存中的配置
            print(f"配置已保存到 '{self.config_file}'。")
        except IOError as e:
            print(f"错误：保存配置文件 '{self.config_file}' 失败: {e}")

    def get_dialogue_config(self) -> Dict[str, str]:
        return self.config.get("dialogue_llm", DEFAULT_CONFIG["dialogue_llm"]).copy()

    def get_analysis_config(self) -> Dict[str, str]:
        # 如果将来分开评估 Key，这里需要修改或添加 get_assessment_config
        return self.config.get("analysis_llm", DEFAULT_CONFIG["analysis_llm"]).copy() 