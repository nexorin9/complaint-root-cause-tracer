"""文本预处理模块单元测试"""

import pytest
from datetime import datetime

from src.models import Complaint
from src.preprocessor import ComplaintPreprocessor


@pytest.fixture
def preprocessor():
    """创建预处理器实例"""
    return ComplaintPreprocessor(max_sentence_length=200)


@pytest.fixture
def sample_complaint():
    """创建示例投诉"""
    return Complaint(
        id="C001",
        timestamp=datetime.now(),
        complainant="张三",
        content="我在医院挂了一个专家号，等了三个小时才见到医生，医生态度还很差，问什么都是敷衍回答。收费也很贵，一个检查就要500块。",
        department="内科",
        handling_result="已处理"
    )


class TestSentenceSplit:
    """测试分句功能"""

    def test_split_by_punctuation(self, preprocessor):
        """测试按标点分句"""
        text = "今天来医院看病。等了很久。太生气了！"
        sentences = preprocessor.sentence_split(text)
        assert "今天来医院看病" in sentences
        assert "等了很久" in sentences
        assert "太生气了" in sentences

    def test_split_long_sentence(self, preprocessor):
        """测试超长句子拆分"""
        long_text = "我" + "非常" * 100 + "生气"
        sentences = preprocessor.sentence_split(long_text)
        # 应该被拆分成多个短句
        assert len(sentences) > 1

    def test_empty_text(self, preprocessor):
        """测试空文本"""
        assert preprocessor.sentence_split("") == []
        assert preprocessor.sentence_split(None) == []
        assert preprocessor.sentence_split("   ") == []

    def test_no_separator(self, preprocessor):
        """测试无分隔符文本"""
        text = "这是一段没有标点的文本"
        sentences = preprocessor.sentence_split(text)
        assert len(sentences) == 1
        assert sentences[0] == text


class TestDeduplicate:
    """测试去重功能"""

    def test_deduplicate_simple(self, preprocessor):
        """测试简单去重"""
        complaints = [
            Complaint(
                id="C001",
                timestamp=datetime.now(),
                complainant="张三",
                content="测试投诉内容",
                department="内科"
            ),
            Complaint(
                id="C002",
                timestamp=datetime.now(),
                complainant="李四",
                content="测试投诉内容",  # 与上一条相同
                department="外科"
            ),
            Complaint(
                id="C003",
                timestamp=datetime.now(),
                complainant="王五",
                content="不同的投诉内容",
                department="儿科"
            ),
        ]

        unique, removed = preprocessor.deduplicate(complaints)

        assert len(unique) == 2
        assert len(removed) == 1
        assert removed[0] == "C002"
        assert unique[0].id == "C001"
        assert unique[1].id == "C003"

    def test_deduplicate_empty_list(self, preprocessor):
        """测试空列表"""
        unique, removed = preprocessor.deduplicate([])
        assert unique == []
        assert removed == []

    def test_deduplicate_normalized(self, preprocessor):
        """测试规范化后相同内容的去重"""
        complaints = [
            Complaint(
                id="C001",
                timestamp=datetime.now(),
                complainant="张三",
                content="测试投诉内容！",  # 带有感叹号
                department="内科"
            ),
            Complaint(
                id="C002",
                timestamp=datetime.now(),
                complainant="李四",
                content="测试投诉内容",  # 无感叹号，但标准化后相同
                department="外科"
            ),
        ]

        unique, removed = preprocessor.deduplicate(complaints)
        assert len(unique) == 1
        assert len(removed) == 1


