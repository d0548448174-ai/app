(() => {
  const $ = (id) => document.getElementById(id);
  let allPosts = [];
  let lastUpdated = "";
  let showLimit = 35;
  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
      "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
    }[ch]));
  }
  function formatDate(value) {
    if (!value) return "ללא תאריך";
    const m = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (m) return m[3] + "." + m[2] + "." + m[1];
    return String(value);
  }
  function imageMarkup(name) {
    if (!name || !/^[A-Za-z0-9._-]{1,160}$/.test(name)) return "";
    try {
      const src = NativeApp.getImageData(name);
      return src ? '<img loading="lazy" src="' + src + '" alt="תמונה מהפרסום">' : "";
    } catch (_) { return ""; }
  }
  function render() {
    const query = $("search").value.trim().toLowerCase();
    const matches = allPosts.filter(post => {
      const haystack = (post.text || "") + " " + (post.date || "");
      return !query || haystack.toLowerCase().includes(query);
    });
    const visible = matches.slice(0, showLimit);
    $("count").textContent = allPosts.length.toLocaleString("he-IL");
    $("shown").textContent = matches.length ? (visible.length + " מתוך " + matches.length) : "";
    $("feed").innerHTML = visible.map((post, index) => {
      const imgs = (post.images || []).slice(0, 2).map(imageMarkup).filter(Boolean).join("");
      const imageCount = (imgs.match(/<img/g) || []).length;
      return '<article class="post"><div class="post-head"><span class="post-date">' +
        esc(formatDate(post.date)) + '</span><span class="post-number">פרסום ' +
        (visible.length-index) + '</span></div>' +
        (post.text ? '<div class="post-text">' + esc(post.text) + '</div>' : '') +
        (imageCount ? '<div class="post-images ' + (imageCount===1?'one':'') + '">' + imgs + '</div>' : '') +
        '</article>';
    }).join("");
    $("empty").hidden = allPosts.length !== 0;
    $("no-results").hidden = allPosts.length === 0 || matches.length !== 0;
    $("more").hidden = matches.length <= visible.length;
    $("sync-time").textContent = lastUpdated ? "עודכן: " + lastUpdated : "ממתין לסנכרון ראשון";
  }
  window.onImportFinished = function(ok) {
    $("import-status").textContent = ok
      ? "העדכון נטען בהצלחה. הפרסומים והתמונות זמינים כעת ללא אינטרנט."
      : "לא ניתן לטעון את קובץ העדכון.";
    if (ok) window.refreshFromDevice();
  };
  window.refreshFromDevice = function() {
    try {
      const data = JSON.parse(NativeApp.getPostsJson() || "{}");
      allPosts = Array.isArray(data.posts) ? data.posts : [];
      lastUpdated = data.updatedAt || NativeApp.getLastSync() || "";
      render();
    } catch (error) { allPosts = []; render(); }
  };
  $("search").addEventListener("input", () => { showLimit = 35; render(); });
  $("more").addEventListener("click", () => { showLimit += 35; render(); });
  $("clear").addEventListener("click", () => { $("search").value = ""; showLimit = 35; render(); });
  $("import-update").addEventListener("click", () => {
    $("import-status").textContent = "בחר את הקובץ „ישיבע זוכר עדכון.zip” מתוך ההורדות בטלפון.";
    try {
      NativeApp.pickUpdateFile();
    } catch (_) {
      $("import-status").textContent = "לא ניתן לפתוח את בוחר הקבצים במכשיר זה.";
    }
  });
  window.refreshFromDevice();
})();