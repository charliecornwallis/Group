/* Fills the "News" list in the sidebar from assets/news.json (one shared file),
   so adding a post does not mean editing every page. Without JavaScript the
   list keeps its "All news" link. */
(function () {
  var script = document.currentScript;
  if (!script || !window.fetch) { return; }
  var base = script.src.replace(/assets\/news-sidebar\.js(?:\?.*)?$/, '');
  var list = script.previousElementSibling;
  if (!list || !list.hasAttribute('data-news-list')) { return; }
  fetch(base + 'assets/news.json').then(function (r) {
    if (!r.ok) { throw new Error(r.status); }
    return r.json();
  }).then(function (posts) {
    var frag = document.createDocumentFragment();
    posts.slice(0, 10).forEach(function (p) {
      var li = document.createElement('li');
      var a = document.createElement('a');
      a.className = 'wp-block-latest-posts__post-title';
      a.href = base + p.url;
      a.textContent = p.title;
      li.appendChild(a);
      frag.appendChild(li);
    });
    list.textContent = '';
    list.appendChild(frag);
  }).catch(function () { /* keep the "All news" link */ });
})();
