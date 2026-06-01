#!/usr/bin/env python3
"""
课表 HTML 解析模块
从青果教务系统的课表页面解析结构化课程数据

课表格式（wsxk.xskcb10319.jsp）：
- 表格 id='mytable'
- 7列 = 周一至周日
- 行按节次排列，上午(一/二)、下午(三/四)、晚上(五/六)
- 每门课格式：<div style='padding-bottom:5px'>
    <font style='font-weight: bolder'>课程名</font><br>
    教师名 <br>
    周次[节次]<br>
    教室
  </div>
"""

import os
import re
import json
from datetime import datetime
from bs4 import BeautifulSoup


def parse_schedule(html: str, semester: str = "", student_name: str = "",
                   week_start: str = "") -> dict:
    """
    解析课表 HTML 为标准化 JSON

    Args:
        html: 课表页面 HTML (wsxk.xskcb10319.jsp 的输出)
        semester: 学期（如 "2025-2026-2"）
        student_name: 学生姓名
        week_start: 学期第一周的周一日期

    Returns:
        标准课表 JSON 对象
    """
    soup = BeautifulSoup(html, 'html.parser')

    # 查找课表表格
    table = soup.find('table', id='mytable')
    if not table:
        table = soup.find('table', class_='table')
    if not table:
        tables = soup.find_all('table')
        if tables:
            table = max(tables, key=lambda t: len(t.find_all('tr')))

    if not table:
        return _build_empty(semester, student_name, week_start)

    rows = table.find_all('tr')
    if len(rows) < 2:
        return _build_empty(semester, student_name, week_start)

    courses = []
    current_period = 0
    period_names = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6,
                    '七': 7, '八': 8, '九': 9, '十': 10}

    for row in rows:
        # 跳过表头行
        if 'H' in (row.get('class', []) or []):
            continue

        # 检查节次指示器 (td1)
        period_cell = row.find('td', class_='td1')
        if period_cell:
            period_text = period_cell.get_text(strip=True)
            if period_text in period_names:
                current_period = period_names[period_text]

        if not current_period:
            continue

        # 查找所有课程单元格 (td class='td')
        course_cells = row.find_all('td', class_='td')
        for idx, cell in enumerate(course_cells):
            day = idx + 1  # 1=周一, 2=周二...

            # 获取该单元格内的所有课程div
            course_divs = cell.find_all('div', style=re.compile(r'padding-bottom'))
            if not course_divs:
                # 也查 div_nokb 和空div
                continue

            for div in course_divs:
                course = _parse_course_div(div, day, current_period)
                if course:
                    courses.append(course)

    # 按天和节次排序
    courses.sort(key=lambda c: (c['day'], c['start_period']))

    return {
        "metadata": {
            "semester": semester,
            "student_name": student_name,
            "last_updated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "week_start": week_start,
        },
        "courses": courses,
    }


def _parse_course_div(div, day: int, period: int) -> dict:
    """
    解析单个课程 div

    HTML 格式:
    <div style='padding-bottom:5px;clear:both;'>
      <font style='font-weight: bolder'>课程名</font><br>
      教师名 <br>
      周次[节次]<br>
      教室地点
    </div>
    """
    # 获取所有文本内容，用换行分隔
    # 先提取 font 标签中的课程名
    font_tag = div.find('font')
    if not font_tag:
        return None

    name = font_tag.get_text(strip=True)
    if not name:
        return None

    # 获取整个 div 的文本行
    # 使用 <br> 分隔
    html_str = str(div)
    # 替换 br 为换行
    text = re.sub(r'<br\s*/?>', '\n', html_str, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', '', text)
    lines = [l.strip() for l in text.split('\n') if l.strip()]

    if len(lines) < 2:
        return None

    course = {
        "day": day,
        "start_period": period,
        "end_period": period,
        "name": name,
        "teacher": "",
        "location": "",
        "weeks": [],
    }

    for line in lines[1:]:  # 跳过课程名（第一行）
        line = line.strip()
        if not line:
            continue

        # 检查是否为周次+节次行: "12-14[5-6]" 或 "1-16[5-6]" 或 "7-9,11,18[5-6]"
        week_period_match = re.match(r'^([\d,\-]+)\[(\d+)-(\d+)\]$', line)
        if week_period_match:
            week_str = week_period_match.group(1)
            start_p = int(week_period_match.group(2))
            end_p = int(week_period_match.group(3))

            course['start_period'] = start_p
            course['end_period'] = end_p
            course['weeks'] = _parse_week_string(week_str)
            continue

        # 检查是否为教室/地点（含常见地点关键词）
        if _is_location(line):
            course['location'] = line
            continue

        # 默认作为教师名
        if not course['teacher']:
            course['teacher'] = line

    return course


def _parse_week_string(week_str: str) -> list:
    """
    解析周次字符串
    支持格式: "1-16", "1,3,5,7-16", "7-9,11,18"
    """
    weeks = []
    parts = week_str.split(',')

    for part in parts:
        part = part.strip()
        if '-' in part:
            try:
                start, end = part.split('-', 1)
                weeks.extend(range(int(start), int(end) + 1))
            except ValueError:
                continue
        else:
            try:
                weeks.append(int(part))
            except ValueError:
                continue

    return sorted(set(weeks))


def _is_location(text: str) -> bool:
    """判断文本是否像教室/地点"""
    loc_keywords = ['楼', '室', '实验', '操场', '体育馆', '图书馆',
                    '报告厅', '礼堂', '基地', '实训', '长廊', '校外',
                    '博学', '百川', '创客', 'A', 'B',
                    '栋', '号', '区', '厅', '堂', '馆', '中心',
                    '编辑室', '实训室', '实验室']
    return any(kw in text for kw in loc_keywords)


def _build_empty(semester: str, student_name: str, week_start: str) -> dict:
    """构建空课表"""
    return {
        "metadata": {
            "semester": semester,
            "student_name": student_name,
            "last_updated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "week_start": week_start,
        },
        "courses": [],
    }


def save_schedule(schedule: dict, output_path: str):
    """保存课表 JSON 到文件"""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(schedule, f, ensure_ascii=False, indent=2)
    print(f"[OK] 课表已保存到: {output_path}")
    print(f"  共 {len(schedule['courses'])} 门课程")
