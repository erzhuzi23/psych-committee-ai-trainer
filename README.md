# 小学生心理委员 AI 训练系统

一个给**小学心理委员**练手的对话模拟器。AI 扮演一个有情绪防线的学生，心理委员会被要求在"不逼问、不急于给建议"的前提下把他聊开。对话结束后自动生成五维评估报告。

> 这不是一个问答机器人。对方**会拒绝配合**——而这恰恰是真实谈心最难的部分。

---

## 它解决什么问题

心理委员培训最尴尬的地方是没人能陪他们练：

- 真实学生不能拿来练；
- 找同学角色扮演，要么配合得天衣无缝，要么尬到演不下去；
- 老师讲一百遍"要共情"，不如自己撞一次墙。

这个软件把"第一次谈话"变成可以反复重来的模拟。

---

## 核心机制

角色的行为不是一个提示词演出来的，而是**由三层结构共同驱动**：

### 1. 静态人设（场景 JSON）

每个场景定义在 `scenarios/*.json` 中：

```json
{
  "id": "simple_case_1",
  "name": "与朋友吵架的小明",
  "difficulty": "简单",
  "ai_role": {
    "name": "小明",
    "background": "我是小明，今年小学三年级……",
    "initial_state": "（低着头，玩着手指，看起来不太开心）",
    "personality_prompt": "请严格以一个名叫小明的三年级学生的身份……"
  }
}
```

### 2. 动态心理状态（第二个模型实时计算）

每一轮对话结束后，会额外调用一次 LLM 做 CBT 视角的状态分析，返回：

| 维度 | 含义 | 范围 |
|---|---|---|
| `trust` | 对心理委员的信任度 | 0–10 |
| `emotion_valence` | 情绪效价 | -5 ~ +5 |
| `dominant_emotion` | 主导情绪 | 文本 |
| `cognitive_state` | 当前认知状态 | 文本 |
| `behavioral_inclination` | 行为倾向 | 文本 |

这些值会被翻译成自然语言，拼进下一轮对话的 system prompt：

```
[重要内部状态 - 请据此调整回应]
- 信任水平: 较低 (犹豫/不确定) (3.0/10)
- 整体情绪感受: 偏负面 (-2.0)，当前最突出的情绪是 '难过'。
- 内心想法大致是: '觉得没人懂自己'。
- 因此，更倾向于表现出 '谨慎回答' 的行为。
```

所以同一个学生角色，在不同信任度下对同一句话的反应是不同的——他会**真的被你聊开，或者聊死**。

### 3. 终点评估（第三个模型）

对话结束后，评估模型按五个维度打分（1–10 分），并给出中文反馈和对话原文佐证：

1. 倾听与共情能力
2. 情绪识别与回应
3. 引导与提问技巧
4. 问题初步识别
5. 传递稳定与安全感

评估输入中除了完整对话，还包含 **AI 角色最终的心理状态**——也就是说，评分不只看你问了什么，也看这孩子最后被聊到了什么状态。

报告由 `report_generator.py` 把评估 JSON 摊成纯文本（不额外消耗 token，格式稳定）。

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

> ⚠️ **版本必须锁死。** `openai` 与 `httpx` 版本不匹配会导致客户端无法初始化，典型报错：
> `TypeError: Client.__init__() got an unexpected keyword argument 'proxies'`
> 本项目锁定 `openai==1.55.0` + `httpx==0.27.2`。

### 2. 配置 API

复制示例配置并按需填写：

```bash
cp config.example.json config.json
```

```json
{
    "dialogue_llm":  { "api_key": "sk-...", "model_name": "deepseek-flash", "base_url": "https://api.deepseek.com/v1" },
    "analysis_llm":  { "api_key": "sk-...", "model_name": "deepseek-flash", "base_url": "https://api.deepseek.com/v1" }
}
```

只要对方是 **OpenAI 兼容接口**就能用，例如：

| 供应商 | base_url | 推荐模型 |
|---|---|---|
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-flash` |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | 对话 `qwen-plus-character`，分析/评估 `qwen-plus` |
| 本地 Ollama | `http://127.0.0.1:11434/v1` | `qwen2.5` 等 |

> 💡 演小学生建议用**角色扮演专用模型**（如 `qwen-plus-character`），通用模型容易演得太"像助教"。

### 3. 运行

```bash
python gui_app.py
```

也可以直接点界面上的「设置」填写 API Key 和模型名，保存后重启生效。

> `config.json` 是按**当前工作目录**查找的，所以请在有 `config.json` 的目录下启动。

---

## 目录结构

```
├── gui_app.py                 # 图形界面（customtkinter）
├── main.py                    # 早期命令行入口（已废弃，保留作参考）
├── config.example.json        # 配置模板
├── requirements.txt
├── core/
│   ├── app_controller.py      # 总控：编排对话 / 状态更新 / 评估
│   ├── llm_service.py         # 对话 LLM 封装
│   ├── psychological_engine.py# 心理状态分析器（CBT 五维）
│   ├── assessment_module.py   # 对话后五维评估
│   ├── report_generator.py    # 评估结果 → 文本报告
│   ├── scenario_manager.py    # 场景加载
│   └── config_manager.py      # 配置读写
└── scenarios/
    └── simple_case_1.json     # 示例场景：与朋友吵架的小明
```

---

## 自己加一个场景

在 `scenarios/` 下新建 JSON，字段照 `simple_case_1.json` 抄，改掉 `id`、`name`、`difficulty` 和 `ai_role` 即可，程序启动时会自动扫描。

`personality_prompt` 是角色表现的灵魂，建议写清：

- 年龄段语言特征
- 当下的情绪底色
- 允许的防御方式（回避？反问？沉默？）
- 禁止的表现（比如"不要一次把所有心里话说完"）

---

## 已知问题

1. **模型名会随供应商下线。** `deepseek-chat` 已于 2026-07-24 停止服务，请改用 `deepseek-flash`。
2. **思考模式会吃掉 `max_tokens`。** `deepseek-flash` 默认开启思考模式，而对话环节只给了 200 tokens，可能导致回复为空。若遇到，二选一：
   - 换成非思考模型（推荐 `qwen-plus-character`）；
   - 或在 `llm_service.py` 的调用里加 `extra_body={"thinking": {"type": "disabled"}}`，同时放宽 `max_tokens`。
3. **分析与评估环节只发 system 消息**，不带 user 消息。多数 OpenAI 兼容实现可以接受，个别供应商会返回 400。
4. **分析和评估强制要求 JSON 模式**（`response_format={"type": "json_object"}`）。供应商不支持该参数时，这两步会失败，报告无法生成。

---

## 打包

```bash
pyinstaller --onefile --noconsole --add-data "scenarios;scenarios" --name "小学生心理委员AI培训" gui_app.py
```

打包用的环境请装干净（只装 `requirements.txt` 里的依赖）。若从庞杂的全局环境打包，会把 torch、tensorflow 之类的无关包一起塞进去，体积从 30MB 涨到 460MB 以上。

---

## 致谢与声明

- 本项目用于**心理委员朋辈辅导技能训练**，AI 角色均为虚构，不涉及真实学生数据。
- 评估结果由大模型生成，**仅供教学参考，不构成心理诊断**。
- 心理委员的职责边界是倾听、陪伴、识别与转介；发现风险信号时，请及时上报心理老师。

## 许可

MIT License，详见 [LICENSE](LICENSE)。
