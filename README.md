# 投诉根因反向追溯系统

## Complaint Root Cause Trace System

用 LLM 从患者投诉文本向上游追溯问题根因，生成"投诉的投诉"反向报告，帮助医院从源头解决问题。

## 项目描述

### English

**Complaint Root Cause Trace System** uses Large Language Models (LLM) to perform upstream root cause analysis on patient complaints. Instead of simply addressing the surface-level complaint, the system traces the causal chain to identify underlying issues in hospital processes, systems, personnel, and management—generating a "complaint about the complaint" report that helps hospitals solve problems at their source.

### 中文

本系统针对医院投诉管理场景，创新性地采用"反向追溯"方法。当收到患者投诉时，系统不仅记录投诉内容，更通过 Chain-of-Thought 因果链推理，从**流程、系统、人员、管理**四个维度向上游追溯根本原因，生成结构化的反向报告。

**核心价值**：
- 将被动投诉处理转变为主动根因治理
- 帮助医院管理层快速定位系统性问题
- 为质量改进提供数据支撑

## 功能特性

- **因果链推理**：使用 Chain-of-Thought Prompting 自动追溯投诉根因，支持 3 层深度追溯
- **多维度分类**：将根因分类为流程（PROCESS）、系统（SYSTEM）、人员（PERSONNEL）、管理（MANAGEMENT）四大类
- **智能优先级**：自动为根因分配高/中/低处理优先级
- **多格式支持**：支持 CSV、JSON、HTML、Markdown 多种输出格式
- **交互模式**：支持 CLI 批量分析和交互式实时分析
- **Web 界面**：提供轻量 Web 界面上传和分析投诉文件
- **统计概览**：生成投诉分析统计概览，包括分类分布、热门根因、高频科室
- **缓存优化**：基于投诉文本 hash 缓存因果链结果，支持禁用缓存重新分析
- **并发处理**：支持批量投诉并发调用 LLM，提升分析效率

## 系统要求

- Python 3.10+
- OpenAI API Key 或 Anthropic API Key（二选一）

## 安装

### 1. 克隆项目

```bash
git clone <repository-url>
cd complaint-root-cause-tracer
```

### 2. 创建虚拟环境

```bash
# Linux / Mac
python -m venv .venv
source .venv/bin/activate

# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置 API Key

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 填入您的 API Key
# OpenAI
OPENAI_API_KEY=sk-xxxxx

# 或 Anthropic
ANTHROPIC_API_KEY=sk-ant-xxxxx
```

支持的模型：
- OpenAI: `gpt-4o`, `gpt-4o-mini`（默认）
- Anthropic: `claude-3-5-sonnet`, `claude-sonnet`

### 5. (可选) 配置 config.yaml

如需精细控制，可创建 `config.yaml`：

```yaml
llm:
  model: gpt-4o
  temperature: 0.7
  max_tokens: 1024

analysis:
  max_depth: 3        # 因果链最大追溯层数
  cache_enabled: true # 是否启用缓存
  parallel: 1         # 并发处理数量

report:
  default_format: json
  output_dir: output

logging:
  level: INFO
  file: logs/app.log

web:
  port: 5000
  debug: false
```

**配置优先级**：命令行参数 > 环境变量 > config.yaml > 默认值

## 快速开始

### CLI 模式

```bash
# 分析单个文件
python -m src.cli analyze --input data/sample_complaints.csv --output report.html --format html

# 批量分析目录
python -m src.cli batch --input data/ --output reports/ --format json

# 交互模式（逐条输入投诉）
python -m src.cli interactive

# 指定模型和深度
python -m src.cli analyze -i data/sample_complaints.csv -m claude --max-depth 4

# 禁用缓存强制重新分析
python -m src.cli analyze -i data/sample_complaints.csv --no-cache

# 并发加速（5个并发）
python -m src.cli analyze -i data/sample_complaints.csv -p 5

# 详细日志
python -m src.cli analyze -i data/sample_complaints.csv -v
```

### Web 界面

```bash
# 启动 Web 服务
python -m src.web_app --port 5000

# 开启调试模式
python -m src.web_app --port 5000 --debug
```

然后访问 http://localhost:5000，上传 CSV/Excel 投诉文件查看分析报告。

### Python API

```python
from src.engine import ComplaintAnalysisEngine
from src.models import Complaint
from src.llm_client import ModelFactory

# 初始化引擎
client = ModelFactory.create_client("openai")  # 或 "anthropic"
engine = ComplaintAnalysisEngine(llm_client=client)

# 分析单条投诉
complaint = Complaint(
    id="C0001",
    timestamp="2024-01-15 10:30:00",
    complainant="患者张先生",
    content="药房取药等待时间过长，将近两个小时",
    department="药房",
    handling_result=""
)
result = engine.analyze_single(complaint)

print(f"成功: {result.success}")
print(f"摘要: {result.report.get_summary()}")
print(f"因果链数: {len(result.chains)}")
print(f"分类根因数: {len(result.classified_causes)}")

# 批量分析
engine.load_complaints("data/sample_complaints.csv")
results = engine.analyze()
stats = engine.get_statistics()
print(f"成功率: {stats.successful_complaints / stats.total_complaints * 100:.1f}%")
```

## 示例输出

### 输入示例

投诉文本：`药房取药等待时间过长，将近两个小时`

