# 示例数据说明

本目录包含投诉根因反向追溯系统的示例数据。

## 文件说明

| 文件 | 说明 |
|------|------|
| `sample_complaints.csv` | 完整的示例投诉数据（20条） |
| `example_complaints.csv` | 示例投诉数据（5条，用于快速演示） |
| `root_cause_taxonomy.json` | 根因分类体系配置 |
| `example_output/` | 示例报告输出目录 |

## 投诉数据格式

投诉数据支持 CSV 和 Excel 格式，字段说明如下：

| 字段名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| id | 字符串 | 是 | 投诉唯一标识，如 C0001 |
| timestamp | 字符串 | 是 | 投诉时间，格式：YYYY-MM-DD HH:MM:SS |
| complainant | 字符串 | 是 | 投诉人姓名 |
| content | 字符串 | 是 | 投诉内容文本 |
| department | 字符串 | 是 | 被投诉科室 |
| handling_result | 字符串 | 否 | 处理结果（可选） |

### CSV 格式示例

```csv
id,timestamp,complainant,content,department,handling_result
C0001,2026-03-22 10:30:00,张三,等了2小时还没轮到我看病,内科,
C0002,2026-03-22 11:00:00,李四,医生服务态度很差,外科,
```

### Excel 格式要求

- 支持 .xlsx 格式
- 第一行必须为表头
- 数据从第二行开始

## 示例数据示例

`example_complaints.csv` 包含 5 条典型投诉，覆盖以下场景：

1. **流程问题**：预约系统崩溃导致无法挂号
2. **系统问题**：检查报告延迟获取
3. **人员问题**：医生态度不佳
4. **管理问题**：药品缺货
5. **综合问题**：收费不透明

## 根因分类体系

`root_cause_taxonomy.json` 定义了四大类根因：

| 类别 | 代码 | 说明 |
|------|------|------|
| 流程问题 | process | 预约、就诊、入出院、取药等流程问题 |
| 系统问题 | system | HIS、LIS、PACS 等系统故障 |
| 人员问题 | personnel | 医生、护士、技师等服务问题 |
| 管理问题 | management | 资源配置、排班、培训、监督等管理问题 |

详见 [根因分类体系文档](./root_cause_taxonomy.json)。

## 使用示例

```python
from src.loaders import CSVLoader
from src.models import Complaint

# 加载示例数据
loader = CSVLoader()
complaints = loader.load("data/example_complaints.csv")

# 查看投诉列表
for c in complaints:
    print(f"{c.id}: {c.content[:30]}...")
```

## 注意事项

1. CSV 文件编码支持 UTF-8 和 GBK
2. 时间戳格式支持多种形式，会自动解析
3. 空字段会使用默认值填充
