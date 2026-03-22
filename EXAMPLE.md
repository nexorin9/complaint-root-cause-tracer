# 使用示例 - 投诉根因反向追溯系统

本文档演示如何使用投诉根因反向追溯系统对投诉文本进行根因分析。

## 快速开始

### 1. 环境准备

```bash
# 安装依赖
pip install -r requirements.txt

# 配置 API Key
cp .env.example .env
# 编辑 .env 文件，填入您的 OpenAI 或 Anthropic API Key
```

### 2. CLI 命令行使用

#### 分析单个投诉文件

```bash
# 使用示例数据进行分析
python bin/analyze.py --input data/example_complaints.csv --output output/

# 指定模型
python bin/analyze.py --input data/example_complaints.csv --model gpt-4o

# 指定最大追溯深度
python bin/analyze.py --input data/example_complaints.csv --max-depth 4
```

#### 批量分析

```bash
# 批量分析多个文件
python bin/analyze.py --batch --input data/*.csv --output output/

# 导出不同格式
python bin/analyze.py --input data/example_complaints.csv --format json --output output/
python bin/analyze.py --input data/example_complaints.csv --format html --output output/
python bin/analyze.py --input data/example_complaints.csv --format markdown --output output/
```

#### 交互模式

```bash
# 进入交互式分析模式
python bin/analyze.py --interactive

# 在交互模式中可以：
# - 输入投诉内容，实时分析根因
# - 输入 history 查看分析历史
# - 输入 stats 查看统计信息
# - 输入 export 导出报告
# - 输入 quit 退出
```

### 3. Web 界面使用

```bash
# 启动 Web 服务
python -m src.web_app --port 5000

# 访问 http://localhost:5000
# - 上传 CSV/Excel 格式的投诉文件
# - 查看生成的根因分析报告
```

### 4. Python API 使用

```python
from src.loaders import CSVLoader
from src.preprocessor import ComplaintPreprocessor
from src.reasoning import ChainOfThoughtEngine
from src.classifier import RootCauseClassifier
from src.reporter import ReportGenerator

# 1. 加载投诉数据
loader = CSVLoader()
complaints = loader.load("data/example_complaints.csv")

# 2. 预处理
preprocessor = ComplaintPreprocessor()
processed = preprocessor.preprocess(complaints[0])

# 3. 因果链推理
engine = ChainOfThoughtEngine(model="gpt-4o")
chains = engine.trace(processed["content"])

# 4. 根因分类
classifier = RootCauseClassifier()
causes = classifier.classify_report(chains)

# 5. 生成报告
generator = ReportGenerator()
report = generator.generate(complaints[0], chains, causes)

# 6. 输出结果
print(report.to_json())
```

## 示例数据说明

### 示例投诉数据 (data/example_complaints.csv)

包含 5 条典型投诉：

| ID | 科室 | 投诉类型 | 说明 |
|----|------|----------|------|
| E0001 | 内科 | 系统问题 | 预约系统崩溃，无法挂号 |
| E0002 | 影像科 | 流程问题 | CT报告5天后才出 |
| E0003 | 外科 | 人员问题 | 医生态度不佳 |
| E0004 | 药房 | 管理问题 | 药品断货 |
| E0005 | 收费处 | 综合问题 | 收费不透明 |

### 示例报告 (data/example_output/)

每个投诉对应一个 JSON 格式的分析报告，结构如下：

```json
{
  "complaint_id": "E0001",
  "complaint_content": "...",
  "department": "内科",
  "causality_chains": [...],
  "classified_causes": [...],
  "recommendations": [...],
  "summary": "...",
  "category_distribution": {...}
}
```

## 报告解读

### 因果链分析

系统通过 Chain-of-Thought 推理，自动生成多层因果链：

```
表现层：预约系统崩溃 → 原因层：系统维护不及时 → 根因层：IT资源投入不足
```

### 根因分类

识别出的根因分为四大类：

- **流程问题 (process)**：预约、就诊、入出院、取药等流程
- **系统问题 (system)**：HIS、LIS、PACS 等信息系统
- **人员问题 (personnel)**：医生、护士、技师等服务态度
- **管理问题 (management)**：资源配置、排班、培训、监督

### 处理建议

每条建议包含：
- **优先级**：高/中/低
- **建议内容**：具体的改进措施
- **依据**：对应的问题根因

## 高级用法

### 使用 Claude 模型

```bash
python bin/analyze.py --input data/example_complaints.csv --model claude
```

### 禁用缓存

```bash
python bin/analyze.py --input data/example_complaints.csv --no-cache
```

### 并发处理

```bash
python bin/analyze.py --input data/example_complaints.csv --parallel 5
```

### 查看详细日志

```bash
python bin/analyze.py --input data/example_complaints.csv --verbose
```

## 常见问题

### Q: API 调用失败怎么办？

检查：
1. `.env` 文件中的 API Key 是否正确
2. 网络连接是否正常
3. API Key 额度是否充足

### Q: 如何处理大量投诉数据？

建议：
1. 使用 `--parallel` 参数启用并发处理
2. 启用 `--no-cache` 避免缓存干扰
3. 分批次处理避免 API 限流

### Q: 报告格式可以自定义吗？

可以。修改 `templates/report_template.j2` 文件可自定义 HTML 报告模板。

## 下一步

- 查看 [README.md](./README.md) 了解完整项目文档
- 查看 `src/` 目录下的模块源码
- 查看 `tests/` 目录下的单元测试
