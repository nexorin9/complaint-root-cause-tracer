"""样本数据生成模块 - 生成模拟投诉数据用于测试"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import cast

# 科室列表
DEPARTMENTS = ["内科", "外科", "儿科", "妇产科", "急诊", "药房", "收费处"]

# 投诉类型及其对应的投诉内容模板
COMPLAINT_TEMPLATES = {
    "等待时间长": [
        "我在{department}挂号后等待了将近两个小时才轮到我看诊，期间没有任何工作人员说明原因，态度冷漠。",
        "{department}的候诊区座位不足，很多人只能站着等待，而且等待时间过长也没有医生出来安抚情绪。",
        "今天在{department}办理业务，从上午9点一直等到11点还没有轮到我，窗口处理速度太慢。",
        "{department}的叫号系统有问题，明明我前面只有3个人，却等了40分钟，建议检查一下系统。",
    ],
    "医生态度差": [
        "{department}的李医生对我态度非常恶劣，我问了一个关于病情的问题，他就显得很不耐烦，说话也很难听。",
        "今天在{department}就诊时，医生全程没有正眼看我，也不解释病情，就知道开检查单，我觉得很不被尊重。",
        "{department}某医生在给我看诊时接打电话，对我和后面的患者都很不负责任。",
        "在{department}遇到一位医生，我描述病情时他一直在看手机，轮到我问问题时他显得很不耐烦。",
    ],
    "收费错误": [
        "我在{department}做了一项检查，费用清单上有两项我完全不了解的收费项目，收费人员也解释不清楚。",
        "{department}的收费比别家医院贵很多，同样是B超检查，这里收了双倍的价格，我认为存在乱收费。",
        "今天在{department}缴费时，工作人员算错了费用，多收了我150元，经我提醒后才退还。",
        "{department}的收费明细不够透明，很多项目只有一个代码，看不懂到底做了什么治疗。",
    ],
    "药品缺货": [
        "我在{department}配的药连续三天都没有货，医生说可以先登记来货后通知我，但已经过了一周还没消息。",
        "{department}的常用药经常缺货，比如我需要的降压药已经断货半个月了，给患者带来很大不便。",
        "今天去{department}取药时被告知我需要的特效药没有库存，需要去外面的药店购买，非常不方便。",
        "{department}药房管理混乱，我拿着处方去取药，药剂师说没这种药，但医生明明刚开的处方。",
    ],
    "预约失败": [
        "我提前一周通过医院APP预约了{department}的专家号，到预约日期却被告知系统没有我的预约记录。",
        "{department}的网上预约系统经常崩溃，我已经连续两周预约不到该科室的门诊，非常耽误治疗。",
        "我按照预约时间到达{department}，却被告知名医因故停诊，但系统没有提前通知我，白跑一趟。",
        "{department}的预约挂号必须用身份证原件，但很多老年患者不会用智能手机，导致预约非常困难。",
    ],
    "检查结果延迟": [
        "我在{department}做了血液检查，本来说第二天出结果，但已经等了5天还没有收到任何通知。",
        "{department}的检查报告出来后没有任何人通知我，我是自己打电话去问才知道结果。",
        "今天去{department}拿我的CT报告，被告知报告还没出来，但已经过了报告上写的3个工作日。",
        "{department}的检查结果需要患者亲自去取，没有电子报告也没有短信通知，非常不合理。",
    ],
}

# 投诉人姓名模板（用于生成随机姓名）
FIRST_NAMES = ["张", "王", "李", "刘", "陈", "杨", "黄", "赵", "周", "吴", "徐", "孙", "马", "朱", "胡", "郭", "何", "林", "高", "罗"]
LAST_NAMES = ["伟", "芳", "娜", "敏", "静", "丽", "强", "磊", "军", "洋", "勇", "艳", "杰", "涛", "明", "超", "秀英", "桂英", "建华", "志强"]


def _generate_random_name() -> str:
    """生成随机姓名"""
    return random.choice(FIRST_NAMES) + random.choice(LAST_NAMES)


def _generate_timestamp(days_ago: tuple[int, int] | None = None) -> str:
    """生成随机时间戳

    Args:
        days_ago: 可选的时间范围(days_ago_min, days_ago_max)

    Returns:
        格式化的日期时间字符串
    """
    if days_ago is None:
        days_ago = (0, 30)  # 默认最近30天内

    days = random.randint(days_ago[0], days_ago[1])
    hours = random.randint(8, 17)
    minutes = random.randint(0, 59)
    seconds = random.randint(0, 59)

    dt = datetime.now() - timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def generate_sample_complaints(n: int = 20) -> list[dict]:
    """生成模拟投诉数据

    Args:
        n: 生成投诉数量，默认为20条

    Returns:
        包含投诉数据的字典列表
    """
    complaints = []
    complaint_types = list(COMPLAINT_TEMPLATES.keys())

    for i in range(1, n + 1):
        # 随机选择科室和投诉类型
        department = random.choice(DEPARTMENTS)
        complaint_type = random.choice(complaint_types)

        # 随机选择该类型的投诉模板
        template = random.choice(COMPLAINT_TEMPLATES[complaint_type])

        # 填充模板生成投诉内容
        content = template.format(department=department)

        complaint = {
            "id": f"C{str(i).zfill(4)}",
            "timestamp": _generate_timestamp(),
            "complainant": _generate_random_name(),
            "content": content,
            "department": department,
            "handling_result": None,  # 原始投诉数据暂无处理结果
        }
        complaints.append(complaint)

    # 按时间排序（最新的在前）
    complaints.sort(key=lambda x: cast(str, x["timestamp"]), reverse=True)
    return complaints


def save_to_csv(complaints: list[dict], filepath: str) -> None:
    """保存投诉数据到CSV文件

    Args:
        complaints: 投诉数据列表
        filepath: 保存路径
    """
    if not complaints:
        raise ValueError("投诉数据不能为空")

    fieldnames = ["id", "timestamp", "complainant", "content", "department", "handling_result"]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(complaints)


def save_to_csv_gbk(complaints: list[dict], filepath: str) -> None:
    """保存投诉数据到CSV文件（GBK编码，兼容Windows Excel）

    Args:
        complaints: 投诉数据列表
        filepath: 保存路径
    """
    if not complaints:
        raise ValueError("投诉数据不能为空")

    fieldnames = ["id", "timestamp", "complainant", "content", "department", "handling_result"]

    with open(filepath, "w", newline="", encoding="gbk") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(complaints)


def main():
    """主函数：生成样本数据并保存"""
    # 生成20条模拟投诉
    complaints = generate_sample_complaints(20)

    # 保存到 data/sample_complaints.csv
    output_path = Path(__file__).parent.parent / "data" / "sample_complaints.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 保存为 UTF-8 编码（程序内部使用）
    save_to_csv(complaints, str(output_path))
    print(f"已生成 {len(complaints)} 条样本投诉数据")
    print(f"保存路径: {output_path}")

    # 同时保存 GBK 编码版本（Windows Excel 兼容）
    gbk_path = output_path.with_suffix(".gbk.csv")
    save_to_csv_gbk(complaints, str(gbk_path))
    print(f"GBK版本保存路径: {gbk_path}")

    # 打印统计信息
    print("\n=== 样本数据统计 ===")
    dept_counts = {}
    type_counts = {}

    for c in complaints:
        dept_counts[c["department"]] = dept_counts.get(c["department"], 0) + 1

    for c in complaints:
        for complaint_type in COMPLAINT_TEMPLATES:
            if complaint_type in c["content"]:
                type_counts[complaint_type] = type_counts.get(complaint_type, 0) + 1
                break

    print("\n科室分布:")
    for dept, count in sorted(dept_counts.items(), key=lambda x: -x[1]):
        print(f"  {dept}: {count}条")

    print("\n投诉类型分布:")
    for ctype, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"  {ctype}: {count}条")


if __name__ == "__main__":
    main()
