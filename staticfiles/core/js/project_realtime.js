(function () {
    const projectMain = document.querySelector(".project-main");
    if (!projectMain) return;

    const projectId = projectMain.dataset.projectId;
    if (!projectId) return;

    //---------------------------------------------------------------------
    // WEBSOCKET BAĞLANTISI
    //---------------------------------------------------------------------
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

    //---------------------------------------------------------------------
    // PROGRESS BAR
    //---------------------------------------------------------------------
    function updateProgressBar(data) {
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

    //---------------------------------------------------------------------
    // TOAST
    //---------------------------------------------------------------------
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

    //---------------------------------------------------------------------
    // ALGORITMA PANELI JS KISMI (TAB GEÇİŞİ + BUTON EVENTLERİ)
    //---------------------------------------------------------------------
    const algoPanel = document.querySelector(".algorithm-panel");
    if (algoPanel) {
        console.log("Algoritma paneli bulundu → JS aktif");

        const projectSlug = algoPanel.dataset.projectSlug;
        const algorithmKey = algoPanel.dataset.algorithmKey;

        //---------------------------------------------
        // Train/Test TAB GEÇİŞİ
        //---------------------------------------------
        const ttContainer = algoPanel.querySelector(".train-test-tabs");
        if (ttContainer) {
            const buttons = ttContainer.querySelectorAll(".tt-btn");
            const trainContent = algoPanel.querySelector("#train-content");
            const testContent = algoPanel.querySelector("#test-content");

            buttons.forEach((btn) => {
                btn.addEventListener("click", function () {
                    buttons.forEach(b => b.classList.remove("active"));
                    this.classList.add("active");

                    const target = this.dataset.tt;
                    if (target === "train") {
                        trainContent.classList.remove("hidden");
                        testContent.classList.add("hidden");
                    } else {
                        testContent.classList.remove("hidden");
                        trainContent.classList.add("hidden");
                    }
                });
            });
        }

        //---------------------------------------------
        // TÜM MODELLERİ EĞİT BUTONU
        //---------------------------------------------
        const trainAllBtn = algoPanel.querySelector("#trainAllBtn");
        if (trainAllBtn) {
            trainAllBtn.addEventListener("click", function () {
                console.log("Train ALL →", { projectId, projectSlug, algorithmKey });

                // BURAYA backend API eklenecek:
                // fetch(`/api/project/${projectSlug}/algorithm/${algorithmKey}/train-all/`, { method: "POST", ... })
            });
        }

        //---------------------------------------------
        // TEK MODEL EĞİT BUTONLARI
        //---------------------------------------------
        const singleButtons = algoPanel.querySelectorAll(".train-single-btn");
        singleButtons.forEach(btn => {
            btn.addEventListener("click", function () {
                const configId = this.dataset.configId;
                console.log("Train SINGLE →", { projectId, projectSlug, algorithmKey, configId });

                // BURAYA backend API eklenecek:
                // fetch(`/api/model-config/${configId}/train/`, { method: "POST" })
            });
        });
    }

})();
