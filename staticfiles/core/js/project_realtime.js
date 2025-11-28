(function () {
    const projectMain = document.querySelector(".project-main");
    if (!projectMain) return;

    const projectId = projectMain.dataset.projectId;
    if (!projectId) return;

    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const wsUrl = `${protocol}://${window.location.host}/ws/project/${projectId}/`;

    const socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        console.log("WS bağlandı:", wsUrl);
    };

    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.event === "task_progress") {
                updateProgressBar(data);
                showToastFromProgress(data);
            }
        } catch (err) {
            console.error("WS mesaj parse hatası:", err);
        }
    };

    socket.onclose = () => {
        console.log("WS bağlantısı kapandı");
    };

    function updateProgressBar(data) {
        // HTML'deki ID'lere göre:
        const wrapper = document.getElementById("globalProgress");
        const bar = document.getElementById("progressFill");
        const label = document.getElementById("progressMessage");

        if (!wrapper || !bar) return;

        wrapper.style.display = "block";
        bar.style.width = `${data.percent || 0}%`;

        if (label && data.message) {
            label.textContent = data.message;
        }

        if (data.percent >= 100) {
            setTimeout(() => {
                wrapper.style.display = "none";
            }, 1500);
        }
    }

    function showToastFromProgress(data) {
        const container = document.getElementById("toastContainer");
        if (!container || !data.message) return;

        const toast = document.createElement("div");
        toast.className = "toast toast-info";
        toast.textContent = data.message;

        container.appendChild(toast);

        setTimeout(() => {
            toast.classList.add("hide");
            setTimeout(() => toast.remove(), 300);
        }, 2500);
    }
})();