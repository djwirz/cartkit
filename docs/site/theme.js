// The research pages have two looks. The default is the spaceship one; ?theme=mower
// gives the mower one, matching mower.html. Loaded in <head>, so the choice is made
// before the page is drawn. Without JavaScript these pages show the default.
(function () {
  // The switch on these pages only works with JavaScript, so only then is it shown.
  document.documentElement.classList.add('js');
  if (new URLSearchParams(location.search).get('theme') !== 'mower') return;
  document.documentElement.dataset.theme = 'mower';
  document.addEventListener('DOMContentLoaded', function () {
    // Keep the theme while moving between pages: the project page has its own
    // mower version, the other pages take the parameter.
    document.querySelectorAll('a[href]:not([data-plain])').forEach(function (link) {
      var page = /^([\w-]+)\.html(#.*)?$/.exec(link.getAttribute('href'));
      if (!page) return;
      var target = page[1] === 'index' ? 'mower.html' : page[1] + '.html?theme=mower';
      link.setAttribute('href', target + (page[2] || ''));
    });
  });
})();
