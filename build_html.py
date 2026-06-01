#!/usr/bin/env python3
"""生成单文件课表 HTML，内嵌所有数据"""
import json

with open('pwa/data/schedule.json', 'r', encoding='utf-8') as f:
    schedule = json.load(f)

schedule_json = json.dumps(schedule, ensure_ascii=False)

# 读取 CSS
with open('pwa/css/style.css', 'r', encoding='utf-8') as f:
    css = f.read()

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<title>我的课表</title>
<style>{css}</style>
</head>
<body>

<div class="app-header">
  <div>
    <h1>📅 我的课表</h1>
    <div class="header-meta" id="header-info">加载中...</div>
  </div>
  <button id="refresh-btn">🔄</button>
</div>

<div class="week-nav" id="week-nav">
  <button id="prev-week">◀</button>
  <span id="week-label">第?周</span>
  <button id="next-week">▶</button>
</div>

<div class="schedule-container">
  <div id="schedule-grid"></div>
</div>

<div class="app-footer" id="footer-info"></div>

<div class="modal-overlay" id="modal-overlay">
  <div class="modal-content">
    <div id="modal-body"></div>
    <button class="modal-close" id="modal-close-btn">关闭</button>
  </div>
</div>

<div id="toast"></div>

<script>
var SCHEDULE_DATA = {schedule_json};

