import os
import json
from typing import List, Dict, Optional, TypedDict

# 定义场景中 AI 角色的类型结构
class AIRoleData(TypedDict):
    name: str
    background: str
    initial_state: str
    personality_prompt: str

# 定义整个场景的类型结构
class Scenario(TypedDict):
    id: str
    name: str
    description: str
    difficulty: str # "简单", "中等", "较难"
    ai_role: AIRoleData

class ScenarioManager:
    """负责加载和管理模拟场景"""

    def __init__(self, scenario_dir: str = "scenarios"):
        """
        初始化场景管理器。

        Args:
            scenario_dir (str): 存放场景 JSON 文件的目录路径。
        """
        self.scenario_dir = scenario_dir
        self.scenarios: Dict[str, Scenario] = {} # 使用字典存储，key 为 scenario_id
        self._load_scenarios()

    def _load_scenarios(self):
        """从指定目录加载所有 .json 格式的场景文件"""
        if not os.path.isdir(self.scenario_dir):
            print(f"错误：场景目录 '{self.scenario_dir}' 不存在或不是一个目录。")
            return

        print(f"正在从 '{self.scenario_dir}' 加载场景...")
        loaded_count = 0
        for filename in os.listdir(self.scenario_dir):
            if filename.endswith(".json"):
                filepath = os.path.join(self.scenario_dir, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        scenario_data: Scenario = json.load(f)
                        # 基本验证 (可以添加更严格的验证)
                        if 'id' in scenario_data and 'name' in scenario_data and 'ai_role' in scenario_data:
                            scenario_id = scenario_data['id']
                            self.scenarios[scenario_id] = scenario_data
                            print(f" - 已加载场景: {scenario_data['name']} (ID: {scenario_id})")
                            loaded_count += 1
                        else:
                            print(f"警告：文件 '{filename}' 缺少必要的字段 (id, name, ai_role)，已跳过。")
                except json.JSONDecodeError:
                    print(f"警告：无法解析文件 '{filename}' 为 JSON，已跳过。")
                except Exception as e:
                    print(f"加载场景文件 '{filename}' 时发生错误: {e}")

        if loaded_count == 0:
            print("警告：未成功加载任何场景文件。")
        else:
            print(f"共加载了 {loaded_count} 个场景。")

    def list_scenarios(self) -> List[Scenario]:
        """返回所有已加载场景的列表"""
        return list(self.scenarios.values())

    def get_scenario_by_id(self, scenario_id: str) -> Optional[Scenario]:
        """根据 ID 获取特定场景"""
        return self.scenarios.get(scenario_id)

    def get_first_scenario(self) -> Optional[Scenario]:
        """获取加载的第一个场景 (用于快速测试)"""
        if not self.scenarios:
            return None
        first_id = next(iter(self.scenarios))
        return self.scenarios[first_id] 