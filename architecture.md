# 投诉根因反向追溯系统 - 架构文档

## 系统概述

本系统采用**模块化分层架构**，将投诉分析流程拆分为独立可复用的组件，通过清晰的数据流将各模块串联。

## 整体架构

```
┌─────────────────────────────────────────────────────────┐
│                      CLI / Web                          │
│                   (src/cli.py / web_app.py)             │
└─────────────────────┬───────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                  分析引擎 (Engine)                        │
│                   src/engine.py                          │
│  整合数据加载→预处理→因果推理→分类→报告生成全流程        │
└─────────────────────┬───────────────────────────────────┘
                      │
          ┌───────────┼───────────┬──────────────┐
          ▼           ▼           ▼              ▼
    ┌──────────┐ ┌─────────┐ ┌─────────┐  ┌──────────┐
    │ 数据加载 │ │  预处理  │ │ LLM客户端│  │  缓存    │
    │ loaders  │ │preprocessor│ │llm_client│  │  cache  │
    └────┬─────┘ └────┬────┘ └────┬────┘  └────┬─────┘
         │            │           │             │
         └────────────┼───────────┘             │
                      │                         │
         ┌────────────▼─────────────────────────┐
         │         因果链推理 (Reasoning)        │
         │         src/reasoning.py             │
         │    ChainOfThoughtEngine               │
         │    - 5Why 分析法                      │
         │    - Chain-of-Thought Prompting       │
         └────────────┬─────────────────────────┘
                      │
         ┌────────────▼─────────────────────────┐
         │         根因分类 (Classifier)         │
         │         src/classifier.py            │
         │    - RootCauseClassifier              │
         │    - PriorityAssigner                │
         └────────────┬─────────────────────────┘
                      │
         ┌────────────▼─────────────────────────┐
         │         报告生成 (Reporter)           │
         │         src/reporter.py              │
         │    - ReverseReport                   │
         │    - ReportGenerator                 │
         └─────────────────────────────────────┘
```

## 核心模块

### 1. 数据模型 (`src/models.py`)

**Complaint** 数据类，定义投诉信息的核心数据结构：

| 字段 | 类型 | 说明 |
|------|------|------|
| id | str | 投诉唯一标识 |
| timestamp | str | 投诉时间 |
| complainant | str | 投诉人 |
| content | str | 投诉内容（核心分析字段） |
| department | str | 投诉科室 |
| handling_result | str | 处理结果 |

### 2. 数据加载器 (`src/loaders.py`)

支持多种数据源：

- **CSVLoader**：从 CSV 文件加载投诉数据，支持 utf-8 和 gbk 编码
- **ExcelLoader**：从 Excel 文件加载投诉数据
- **DataSourceFactory**：工厂类，根据文件扩展名自动选择对应加载器

### 3. 文本预处理 (`src/preprocessor.py`)

**ComplaintPreprocessor** 负责：

- `sentence_split()`：长文本分句处理
- `deduplicate()`：去除重复投诉
- `normalize()`：文本标准化（去除特殊字符、统一编码）
- `extract_keywords()`：关键词提取定位投诉主题

### 4. LLM 客户端 (`src/llm_client.py`)

```
LLMClient (基类)
├── OpenAIClient  → 调用 GPT-4o / GPT-4o-mini
└── AnthropicClient → 调用 Claude-3.5-Sonnet / Claude-Sonnet

ModelFactory：根据配置返回对应客户端
retry_with_backoff：指数退避重试装饰器
```

### 5. 根因分类体系 (`src/taxonomy.py`)

四大根因分类：

```
RootCauseCategory (枚举)
├── PROCESS (流程问题)
│   ├── APPOINTMENT_FLOW (预约流程)
│   ├── CONSULTATION_FLOW (就诊流程)
│   ├── DISCHARGE_FLOW (出入院流程)
│   └── TRANSFER_FLOW (转科流程)
├── SYSTEM (系统问题)
│   ├── HIS_SYSTEM (HIS系统)
│   ├── EMR_SYSTEM (电子病历)
│   ├── CALL_SYSTEM (叫号系统)
│   └── LIS_PACS (检验影像系统)
├── PERSONNEL (人员问题)
│   ├── ATTITUDE (服务态度)
│   ├── COMMUNICATION (沟通能力)
│   └── SERVICE_AWARENESS (服务意识)
└── MANAGEMENT (管理问题)
    ├── SCHEDULING (排班管理)
    ├── RESOURCE_ALLOCATION (资源配置)
    └── PERFORMANCE (绩效考核)
```

