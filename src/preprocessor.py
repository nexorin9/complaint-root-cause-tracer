"""文本预处理模块 - 投诉文本预处理：分句、去重、标准化、关键词提取"""

import re
import unicodedata
from collections import Counter

from .models import Complaint


class ComplaintPreprocessor:
    """投诉文本预处理器

    提供投诉文本的预处理功能，包括分句、去重、标准化和关键词提取。
    """

    # 常见停用词列表
    STOPWORDS: set[str] = {
        "的", "了", "是", "在", "我", "有", "和", "就", "不", "人",
        "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去",
        "你", "会", "着", "没有", "看", "好", "自己", "这", "那",
        "什么", "怎么", "为什么", "如何", "吗", "呢", "吧", "啊",
        "哦", "嗯", "哎呀", "唉", "喂", "嗨", "嘿",
    }

    # 投诉主题关键词映射
    THEME_KEYWORDS: dict[str, list[str]] = {
        "等待时间": ["等", "排队", "等候", "时间", "太久", "慢", "耽误", "迟迟", "长时间"],
        "医生态度": ["态度", "语气", "凶", "不耐烦", "冷漠", "恶劣", "不好", "差", "骂", "吼"],
        "收费问题": ["收费", "费用", "钱", "贵", "乱收费", "价格", "报销", "账单", "费用高"],
        "药品问题": ["药", "药品", "缺货", "没药", "买不到", "断货", "缺药", "开药"],
        "预约问题": ["预约", "挂号", "预约不到", "约不上", "满号", "没号", "抢号"],
        "检查结果": ["检查", "结果", "报告", "出不来", "延迟", "等很久", "未出"],
        "环境问题": ["环境", "脏", "乱", "差", "吵", "噪音", "卫生", "乱糟糟"],
        "流程问题": ["流程", "手续", "麻烦", "复杂", "不合理", "跑", "办理"],
    }

    def __init__(self, max_sentence_length: int = 200):
        """初始化预处理器

        Args:
            max_sentence_length: 单句最大字符长度，超过则拆分
        """
        self.max_sentence_length = max_sentence_length

    def sentence_split(self, text: str) -> list[str]:
        """长文本分句

        将长文本拆分为多个短句，使用中文标点作为分隔符。
        对于超长句子且无明显分隔符时，按固定长度强制拆分。

        Args:
            text: 输入文本

        Returns:
            拆分后的句子列表
        """
        if not text:
            return []

        # 中文标点分隔符
        separators = r'[。！？；\n]+'

        # 先按标点分割
        sentences = re.split(separators, text)

        # 对每个句子进一步处理
        result: list[str] = []
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # 如果句子过长，进一步拆分
            if len(sentence) > self.max_sentence_length:
                # 按逗号和顿号拆分
                sub_separators = r'[,，、]+'
                sub_sentences = re.split(sub_separators, sentence)

                for sub in sub_sentences:
                    sub = sub.strip()
                    if not sub:
                        continue

                    # 如果拆分后仍然过长，按字符数强制拆分
                    if len(sub) > self.max_sentence_length:
                        # 按字符数平均拆分
                        chunk_size = self.max_sentence_length
                        for i in range(0, len(sub), chunk_size):
                            chunk = sub[i:i+chunk_size].strip()
                            if chunk:
                                result.append(chunk)
                    else:
                        result.append(sub)
            else:
                result.append(sentence)

        return result

    def deduplicate(self, complaints: list[Complaint]) -> tuple[list[Complaint], list[str]]:
        """去除重复投诉

        基于投诉内容计算相似度，去除内容重复的投诉。

        Args:
            complaints: 投诉列表

        Returns:
            (去重后的投诉列表, 被去除的投诉ID列表)
        """
        if not complaints:
            return [], []

        unique_complaints: list[Complaint] = []
        removed_ids: list[str] = []
        seen_content_hashes: set[str] = set()

        # 简单hash去重：规范化后内容相同的视为重复
        for complaint in complaints:
            normalized = self.normalize(complaint.content)
            content_hash = self._compute_hash(normalized)

            if content_hash not in seen_content_hashes:
                seen_content_hashes.add(content_hash)
                unique_complaints.append(complaint)
            else:
                removed_ids.append(complaint.id)

        return unique_complaints, removed_ids

    def _compute_hash(self, text: str) -> str:
        """计算文本的简单hash值

        Args:
            text: 规范化后的文本

        Returns:
            hash值字符串
        """
        # 移除空白字符后计算
        text = re.sub(r'\s+', '', text)
        return str(hash(text))

    def normalize(self, text: str) -> str:
        """文本标准化

        去除特殊字符、统一编码格式、去除多余空白。

        Args:
            text: 输入文本

        Returns:
            标准化后的文本
        """
        if not text:
            return ""

        # Unicode正规化（NFKC格式）
        text = unicodedata.normalize('NFKC', text)

        # 去除控制字符
        text = ''.join(char for char in text if unicodedata.category(char) != 'Cc')

        # 统一全角字符为半角
        text = self._fullwidth_to_halfwidth(text)

        # 去除特殊符号（保留中文、英文、数字、常用标点）
        text = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9\s.,!?;:，。！？；：、'\"()（）【】]+", "", text)

        # 去除多余空白
        text = re.sub(r'\s+', ' ', text)

        # 去除首尾空白和末尾标点
        text = text.strip().rstrip('.,!?;:,;:!?，,。!?"')  # noqa: B005

        return text

    def _fullwidth_to_halfwidth(self, text: str) -> str:
        """全角转半角

        Args:
            text: 包含全角字符的文本

        Returns:
            转换后的半角文本
        """
        result = []
        for char in text:
            inside_range = (
                0xFF01 <= ord(char) <= 0xFF5E
            )
            if inside_range:
                # 全角字符转换：减去0xFEE0
                result.append(chr(ord(char) - 0xFEE0))
            elif char == '\u3000':
                # 全角空格转换为普通空格
                result.append(' ')
            else:
                result.append(char)
        return ''.join(result)

    def extract_keywords(self, text: str, top_k: int = 5) -> list[tuple[str, int]]:
        """关键词提取

        基于词频和停用词过滤，提取投诉文本的关键词。

        Args:
            text: 投诉文本
            top_k: 返回的关键词数量上限

        Returns:
            (关键词, 词频)元组列表，按词频降序排列
        """
        if not text:
            return []

        # 标准化文本
        normalized = self.normalize(text)

        # 简单分词：按2-4字词提取
        words: list[str] = []

        # 提取2字词
        for i in range(len(normalized) - 1):
            word = normalized[i:i+2]
            if self._is_valid_word(word):
                words.append(word)

        # 提取3字词
        for i in range(len(normalized) - 2):
            word = normalized[i:i+3]
            if self._is_valid_word(word):
                words.append(word)

        # 过滤停用词
        words = [w for w in words if w not in self.STOPWORDS]

        # 统计词频
        word_freq = Counter(words)

        # 返回Top-K
        return word_freq.most_common(top_k)

    def _is_valid_word(self, word: str) -> bool:
        """判断是否为一个有效的词

        Args:
            word: 待判断的词

        Returns:
            是否有效
        """
        if not word:
            return False

        # 必须包含至少一个汉字
        has_chinese = bool(re.search(r'[\u4e00-\u9fa5]', word))

        # 不能全是数字或英文字母
        not_pure_alphanumeric = not re.match(r'^[a-zA-Z0-9]+$', word)

        return has_chinese and not_pure_alphanumeric

    def extract_theme(self, text: str) -> list[str]:
        """提取投诉主题

        基于关键词映射，识别投诉涉及的主题类型。

        Args:
            text: 投诉文本

        Returns:
            匹配到的主题列表
        """
        if not text:
            return []

        normalized = self.normalize(text)
        themes: list[str] = []

        for theme, keywords in self.THEME_KEYWORDS.items():
            for keyword in keywords:
                if keyword in normalized:
                    if theme not in themes:
                        themes.append(theme)
                    break

        return themes

    def preprocess(self, complaint: Complaint) -> dict:
        """综合预处理

        对单条投诉进行完整预处理，返回处理结果。

        Args:
            complaint: 投诉对象

        Returns:
            预处理结果字典，包含：
            - normalized_content: 标准化后的内容
            - sentences: 分句列表
            - keywords: 关键词列表
            - themes: 投诉主题列表
        """
        normalized_content = self.normalize(complaint.content)
        sentences = self.sentence_split(complaint.content)
        keywords = self.extract_keywords(complaint.content)
        themes = self.extract_theme(complaint.content)

        return {
            "normalized_content": normalized_content,
            "sentences": sentences,
            "keywords": keywords,
            "themes": themes,
        }