(function(){{
var scheduleData = SCHEDULE_DATA;
var currentWeek = 1;

function getCurrentWeek(){{
  if(!scheduleData.metadata.week_start) return 1;
  var start = new Date(scheduleData.metadata.week_start);
  var now = new Date();
  var diff = Math.floor((now - start) / (1000*60*60*24));
  return Math.max(1, Math.min(20, Math.floor(diff/7)+1));
}}

function colorIdx(name){{
  var h=0; for(var i=0;i<name.length;i++) h=name.charCodeAt(i)+((h<<5)-h);
  return Math.abs(h)%6;
}}

function render(){{
  var meta = scheduleData.metadata;
  var courses = scheduleData.courses;
  if(!courses) return;

  var weekCourses = courses.filter(function(c){{
    return !c.weeks || c.weeks.length===0 || c.weeks.indexOf(currentWeek)>=0;
  }});

  // 注意：不要在这里重置 currentWeek，用户可能已切换到其他周
  var ws = new Date(meta.week_start);
  ws.setDate(ws.getDate()+(currentWeek-1)*7);
  var we = new Date(ws); we.setDate(we.getDate()+6);
  document.getElementById('header-info').textContent =
    '第'+currentWeek+'周 ('+(ws.getMonth()+1)+'/'+ws.getDate()+'-'+(we.getMonth()+1)+'/'+we.getDate()+')';
  document.getElementById('week-label').textContent = '第'+currentWeek+'周';
  document.getElementById('footer-info').textContent =
    meta.last_updated ? '更新于 '+meta.last_updated.slice(0,10) : '';

  document.getElementById('prev-week').disabled = currentWeek <= 1;
  document.getElementById('next-week').disabled = currentWeek >= 20;

  var map = {{}};
  weekCourses.forEach(function(c){{
    var key = c.day+'-'+c.start_period;
    if(!map[key]) map[key] = [];
    map[key].push(c);
  }});

  var days = ['一','二','三','四','五','六','日'];
  var today = new Date().getDay();
  var adjToday = today===0?7:today;
  var maxP = 10;
  weekCourses.forEach(function(c){{if(c.end_period>maxP)maxP=c.end_period;}});

  var html = '<div class="period-col">节次</div>';
  for(var d=0;d<7;d++){{
    html += '<div class="day-col'+(d+1===adjToday?' today':'')+'">'+days[d]+'</div>';
  }}
  for(var p=1;p<=maxP;p+=2){{
    var pe = Math.min(p+1, maxP);
    html += '<div class="period-col">'+p+'-'+pe+'</div>';
    for(var d=1;d<=7;d++){{
      var list = map[d+'-'+p];
      if(list && list.length>0){{
        var c = list[0];
        html += '<div class="course-cell c'+(colorIdx(c.name)+1)+'" data-day="'+d+'" data-period="'+p+'">';
        html += '<div class="course-name">'+esc(c.name)+'</div>';
        if(c.location) html += '<div class="course-loc">📍'+esc(c.location)+'</div>';
        if(list.length>1) html += '<div class="course-loc" style="color:#F59E0B">+'+(list.length-1)+'门</div>';
        html += '</div>';
      }} else {{
        html += '<div class="empty-cell"></div>';
      }}
    }}
  }}
  document.getElementById('schedule-grid').innerHTML = html;

  document.querySelectorAll('.course-cell').forEach(function(el){{
    el.addEventListener('click', function(){{
      var d = this.dataset.day;
      var p = this.dataset.period;
      showDetail(map[d+'-'+p] || []);
    }});
  }});
}}

function esc(s){{
  var d=document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}}

function showDetail(list){{
  if(!list.length) return;
  var body = document.getElementById('modal-body');
  var h = '';
  list.forEach(function(c){{
    var ws = c.weeks && c.weeks.length>0 ? c.weeks[0]+'-'+c.weeks[c.weeks.length-1]+'周' : '?';
    h += '<div style="margin-bottom:12px;padding-bottom:12px;border-bottom:1px solid #eee">';
    h += '<h2 style="margin-bottom:8px">'+esc(c.name)+'</h2>';
    h += '<div class="detail-item"><span class="detail-label">时间</span><span>星期'+'日一二三四五六'[c.day]+' 第'+c.start_period+'-'+c.end_period+'节</span></div>';
    h += '<div class="detail-item"><span class="detail-label">教室</span><span>'+esc(c.location||'未指定')+'</span></div>';
    h += '<div class="detail-item"><span class="detail-label">教师</span><span>'+esc(c.teacher||'未指定')+'</span></div>';
    h += '<div class="detail-item"><span class="detail-label">周次</span><span>'+ws+'</span></div>';
    h += '</div>';
  }});
  body.innerHTML = h;
  document.getElementById('modal-overlay').classList.add('show');
}}

window.closeModal = function(){{
  document.getElementById('modal-overlay').classList.remove('show');
}};

function checkReminder(){{
  if(!('Notification' in window) || Notification.permission!=='granted') return;
  var now = new Date();
  var today = now.getDay(); if(today===0) today=7;
  var mins = now.getHours()*60 + now.getMinutes();
  var cw = getCurrentWeek();
  var times = {{1:480,2:530,3:610,4:660,5:840,6:890,7:970,8:1020,9:1140,10:1190}};

  scheduleData.courses.forEach(function(c){{
    if(c.day!==today) return;
    if(c.weeks && c.weeks.indexOf(cw)<0) return;
    var start = times[c.start_period]||480;
    if(start-mins===15) new Notification('15分钟后: '+c.name,{{body:(c.location||'')+' | '+(c.teacher||''),tag:'c-'+c.day+'-'+c.start_period}});
    if(start-mins===5) new Notification('马上上课: '+c.name,{{body:(c.location||'')+' | '+(c.teacher||''),tag:'c-'+c.day+'-'+c.start_period}});
  }});
}}

function init(){{
  currentWeek = getCurrentWeek();
  render();

  document.getElementById('refresh-btn').addEventListener('click',function(){{
    currentWeek = getCurrentWeek();
    render();
    showToast('已刷新');
  }});
  document.getElementById('prev-week').addEventListener('click',function(){{
    if(currentWeek>1){{currentWeek--;render();}}
  }});
  document.getElementById('next-week').addEventListener('click',function(){{
    if(currentWeek<20){{currentWeek++;render();}}
  }});
  document.getElementById('modal-close-btn').addEventListener('click',window.closeModal);
  document.getElementById('modal-overlay').addEventListener('click',function(e){{
    if(e.target===this) window.closeModal();
  }});

  if('Notification' in window && Notification.permission==='default'){{
    Notification.requestPermission();
  }}
  setInterval(checkReminder, 60000);

  showToast('课表加载完成 ✓');
}}

function showToast(msg){{
  var t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  setTimeout(function(){{t.classList.remove('show');}},2000);
}}

if(document.readyState==='loading'){{
  document.addEventListener('DOMContentLoaded', init);
}} else {{
  init();
}}
}})();
</script>
</body>
</html>'''

# 写入文件
with open('课表.html', 'w', encoding='utf-8') as f:
    f.write(html)

# 复制到桌面
with open('c:/Users/admin/Desktop/课表.html', 'w', encoding='utf-8') as f:
    f.write(html)

print(f'[OK] 课表.html generated ({len(html)} bytes)')
print(f'[OK] Copied to Desktop')
print(f'   Courses: {len(schedule["courses"])}')
print(f'   Semester: {schedule["metadata"]["semester"]}')

if 'SCHEDULE_DATA' in html:
    print('[OK] Data embedded')
if 'init()' in html:
    print('[OK] JS init logic OK')
