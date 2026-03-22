# Complaint Root Cause Trace System

## Complaint Root Cause Trace System

Uses LLM to perform upstream root cause analysis on patient complaint text, generating a "complaint about the complaint" reverse report to help hospitals solve problems at their source.

## Project Description

### English

**Complaint Root Cause Trace System** uses Large Language Models (LLM) to perform upstream root cause analysis on patient complaints. Instead of simply addressing the surface-level complaint, the system traces the causal chain to identify underlying issues in hospital processes, systems, personnel, and management—generating a "complaint about the complaint" report that helps hospitals solve problems at their source.

### 中文

This system addresses the hospital complaint management scenario with an innovative "reverse tracing" approach. When a patient complaint is received, the system not only records the complaint content but also uses Chain-of-Thought causal reasoning to trace root causes upstream across four dimensions: **process, system, personnel, and management**, generating a structured reverse report.

**Core Value**:
- Transform passive complaint handling into proactive root cause governance
- Help hospital management quickly identify systemic issues
- Provide data support for quality improvement

## Features

- **Causal Chain Reasoning**: Uses Chain-of-Thought Prompting for automatic complaint root cause tracing, supporting 3 levels of deep tracing
- **Multi-dimensional Classification**: Classifies root causes into four categories: PROCESS, SYSTEM, PERSONNEL, MANAGEMENT
- **Smart Priority**: Automatically assigns HIGH/MEDIUM/LOW processing priority to root causes
- **Multi-format Support**: Supports CSV, JSON, HTML, Markdown output formats
- **Interactive Mode**: Supports CLI batch analysis and interactive real-time analysis
- **Web Interface**: Provides a lightweight web interface for uploading and analyzing complaint files
- **Statistics Overview**: Generates complaint analysis statistics including category distribution, top root causes, and high-frequency departments
- **Cache Optimization**: Caches causal chain results based on complaint text hash, supports disabling cache for re-analysis
- **Concurrent Processing**: Supports batch complaint concurrent LLM calls for improved analysis efficiency

## System Requirements

- Python 3.10+
- OpenAI API Key or Anthropic API Key (choose one)

## Installation

### 1. Clone the Project

```bash
git clone <repository-url>
cd complaint-root-cause-tracer
```

### 2. Create Virtual Environment

```bash
# Linux / Mac
python -m venv .venv
source .venv/bin/activate

# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API Key

```bash
# Copy environment variable template
cp .env.example .env

# Edit .env to add your API Key
# OpenAI
OPENAI_API_KEY=sk-xxxxx

# Or Anthropic
ANTHROPIC_API_KEY=sk-ant-xxxxx
```

Supported models:
- OpenAI: `gpt-4o`, `gpt-4o-mini` (default)
- Anthropic: `claude-3-5-sonnet`, `claude-sonnet`

### 5. (Optional) Configure config.yaml

For fine-grained control, create `config.yaml`:

```yaml
llm:
  model: gpt-4o
  temperature: 0.7
  max_tokens: 1024

analysis:
  max_depth: 3        # Maximum causal chain tracing depth
  cache_enabled: true # Whether to enable caching
  parallel: 1         # Number of concurrent processes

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

**Configuration Priority**: Command line arguments > Environment variables > config.yaml > Default values

## Quick Start

### CLI Mode

```bash
# Analyze a single file
python -m src.cli analyze --input data/sample_complaints.csv --output report.html --format html

# Batch analyze a directory
python -m src.cli batch --input data/ --output reports/ --format json

# Interactive mode (enter complaints one by one)
python -m src.cli interactive

# Specify model and depth
python -m src.cli analyze -i data/sample_complaints.csv -m claude --max-depth 4

# Disable cache to force re-analysis
python -m src.cli analyze -i data/sample_complaints.csv --no-cache

# Concurrent acceleration (5 concurrent)
python -m src.cli analyze -i data/sample_complaints.csv -p 5

# Verbose logging
python -m src.cli analyze -i data/sample_complaints.csv -v
```

### Web Interface

```bash
# Start Web service
python -m src.web_app --port 5000

# Enable debug mode
python -m src.web_app --port 5000 --debug
```

Then visit http://localhost:5000, upload CSV/Excel complaint file to view analysis report.

### Python API

```python
from src.engine import ComplaintAnalysisEngine
from src.models import Complaint
from src.llm_client import ModelFactory

# Initialize engine
client = ModelFactory.create_client("openai")  # or "anthropic"
engine = ComplaintAnalysisEngine(llm_client=client)

# Analyze single complaint
complaint = Complaint(
    id="C0001",
    timestamp="2024-01-15 10:30:00",
    complainant="Patient Mr. Zhang",
    content="Pharmacy wait time too long, almost two hours",
    department="Pharmacy",
    handling_result=""
)
result = engine.analyze_single(complaint)

print(f"Success: {result.success}")
print(f"Summary: {result.report.get_summary()}")
print(f"Causal chain count: {len(result.chains)}")
print(f"Classified cause count: {len(result.classified_causes)}")

# Batch analysis
engine.load_complaints("data/sample_complaints.csv")
results = engine.analyze()
stats = engine.get_statistics()
print(f"Success rate: {stats.successful_complaints / stats.total_complaints * 100:.1f}%")
```

## Example Output

### Input Example

Complaint text: `Pharmacy wait time too long, almost two hours`

