/* ==========================================================================
   Catalog App — Modal Component
   Simple accessible modal dialogs.
   ========================================================================== */

export function initModals() {
    const openModal = (id) => {
        const modal = document.getElementById(id);
        if (!modal) return;
        modal.hidden = false;
        document.body.style.overflow = "hidden";
        modal.querySelector("[data-cat-modal-focus]")?.focus?.();
    };

    const closeModal = (id) => {
        const modal = document.getElementById(id);
        if (!modal) return;
        modal.hidden = true;
        document.body.style.overflow = "";
    };

    document.querySelectorAll("[data-cat-modal-open]").forEach((btn) => {
        btn.addEventListener("click", (e) => {
            e.preventDefault();
            openModal(btn.getAttribute("data-cat-modal-open"));
        });
    });

    document.querySelectorAll("[data-cat-modal-close]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const modal = btn.closest("[role='dialog']");
            if (modal) closeModal(modal.id);
        });
    });

    document.addEventListener("click", (e) => {
        const modal = e.target.closest("[role='dialog']");
        if (!modal) return;
        if (e.target === modal || e.target.hasAttribute("data-cat-modal-close-bg")) {
            closeModal(modal.id);
        }
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            document.querySelectorAll("[role='dialog']:not([hidden])").forEach((m) => {
                closeModal(m.id);
            });
        }
    });
}

export { openModal, closeModal };