### 6. 因果链推理引擎 (`src/reasoning.py`)

**ChainOfThoughtEngine** 是系统的核心，负责：

- 使用 **5Why 分析法**引导 LLM 进行深度因果追溯
- 支持配置 **max_depth**（默认 3 层）限制追溯深度
- 输出 **CausalityChain** 列表，每条链包含 effect/cause/reasoning/level

**推理 Prompt 设计**：
- System Prompt 包含因果链格式说明
- 引导 LLM 逐步推理：表象问题 → 直接原因 → 根本原因
- 支持按科室定制推理上下文

### 7. 根因分类器 (`src/classifier.py`)

**RootCauseClassifier**：将因果链映射到根因分类体系

**PriorityAssigner**：根据根因严重程度分配处理优先级（高/中/低）

### 8. 报告生成器 (`src/reporter.py`)

**ReverseReport** 数据结构：
- 投诉摘要
- 因果链列表
- 根因分类分布
- 处理建议

**ReportGenerator**：
- `generate()`：生成结构化报告
- `render()`：使用 Jinja2 模板渲染 HTML/Text 报告

### 9. 主分析引擎 (`src/engine.py`)

**ComplaintAnalysisEngine** 整合全流程：

```
Step 1: 预处理 (preprocessor)
Step 2: 因果链推理 (reasoning_engine.trace)
Step 3: 根因分类 (classifier.classify_chain)
Step 4: 生成建议 (_generate_recommendations)
Step 5: 报告生成 (report_generator.generate)
```

**容错机制**：单条投诉分析失败不影响整体批量分析

### 10. 配置管理 (`src/config.py`)

```
ConfigLoader (单例模式)
优先级：CLI参数 > 环境变量 > config.yaml > 默认值
```

### 11. 日志 (`src/logger.py`)

- 文件日志 + 控制台日志
- 自定义异常类：AnalysisError、LLMError、DataLoadError
- 支持 DEBUG/INFO/WARNING/ERROR 级别

## 数据流

```
投诉文本输入
     │
     ▼
┌─────────────┐
│  文本预处理  │ ← 关键词提取 + 文本标准化
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ LLM 因果链   │ ← Chain-of-Thought Prompting
│   推理       │   支持 5Why 分析法
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  根因分类    │ ← 映射到四大根因类别
│             │ ← 分配处理优先级
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  报告生成    │ ← 结构化 JSON/HTML/Text/Markdown
└─────────────┘
```

## 设计模式

| 模式 | 应用位置 | 说明 |
|------|----------|------|
| 工厂模式 | `ModelFactory`, `DataSourceFactory`, `ExporterFactory` | 根据输入类型返回对应产品类 |
| 单例模式 | `ConfigLoader` | 全局唯一配置实例 |
| 策略模式 | `LLMClient` 基类 | 不同 LLM 后端可替换 |
| 模板方法 | `ReportGenerator.render` | 统一渲染流程，支持多格式 |
| 装饰器 | `retry_with_backoff` | LLM 调用重试逻辑 |

## 性能优化

1. **LLM 响应缓存** (`src/cache.py`)：基于投诉内容 hash 缓存因果链结果
2. **并发处理**：使用 `ThreadPoolExecutor` 并发调用 LLM
3. **批量容错**：单条失败不影响整体

## 扩展点

1. **新增 LLM 后端**：继承 `LLMClient` 基类，实现 `chat()` 方法
2. **新增导出格式**：继承 `BaseExporter`，注册到 `ExporterFactory`
3. **新增根因分类**：修改 `src/taxonomy.py` 中的枚举和 JSON 配置
4. **自定义 Prompt**：修改 `src/reasoning.py` 中的 `_build_prompt()` 方法
