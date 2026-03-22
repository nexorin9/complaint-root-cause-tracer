#!/usr/bin/env python3
"""
投诉根因反向追溯系统 - CLI入口脚本

Usage:
    python bin/analyze.py --help
    python bin/analyze.py analyze --input data/sample_complaints.csv
    python bin/analyze.py batch --input-dir data/
    python bin/analyze.py interactive
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 导入并启动CLI
from src.cli import cli

if __name__ == "__main__":
    cli()