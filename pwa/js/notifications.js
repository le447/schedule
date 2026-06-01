// 课程提醒 - Web Notification API
class CourseReminder {
  constructor() {
    this.reminders = [];
    this.intervalId = null;
    this.lastCheck = null;
  }

  start(scheduleData) {
    if (!scheduleData?.courses) return;
    this.courses = scheduleData.courses;
    this.metadata = scheduleData.metadata;

    // 请求通知权限
    this.requestPermission();

    // 每分钟检查一次
    this.intervalId = setInterval(() => this.check(), 60 * 1000);
    this.check(); // 立即检查
    console.log('[Reminder] Started, courses:', this.courses.length);
  }

  stop() {
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
  }

  async requestPermission() {
    if (!('Notification' in window)) return;
    if (Notification.permission === 'default') {
      const result = await Notification.requestPermission();
      console.log('[Reminder] Permission:', result);
    }
  }

  check() {
    if (!this.courses || !Notification.permission === 'granted') return;

    const now = new Date();
    // 避免重复检查
    const timeKey = `${now.getHours()}:${Math.floor(now.getMinutes())}`;
    if (timeKey === this.lastCheck) return;
    this.lastCheck = timeKey;

    const today = now.getDay(); // 0=周日, 1=周一...
    const adjustedDay = today === 0 ? 7 : today; // 0→7
    const currentMinutes = now.getHours() * 60 + now.getMinutes();
    const currentWeek = this.getCurrentWeek();

    this.courses.forEach(course => {
      if (course.day !== adjustedDay) return;
      if (course.weeks && !course.weeks.includes(currentWeek)) return;

      const startMinutes = this.periodToMinutes(course.start_period);

      // 课前15分钟提醒
      if (startMinutes - currentMinutes === 15) {
        this.notify(course, '15分钟后上课');
      }
      // 课前5分钟提醒
      if (startMinutes - currentMinutes === 5) {
        this.notify(course, '马上上课！');
      }
    });
  }

  notify(course, label) {
    if (Notification.permission !== 'granted') return;

    const title = `${label}: ${course.name}`;
    const options = {
      body: `${course.location || ''} | ${course.teacher || ''}`,
      icon: '/icons/icon-192.png',
      badge: '/icons/icon-72.png',
      tag: `course-${course.day}-${course.start_period}`,
      vibrate: [200, 50, 200],
      requireInteraction: false,
    };

    try {
      new Notification(title, options);
    } catch (e) {
      console.log('[Reminder] Notification failed:', e);
    }
  }

  getCurrentWeek() {
    if (!this.metadata?.week_start) return 1;
    const start = new Date(this.metadata.week_start);
    const now = new Date();
    const diffDays = Math.floor((now - start) / (1000 * 60 * 60 * 24));
    return Math.max(1, Math.floor(diffDays / 7) + 1);
  }

  periodToMinutes(period) {
    // 常见上课时间 (可根据实际调整)
    const times = {
      1: 8 * 60,          // 08:00
      2: 8 * 60 + 50,     // 08:50
      3: 10 * 60 + 10,    // 10:10
      4: 11 * 60,         // 11:00
      5: 14 * 60,         // 14:00
      6: 14 * 60 + 50,    // 14:50
      7: 16 * 60 + 10,    // 16:10
      8: 17 * 60,         // 17:00
      9: 19 * 60,         // 19:00
      10: 19 * 60 + 50,   // 19:50
    };
    return times[period] || period * 50 + 7 * 60;
  }
}

window.courseReminder = new CourseReminder();
