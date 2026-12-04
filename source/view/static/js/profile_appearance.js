(async () => {
  const editor = document.querySelector("#profile-editor");
  if (!editor) return;
  const form = editor.querySelector("form");
  const preview = editor.querySelector(".portrait-preview");
  const portrait = document.querySelector(".portrait-button");
  const banner = document.querySelector(".profile-banner");
  const status = editor.querySelector("[role=status]");
  const save = editor.querySelector("[data-save-portrait]");
  const defaults = {frame:"jade", backdrop:"jade", avatar:"", cover:""};
  const colors = {jade:"#368573", gold:"#b88339", white:"#ffffff"};
  let key, saved, draft, revision = 0, initial;
  function paint(cover, face, settings) {
    cover.dataset.cover = settings.backdrop;
    for (const [element, image] of [[cover, settings.cover], [face, settings.avatar]]) {
      element.style.backgroundImage = /^data:image\/jpeg;base64,[a-z0-9+/=]+$/i.test(image) ? "url(" + image + ")" : "";
    }
    face.style.setProperty("--portrait-ring", colors[settings.frame] || colors.jade);
    const letter = face.querySelector("[data-dash-avatar]") || face;
    letter.textContent = initial;
    letter.style.color = settings.avatar ? "transparent" : "";
  }
  function resetEditor(value) {
    revision++;
    draft = {...value};
    form.reset();
    form.elements.frame.value = draft.frame;
    form.elements.backdrop.value = draft.backdrop;
    save.disabled = false;
    status.textContent = "";
    paint(preview, preview.firstElementChild, draft);
  }
  try {
    const account = await (await fetch("/auth/me")).json();
    if (!account.authenticated) return;
    initial = account.initial;
    key = "interviewUS.appearance." + account.email;
    saved = {...defaults, ...JSON.parse(localStorage.getItem(key) || "{}")};
  } catch {
    return;
  }
  paint(banner, portrait, saved);
  for (const button of document.querySelectorAll("[data-edit-profile]")) {
    button.disabled = false;
    button.onclick = () => { resetEditor(saved); editor.showModal(); };
  }
  editor.querySelector("[data-reset-portrait]").onclick = () => resetEditor(defaults);
  form.elements.frame.onchange = event => {
    draft.frame = event.target.value;
    paint(preview, preview.firstElementChild, draft);
  };
  form.elements.backdrop.onchange = event => {
    draft.backdrop = event.target.value;
    draft.cover = "";
    form.elements.cover.value = "";
    paint(preview, preview.firstElementChild, draft);
  };
  for (const field of ["avatar","cover"]) {
    form.elements[field].onchange = async event => {
      const file = event.target.files[0];
      if (!file) return;
      const token = revision;
      save.disabled = true;
      const controls = [...form.querySelectorAll("input,select")];
      controls.forEach(control => control.disabled = true);
      let bitmap;
      try {
        if (!["image/jpeg","image/png","image/webp"].includes(file.type) || file.size > 12 * 1024 * 1024) throw Error();
        bitmap = await createImageBitmap(file);
        const canvas = document.createElement("canvas");
        canvas.width = field === "avatar" ? 320 : 1440;
        canvas.height = field === "avatar" ? 320 : 420;
        const scale = Math.max(canvas.width / bitmap.width, canvas.height / bitmap.height);
        const w = bitmap.width * scale, h = bitmap.height * scale;
        canvas.getContext("2d").drawImage(bitmap,(canvas.width-w)/2,(canvas.height-h)/2,w,h);
        if (revision !== token) return;
        draft[field] = canvas.toDataURL("image/jpeg", .82);
        paint(preview, preview.firstElementChild, draft);
        status.textContent = "";
      } catch {
        status.textContent = "Chọn ảnh JPG, PNG hoặc WebP tối đa 12 MB.";
      } finally {
        bitmap?.close();
        save.disabled = false;
        controls.forEach(control => control.disabled = false);
      }
    };
  }
  save.onclick = () => {
    try {
      localStorage.setItem(key,JSON.stringify(draft));
      saved = {...draft};
      paint(banner,portrait,saved);
      editor.close();
    } catch {
      status.textContent = "Trình duyệt chưa lưu được ảnh. Hãy thử ảnh nhỏ hơn.";
    }
  };
})();