### 输出示例（JSON 报告摘要）

```json
{
  "complaint_id": "C0001",
  "department": "药房",
  "summary": "患者反映药房取药等待时间过长（近2小时），根因指向窗口开放不足及发药流程繁琐",
  "causality_chains": [
    {
      "level": 1,
      "effect": "患者反映取药等待时间过长",
      "cause": "窗口开放不足",
      "reasoning": "高峰时段窗口配置与患者流量不匹配"
    },
    {
      "level": 2,
      "effect": "窗口开放不足",
      "cause": "排班人员配置不合理",
      "reasoning": "未基于历史数据进行动态排班"
    }
  ],
  "root_causes": [
    {"category": "PROCESS", "subtype": "药房流程", "priority": "HIGH"},
    {"category": "MANAGEMENT", "subtype": "排班管理", "priority": "MEDIUM"}
  ],
  "recommendations": [
    {"category": "process", "priority": "HIGH", "suggestion": "优化取药流程，建议增加窗口或分流患者"},
    {"category": "management", "priority": "MEDIUM", "suggestion": "完善排班管理制度，基于就诊数据动态调整"}
  ]
}
```

### CLI 输出示例

```
投诉 C0001 分析成功
  摘要: 患者反映药房取药等待时间过长（近2小时），根因指向窗口开放不足及发药流程繁琐

分析统计
  总投诉数: 20
  成功: 20
  失败: 0
  成功率: 100.0%
  总因果链数: 45
  分析耗时: 12.35秒

根因分类分布
  process: 15条 (33.3%)
  management: 12条 (26.7%)
  personnel: 10条 (22.2%)
  system: 8条 (17.8%)

科室分布
  药房: 5条
  急诊: 4条
  收费处: 3条
  ...
```

## 项目结构

```
complaint-root-cause-tracer/
├── src/
│   ├── __init__.py
│   ├── models.py          # 数据模型（Complaint、AnalysisResult）
│   ├── loaders.py         # 数据加载器（CSV/Excel）
│   ├── preprocessor.py    # 文本预处理
│   ├── llm_client.py      # LLM 客户端封装（OpenAI / Anthropic）
│   ├── taxonomy.py        # 根因分类体系
│   ├── reasoning.py       # Chain-of-Thought 因果链推理引擎
│   ├── classifier.py      # 根因分类器 + 优先级分配
│   ├── reporter.py        # 报告生成器 + Jinja2 模板
│   ├── engine.py          # 主分析引擎（整合全流程）
│   ├── cli.py             # CLI 命令行工具（click）
│   ├── web_app.py         # Flask Web 应用
│   ├── logger.py          # 日志模块
│   ├── config.py          # 配置管理
│   ├── stats.py           # 统计概览
│   ├── sample_data.py     # 示例数据生成器
│   ├── cache.py           # LLM 响应缓存
│   └── exporters/         # 多格式导出器
│       ├── csv_exporter.py
│       ├── json_exporter.py
│       ├── html_exporter.py
│       └── markdown_exporter.py
├── data/                  # 数据目录
│   └── sample_complaints.csv
├── templates/              # Jinja2 报告模板
├── tests/                 # 单元测试
├── bin/
│   └── analyze.py         # CLI 入口脚本
├── logs/                  # 日志目录
├── output/                # 输出报告目录
├── requirements.txt
├── .env.example
├── config.yaml.example
└── README.md
```

## 根因分类体系

| 类别 | 说明 | 子类型示例 |
|------|------|----------|
| 流程 (PROCESS) | 业务流程问题 | 预约流程、就诊流程、出入院流程、转科流程 |
| 系统 (SYSTEM) | 信息系统问题 | HIS系统、电子病历、叫号系统、LIS/PACS |
| 人员 (PERSONNEL) | 人员服务问题 | 医生态度、沟通能力、服务意识 |
| 管理 (MANAGEMENT) | 管理问题 | 排班不合理、资源配置、绩效制度 |

## 配置说明

| 配置项 | 环境变量 | 默认值 | 说明 |
|--------|----------|--------|------|
| API Key | `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | - | LLM API 密钥 |
| 模型 | `LLM_MODEL` | gpt-4o | 使用的模型 |
| 最大深度 | `MAX_DEPTH` | 3 | 因果链最大追溯层数 |
| 缓存 | `CACHE_ENABLED` | true | 是否启用缓存 |
| 并发数 | `PARALLEL` | 1 | 并发处理数量 |
| 默认格式 | `DEFAULT_FORMAT` | json | 报告默认格式 |
| 日志级别 | `LOG_LEVEL` | INFO | DEBUG/INFO/WARNING |
| Web 端口 | `WEB_PORT` | 5000 | Web 服务端口 |

## 数据格式

### CSV 格式

```csv
id,timestamp,complainant,content,department,handling_result
C0001,2024-01-15 10:30:00,患者张先生,药房取药等待时间过长将近两个小时,药房,
C0002,2024-01-15 14:20:00,患者李女士,医生回答问题不够耐心,内科,
C0003,2024-01-16 09:15:00,患者王先生,检查结果出得太慢等了一周,检验科,
```

### Excel 格式

支持 `.xlsx` / `.xls`，列名与 CSV 相同。

## 许可证

本项目仅供学习和研究使用。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
