// Genel JS fonksiyonları buraya gelecek.
// Örneğin ileride toast, modal, websocket bağlantısı vb. burada yönetilebilir.

console.log("ML Platform ana JS yüklendi.");
function toggleInfoBox(headerEl) {
    const box = headerEl.parentElement;
    box.classList.toggle("collapsed");
}