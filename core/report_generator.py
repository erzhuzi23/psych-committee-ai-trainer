from typing import Dict, Any, Optional, List

class ReportGenerator:
    """
    根据评估结果生成用户友好的训练总结报告。
    """

    def __init__(self):
        """初始化报告生成器。"""
        # 目前不需要特殊初始化
        pass

    def _format_list(self, items: List[str], indent: str = "  - ") -> str:
        """辅助函数：格式化列表为带缩进的字符串"""
        if not items:
            return f"{indent}无"
        return "\n".join([f"{indent}{item}" for item in items])

    def generate_report(self, assessment_result: Dict[str, Any], scenario_info: Dict[str, Any]) -> str:
        """
        将评估结果字典格式化为可读的文本报告。

        Args:
            assessment_result: AssessmentModule 返回的评估结果字典。
            scenario_info: 当前会话使用的场景信息字典。

        Returns:
            格式化后的报告字符串。
        """
        if not assessment_result:
            return "错误：无法生成报告，评估结果为空。"

        # --- 提取信息 ---
        overall_summary = assessment_result.get("overall_summary", "N/A")
        scores = assessment_result.get("scores", {})
        feedback = assessment_result.get("feedback", {})
        strengths = assessment_result.get("strengths", [])
        improvements = assessment_result.get("areas_for_improvement", [])

        scenario_name = scenario_info.get('name', '未知场景')
        scenario_difficulty = scenario_info.get('difficulty', '未知')
        ai_name = scenario_info.get('ai_role', {}).get('name', '未知AI')

        # --- 构建报告字符串 ---
        report_lines = [
            "========================================",
            "    小学生心理委员 AI 培训 - 训练总结报告",
            "========================================",
            "",
            "场景信息:",
            f"  - 名称: {scenario_name}",
            f"  - 难度: {scenario_difficulty}",
            f"  - AI 角色: {ai_name}",
            "",
            "评估概览:",
            f"  - 总体评价: {overall_summary}",
            "",
            "各项技能评分 (1-10分):",
            # 使用 f-string 对齐评分
            f"  - 倾听与共情:       {scores.get('listening_empathy', 'N/A'):>5} / 10",
            f"  - 情绪识别与回应:   {scores.get('emotion_recognition_response', 'N/A'):>5} / 10",
            f"  - 引导与提问技巧:   {scores.get('guidance_questioning', 'N/A'):>5} / 10",
            f"  - 问题初步识别:     {scores.get('problem_identification_basic', 'N/A'):>5} / 10",
            f"  - 传递稳定与安全感: {scores.get('providing_stability_safety', 'N/A'):>5} / 10",
            "",
            "详细反馈:",
            "  - 倾听与共情:",
            f"    {feedback.get('listening_empathy', '无')}",
            "  - 情绪识别与回应:",
            f"    {feedback.get('emotion_recognition_response', '无')}",
            "  - 引导与提问技巧:",
            f"    {feedback.get('guidance_questioning', '无')}",
            "  - 问题初步识别:",
            f"    {feedback.get('problem_identification_basic', '无')}",
            "  - 传递稳定与安全感:",
            f"    {feedback.get('providing_stability_safety', '无')}",
            "",
            "主要优点:",
            self._format_list(strengths),
            "",
            "待改进方面与建议:",
            self._format_list(improvements),
            "",
            "========================================"
        ]

        return "\n".join(report_lines) 