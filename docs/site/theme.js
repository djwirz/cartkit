// The research pages take the look of any ROM: ?theme=<its page without .html>, or the
// ROM menu, which changes the look without leaving the page. Loaded in <head>, so the
// choice is made before the page is drawn. <html data-themes> lists the looks, the default
// first. Without JavaScript these pages show the default.
(function () {
  var root = document.documentElement;
  document.addEventListener('DOMContentLoaded', function () {
    var themes = root.dataset.themes.split(' ');
    var links = document.querySelectorAll('a[href]:not([data-pick])');
    var picks = document.querySelectorAll('a[data-pick]');
    links.forEach(function (link) { link.dataset.href = link.getAttribute('href'); });

    // Keep the look while moving between pages: the project link goes to that ROM's
    // page, the research pages take the parameter.
    function dress(theme) {
      root.dataset.theme = theme;
      links.forEach(function (link) {
        var page = /^([\w-]+)\.html(#.*)?$/.exec(link.dataset.href);
        if (!page) return;
        var target = page[1] === themes[0] ? theme + '.html'
          : page[1] + '.html' + (theme === themes[0] ? '' : '?theme=' + theme);
        link.setAttribute('href', target + (page[2] || ''));
      });
      picks.forEach(function (pick) {
        if (pick.dataset.pick === theme) pick.setAttribute('aria-current', 'true');
        else pick.removeAttribute('aria-current');
      });
    }

    dress(root.dataset.theme);
    picks.forEach(function (pick) {
      pick.addEventListener('click', function (event) {
        // A click meant to open a new tab still goes to the ROM's own page.
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        var theme = pick.dataset.pick;
        dress(theme);
        history.replaceState(null, '',
          location.pathname + (theme === themes[0] ? '' : '?theme=' + theme) + location.hash);
        var menu = pick.closest('details');
        menu.open = false;
        menu.querySelector('summary').focus();
      });
    });
  });

  var asked = new URLSearchParams(location.search).get('theme');
  if (root.dataset.themes.split(' ').indexOf(asked) !== -1) root.dataset.theme = asked;
})();
