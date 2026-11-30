/* ==========================================================================
   Catalog App — Copy Component
   Clipboard copy helper with visual feedback.
   ========================================================================== */

export function initCopyButtons() {
    document.querySelectorAll("[data-cat-copy-btn]").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const target = btn.getAttribute("data-cat-copy-btn");
            const el = document.getElementById(target);
            const text = el ? el.innerText || el.value || "" : btn.innerText;
            try {
                await navigator.clipboard.writeText(text);
                const original = btn.innerHTML;
                btn.innerHTML = "<span class='material-symbols-rounded text-success'>check</span>";
                btn.classList.add("text-success");
                setTimeout(() => {
                    btn.innerHTML = original;
                    btn.classList.remove("text-success");
                }, 1200);
            } catch (err) {
                console.error("Copy failed:", err);
            }
        });
    });
}
