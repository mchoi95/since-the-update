// Remembers Mac or Windows on your own device. Nothing is sent anywhere.
document.documentElement.classList.remove("no-js");
const buttons = [...document.querySelectorAll(".pick button")];
function show(which) {
  document.body.classList.toggle("show-mac", which === "mac");
  document.body.classList.toggle("show-win", which === "win");
  buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.value === which)));
}
let saved = "both";
try { saved = localStorage.getItem("computer") || "both"; } catch {}
if (buttons.length) {
  show(saved);
  buttons.forEach((b) => b.addEventListener("click", () => {
    show(b.value);
    try { localStorage.setItem("computer", b.value); } catch {}
  }));
}
