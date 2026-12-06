/* Atlas 2.0 共享交互脚本：顶部阅读进度条、左栏 Scroll-Spy、移动端抽屉菜单 */
(function () {
  var progressBar = document.getElementById('progressBar');
  var menuBtn = document.getElementById('mobileMenuBtn');
  var sidebar = document.getElementById('sidebar');
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll('.toc-link'));

  if (menuBtn && sidebar) {
    menuBtn.addEventListener('click', function () {
      var isOpen = sidebar.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      menuBtn.textContent = isOpen ? '收起目录' : '目录导航';
    });

    tocLinks.forEach(function (link) {
      link.addEventListener('click', function () {
        if (window.innerWidth <= 980 && sidebar.classList.contains('open')) {
          sidebar.classList.remove('open');
          menuBtn.setAttribute('aria-expanded', 'false');
          menuBtn.textContent = '目录导航';
        }
      });
    });
  }

  var targets = tocLinks.map(function (link) {
    var href = link.getAttribute('href') || '';
    var id = href.charAt(0) === '#' ? href.slice(1) : '';
    var el = id ? document.getElementById(id) : null;
    return { link: link, el: el };
  }).filter(function (item) {
    return item.el !== null;
  });

  if (!targets.length && !progressBar) return;

  function onScroll() {
    var scrollTop = window.scrollY || document.documentElement.scrollTop || 0;
    var docHeight = document.documentElement.scrollHeight - window.innerHeight;
    var pct = docHeight > 0 ? Math.min(100, Math.max(0, (scrollTop / docHeight) * 100)) : 0;
    if (progressBar) {
      progressBar.style.width = pct.toFixed(1) + '%';
    }

    if (!targets.length) return;
    var current = targets[0];
    var offset = 110;
    for (var i = 0; i < targets.length; i++) {
      var rect = targets[i].el.getBoundingClientRect();
      if (rect.top <= offset) {
        current = targets[i];
      }
    }

    tocLinks.forEach(function (l) { l.classList.remove('active'); });
    if (current) {
      current.link.classList.add('active');
    }
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
})();
