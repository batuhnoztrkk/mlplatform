// Genel JS fonksiyonları buraya gelecek.
// Örneğin ileride toast, modal, websocket bağlantısı vb. burada yönetilebilir.

console.log("ML Platform ana JS yüklendi.");
function toggleInfoBox(headerEl) {
    const box = headerEl.parentElement;
    box.classList.toggle("collapsed");
}

const dropzone = document.getElementById("dropzone");
const csvInput = document.getElementById("csvInput");
const fileName = document.getElementById("fileName");

dropzone.addEventListener("click", () => csvInput.click());

csvInput.addEventListener("change", () => {
    if (csvInput.files.length > 0) {
        fileName.textContent = csvInput.files[0].name;
    }
});

// Drag & drop olayları
dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
});

dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
});

dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");

    if (e.dataTransfer.files.length > 0) {
        csvInput.files = e.dataTransfer.files;
        fileName.textContent = e.dataTransfer.files[0].name;
    }
});

function openImageModal(imageUrl) {
    const modal = document.getElementById("imageModal");
    const modalImg = document.getElementById("modalImage");

    modal.style.display = "block";
    modalImg.src = imageUrl;
}

function closeImageModal() {
    document.getElementById("imageModal").style.display = "none";
}