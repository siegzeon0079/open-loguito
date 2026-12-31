"use strict";
  const startApp = function startApp() {
  fileInput.addEventListener("change", () => {
    handleFile(fileInput.files && fileInput.files[0]);
    fileInput.value = "";
  });
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  });

  fetch("demos/manifest.json", { cache: "no-store" })
    .then((r) => r.json())
    .then((manifest) => {
      demos = Array.isArray(manifest.demos) ? manifest.demos : [];
      pkgHash = manifest.pkg_hash || "dev";
      for (const d of demos) {
        const opt = document.createElement("option");
        opt.value = d.id;
        opt.textContent = d.label;
        demoSel.appendChild(opt);
      }
      if (demos.length > 0) {
        demoSel.value = demos[0].id;
        loadDemo(demos[0]);
      }
    })
    .catch((err) => {
      console.error("Failed to load demo manifest:", err);
    });
  };