### Output Example (JSON Report Summary)

```json
{
  "complaint_id": "C0001",
  "department": "Pharmacy",
  "summary": "Patient reported pharmacy wait time too long (nearly 2 hours), root cause points to insufficient windows and complex dispensing process",
  "causality_chains": [
    {
      "level": 1,
      "effect": "Patient reported long pharmacy wait time",
      "cause": "Insufficient windows open",
      "reasoning": "Window configuration does not match patient flow during peak hours"
    },
    {
      "level": 2,
      "effect": "Insufficient windows open",
      "cause": "Unreasonable staffing configuration",
      "reasoning": "No dynamic scheduling based on historical data"
    }
  ],
  "root_causes": [
    {"category": "PROCESS", "subtype": "Pharmacy process", "priority": "HIGH"},
    {"category": "MANAGEMENT", "subtype": "Scheduling management", "priority": "MEDIUM"}
  ],
  "recommendations": [
    {"category": "process", "priority": "HIGH", "suggestion": "Optimize dispensing process, consider adding windows or diverting patients"},
    {"category": "management", "priority": "MEDIUM", "suggestion": "Improve scheduling management system, dynamically adjust based on visit data"}
  ]
}
```

### CLI Output Example

```
Complaint C0001 analyzed successfully
  Summary: Patient reported pharmacy wait time too long (nearly 2 hours), root cause points to insufficient windows open and complex dispensing process

Analysis Statistics
  Total complaints: 20
  Success: 20
  Failed: 0
  Success rate: 100.0%
  Total causal chains: 45
  Analysis time: 12.35 seconds

Root Cause Category Distribution
  process: 15 (33.3%)
  management: 12 (26.7%)
  personnel: 10 (22.2%)
  system: 8 (17.8%)

Department Distribution
  Pharmacy: 5
  Emergency: 4
  Billing: 3
  ...
```

## Project Structure

```
complaint-root-cause-tracer/
├── src/
│   ├── __init__.py
│   ├── models.py          # Data models (Complaint, AnalysisResult)
│   ├── loaders.py         # Data loaders (CSV/Excel)
│   ├── preprocessor.py    # Text preprocessing
│   ├── llm_client.py      # LLM client wrapper (OpenAI / Anthropic)
│   ├── taxonomy.py        # Root cause classification system
│   ├── reasoning.py       # Chain-of-Thought causal chain reasoning engine
│   ├── classifier.py      # Root cause classifier + priority assignment
│   ├── reporter.py        # Report generator + Jinja2 templates
│   ├── engine.py          # Main analysis engine (integrates full workflow)
│   ├── cli.py             # CLI command tool (click)
│   ├── web_app.py         # Flask Web application
│   ├── logger.py          # Logging module
│   ├── config.py          # Configuration management
│   ├── stats.py           # Statistics overview
│   ├── sample_data.py     # Sample data generator
│   ├── cache.py           # LLM response cache
│   └── exporters/         # Multi-format exporters
│       ├── csv_exporter.py
│       ├── json_exporter.py
│       ├── html_exporter.py
│       └── markdown_exporter.py
├── data/                  # Data directory
│   └── sample_complaints.csv
├── templates/              # Jinja2 report templates
├── tests/                 # Unit tests
├── bin/
│   └── analyze.py         # CLI entry script
├── logs/                  # Log directory
├── output/                # Output report directory
├── requirements.txt
├── .env.example
├── config.yaml.example
└── README.md
```

## Root Cause Classification System

| Category | Description | Subtype Examples |
|----------|-------------|-----------------|
| PROCESS | Business process issues | Appointment process, visit process, admission/discharge process, transfer process |
| SYSTEM | Information system issues | HIS system, electronic medical records, queue calling system, LIS/PACS |
| PERSONNEL | Personnel service issues | Doctor attitude, communication ability, service awareness |
| MANAGEMENT | Management issues | Unreasonable scheduling, resource allocation, performance system |

## Configuration Reference

| Config Item | Environment Variable | Default | Description |
|------------|---------------------|---------|-------------|
| API Key | `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | - | LLM API key |
| Model | `LLM_MODEL` | gpt-4o | Model to use |
| Max Depth | `MAX_DEPTH` | 3 | Maximum causal chain tracing depth |
| Cache | `CACHE_ENABLED` | true | Whether to enable caching |
| Parallel | `PARALLEL` | 1 | Number of concurrent processes |
| Default Format | `DEFAULT_FORMAT` | json | Report default format |
| Log Level | `LOG_LEVEL` | INFO | DEBUG/INFO/WARNING |
| Web Port | `WEB_PORT` | 5000 | Web service port |

## Data Format

### CSV Format

```csv
id,timestamp,complainant,content,department,handling_result
C0001,2024-01-15 10:30:00,Patient Mr. Zhang,Pharmacy wait time too long nearly two hours,Pharmacy,
C0002,2024-01-15 14:20:00,Patient Mrs. Li,Doctor not patient enough when answering questions,Internal Medicine,
C0003,2024-01-16 09:15:00,Patient Mr. Wang,Test results too slow waited a week,Laboratory,
```

### Excel Format

Supports `.xlsx` / `.xls`, column names same as CSV.

## License

This project is for learning and research purposes only.

---

## Support the Author

If you find this project helpful, feel free to support the author!
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Currency | Address |
|----------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