class TestNormalize:
    """测试文本标准化"""

    def test_normalize_fullwidth(self, preprocessor):
        """测试全角转半角"""
        text = "ＡＢＣ１２３"
        normalized = preprocessor.normalize(text)
        assert normalized == "ABC123"

    def test_normalize_whitespace(self, preprocessor):
        """测试空白字符处理"""
        text = "测试    文本\n\n换行"
        normalized = preprocessor.normalize(text)
        assert "    " not in normalized
        assert "\n" not in normalized
        assert "  " not in normalized

    def test_normalize_special_chars(self, preprocessor):
        """测试去除特殊字符"""
        text = "测试😀🎉@#$%特殊字符"
        normalized = preprocessor.normalize(text)
        # emoji和特殊符号应被去除
        assert "😀" not in normalized
        assert "🎉" not in normalized
        assert "@" not in normalized

    def test_normalize_chinese_punctuation(self, preprocessor):
        """测试保留中文标点"""
        text = "测试文本，（逗号）"  # 包含句中括号
        normalized = preprocessor.normalize(text)
        assert "，" in normalized or "," in normalized

    def test_normalize_empty(self, preprocessor):
        """测试空文本"""
        assert preprocessor.normalize("") == ""
        assert preprocessor.normalize(None) == ""


class TestExtractKeywords:
    """测试关键词提取"""

    def test_extract_keywords_basic(self, preprocessor):
        """测试基本关键词提取"""
        text = "在医院等待时间太长，医生态度很差，收费很贵"
        keywords = preprocessor.extract_keywords(text, top_k=5)
        # 应该能提取出一些关键词
        assert isinstance(keywords, list)
        assert len(keywords) <= 5
        # 每个元素应该是(词, 频次)元组
        for kw, freq in keywords:
            assert isinstance(kw, str)
            assert isinstance(freq, int)
            assert freq > 0

    def test_extract_keywords_empty(self, preprocessor):
        """测试空文本"""
        keywords = preprocessor.extract_keywords("")
        assert keywords == []

    def test_extract_keywords_top_k(self, preprocessor):
        """测试top_k参数"""
        text = "测试测试测试关键词提取功能功能功能"
        keywords = preprocessor.extract_keywords(text, top_k=2)
        assert len(keywords) <= 2


class TestExtractTheme:
    """测试投诉主题提取"""

    def test_extract_theme_waiting(self, preprocessor):
        """测试等待时间主题"""
        text = "我在医院等了很久，差不多三个小时"
        themes = preprocessor.extract_theme(text)
        assert "等待时间" in themes

    def test_extract_theme_attitude(self, preprocessor):
        """测试医生态度主题"""
        text = "医生态度非常差，对我很凶"
        themes = preprocessor.extract_theme(text)
        assert "医生态度" in themes

    def test_extract_theme_fee(self, preprocessor):
        """测试收费问题主题"""
        text = "医院的收费太贵了，一个检查要好几百"
        themes = preprocessor.extract_theme(text)
        assert "收费问题" in themes

    def test_extract_theme_multiple(self, preprocessor):
        """测试多个主题"""
        text = "等了很久，医生态度也很差"
        themes = preprocessor.extract_theme(text)
        assert len(themes) >= 2

    def test_extract_theme_empty(self, preprocessor):
        """测试空文本"""
        themes = preprocessor.extract_theme("")
        assert themes == []


class TestPreprocess:
    """测试综合预处理"""

    def test_preprocess_full(self, preprocessor, sample_complaint):
        """测试完整预处理流程"""
        result = preprocessor.preprocess(sample_complaint)

        assert "normalized_content" in result
        assert "sentences" in result
        assert "keywords" in result
        assert "themes" in result

        # 验证各项结果
        assert isinstance(result["normalized_content"], str)
        assert isinstance(result["sentences"], list)
        assert isinstance(result["keywords"], list)
        assert isinstance(result["themes"], list)

    def test_preprocess_normalized_content(self, preprocessor, sample_complaint):
        """测试预处理后的标准化内容"""
        result = preprocessor.preprocess(sample_complaint)
        # 标准化后不应有全角字符或多余空白
        assert "　" not in result["normalized_content"]  # 全角空格
        assert "  " not in result["normalized_content"]  # 双空格

    def test_preprocess_sentences(self, preprocessor, sample_complaint):
        """测试预处理后的分句"""
        result = preprocessor.preprocess(sample_complaint)
        # 应该能分出多个句子
        assert len(result["sentences"]) >= 1
