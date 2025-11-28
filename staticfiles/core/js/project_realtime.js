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
        const bar = document.getElementById("ml-global-progress-bar");
        const wrapper = document.getElementById("ml-global-progress-wrapper");
        const label = document.getElementById("ml-global-progress-label");

        if (!bar || !wrapper) return;

        wrapper.style.display = "block";
        bar.style.width = `${data.percent || 0}%`;
        if (label) {
            label.textContent = data.message || "";
        }

        if (data.percent >= 100) {
            setTimeout(() => {
                wrapper.style.display = "none";
            }, 1500);
        }
    }

    function showToastFromProgress(data) {
        const container = document.getElementById("ml-toast-container");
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
