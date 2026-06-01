// 课表 PWA - 主逻辑（简化可靠版）
(function() {
  'use strict';

  var scheduleData = null;
  var currentWeek = 1;

  // ============================================================
  // 数据加载
  // ============================================================

  async function loadSchedule() {
    try {
      var resp = await fetch('/data/schedule.json?t=' + Date.now(), { cache: 'no-cache' });
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      scheduleData = await resp.json();
      console.log('[App] Loaded:', scheduleData.courses?.length, 'courses');
      return true;
    } catch (e) {
      console.log('[App] Fetch failed, trying cache:', e);
      try {
        var cache = await caches.open('schedule-v2');
        var cached = await cache.match('/data/schedule.json');
        if (cached) {
          scheduleData = await cached.json();
          console.log('[App] Loaded from cache');
          return true;
        }
      } catch (ce) {}
      return false;
    }
  }

  function getCurrentWeek() {
    if (!scheduleData?.metadata?.week_start) return 1;
    var start = new Date(scheduleData.metadata.week_start);
    var now = new Date();
    var diffDays = Math.floor((now - start) / (1000 * 60 * 60 * 24));
    return Math.max(1, Math.min(20, Math.floor(diffDays / 7) + 1));
  }

  // ============================================================
  // 渲染
  // ============================================================

  function colorIdx(name) {
    var h = 0;
    for (var i = 0; i < name.length; i++) h = name.charCodeAt(i) + ((h << 5) - h);
    return Math.abs(h) % 6;
  }

  function esc(s) {
    var d = document.createElement('div');
    d.textContent = s || '';
    return d.innerHTML;
  }

  function render() {
    if (!scheduleData?.courses) {
      document.getElementById('schedule-grid').innerHTML =
        '<div class="empty-state"><div class="empty-icon">📅</div><p>暂无课表数据</p></div>';
      return;
    }

    var courses = scheduleData.courses;
    var meta = scheduleData.metadata;
    // 不重置 currentWeek，保持用户选择的周

    // 过滤当前周
    var weekCourses = courses.filter(function(c) {
      return !c.weeks || c.weeks.length === 0 || c.weeks.indexOf(currentWeek) >= 0;
    });

    // Header
    var ws = new Date(meta.week_start);
    ws.setDate(ws.getDate() + (currentWeek - 1) * 7);
    var we = new Date(ws);
    we.setDate(we.getDate() + 6);
    document.getElementById('header-info').textContent =
      '第' + currentWeek + '周 (' + (ws.getMonth()+1) + '/' + ws.getDate() +
      '-' + (we.getMonth()+1) + '/' + we.getDate() + ')';
    document.getElementById('header-updated').textContent =
      meta.last_updated ? '更新于 ' + meta.last_updated.slice(0, 10) : '';

    // Week nav
    document.getElementById('prev-week').disabled = currentWeek <= 1;
    document.getElementById('next-week').disabled = currentWeek >= 20;
    var weekLabel = document.querySelector('#week-nav span');
    if (weekLabel) weekLabel.textContent = '第' + currentWeek + '周';

    // 建立查找表
    var map = {};
    weekCourses.forEach(function(c) {
      var key = c.day + '-' + c.start_period;
      if (!map[key]) map[key] = [];
      map[key].push(c);
    });

    // Grid
    var days = ['一', '二', '三', '四', '五', '六', '日'];
    var today = new Date().getDay();
    var adjToday = today === 0 ? 7 : today;
    var maxP = 10;
    weekCourses.forEach(function(c) { if (c.end_period > maxP) maxP = c.end_period; });

    var html = '';
    html += '<div class="period-col">节次</div>';
    for (var d = 0; d < 7; d++) {
      html += '<div class="day-col' + (d + 1 === adjToday ? ' today' : '') + '">' + days[d] + '</div>';
    }

    for (var p = 1; p <= maxP; p += 2) {
      var pe = Math.min(p + 1, maxP);
      html += '<div class="period-col">' + p + '-' + pe + '</div>';
      for (var d2 = 1; d2 <= 7; d2++) {
        var list = map[d2 + '-' + p];
        if (list && list.length > 0) {
          var c = list[0];
          html += '<div class="course-cell c' + (colorIdx(c.name) + 1) +
                  '" data-day="' + d2 + '" data-period="' + p + '">';
          html += '<div class="course-name">' + esc(c.name) + '</div>';
          if (c.location) html += '<div class="course-loc">📍' + esc(c.location) + '</div>';
          if (list.length > 1) html += '<div class="course-loc" style="color:#F59E0B">+' + (list.length-1) + '门</div>';
          html += '</div>';
        } else {
          html += '<div class="empty-cell"></div>';
        }
      }
    }

    document.getElementById('schedule-grid').innerHTML = html;

    // 绑定点击
    document.querySelectorAll('.course-cell').forEach(function(el) {
      el.addEventListener('click', function() {
        var d = this.dataset.day;
        var p = this.dataset.period;
        showDetail(map[(d || '1') + '-' + (p || '1')] || []);
      });
    });
  }

  // ============================================================
  // 课程详情弹窗
  // ============================================================

  function showDetail(list) {
    if (!list.length) return;
    var body = document.getElementById('modal-body');
    var h = '';
    list.forEach(function(c) {
      var weeksStr = c.weeks && c.weeks.length > 0 ?
        c.weeks[0] + '-' + c.weeks[c.weeks.length - 1] + '周' : '?';
      h += '<div style="margin-bottom:12px;padding-bottom:12px;border-bottom:1px solid #eee">';
      h += '<h2>' + esc(c.name) + '</h2>';
      h += '<div class="detail-item"><span class="detail-label">时间</span><span>星期' +
           '日一二三四五六'[c.day] + ' 第' + c.start_period + '-' + c.end_period + '节</span></div>';
      h += '<div class="detail-item"><span class="detail-label">教室</span><span>' +
           esc(c.location || '未指定') + '</span></div>';
      h += '<div class="detail-item"><span class="detail-label">教师</span><span>' +
           esc(c.teacher || '未指定') + '</span></div>';
      h += '<div class="detail-item"><span class="detail-label">周次</span><span>' +
           weeksStr + '</span></div>';
      h += '</div>';
    });
    body.innerHTML = h;
    document.getElementById('modal-overlay').style.display = 'flex';
  }

  window.closeModal = function() {
    document.getElementById('modal-overlay').style.display = 'none';
  };

  // ============================================================
  // 初始化
  // ============================================================

  function showToast(msg) {
    var t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(function() { t.classList.remove('show'); }, 2000);
  }

  async function refresh() {
    var btn = document.getElementById('refresh-btn');
    if (btn) { btn.classList.add('spinning'); btn.disabled = true; }

    var success = await loadSchedule();
    if (success) {
      render();
      showToast('课表已更新');
    } else {
      showToast('更新失败，使用缓存数据');
    }

    if (btn) { btn.classList.remove('spinning'); btn.disabled = false; }
  }

  async function init() {
    document.getElementById('refresh-btn')?.addEventListener('click', refresh);
    document.getElementById('prev-week')?.addEventListener('click', function() {
      if (currentWeek > 1) { currentWeek--; render(); }
    });
    document.getElementById('next-week')?.addEventListener('click', function() {
      if (currentWeek < 20) { currentWeek++; render(); }
    });
    document.getElementById('modal-overlay')?.addEventListener('click', function(e) {
      if (e.target === this) window.closeModal();
    });

    var success = await loadSchedule();
    if (success) {
      render();
      showToast('课表加载完成');
    } else {
      document.getElementById('schedule-grid').innerHTML =
        '<div class="empty-state"><div class="empty-icon">⚠️</div><p>无法加载课表</p><p class="sub">请检查网络连接后刷新</p></div>';
    }

    // 每30分钟检查更新
    setInterval(async function() {
      var updated = await loadSchedule();
      if (updated) render();
    }, 30 * 60 * 1000);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
