/* ==========================================================================
   Catalog App — Form Page
   Field focus states, required markers, submit confirmation.
   ========================================================================== */

export function initFormPage() {
    // Float label behavior on focus
    document.querySelectorAll(".form-control").forEach((control) => {
        const input = control.querySelector("input, select, textarea, .file-input");
        const label = control.querySelector("label");
        if (!input || !label) return;

        const update = () => {
            const hasValue = input.value.trim() !== "";
            const isFocused = document.activeElement === input;
            if (hasValue || isFocused) {
                label.classList.add("label-alt");
            } else {
                label.classList.remove("label-alt");
            }
        };

        input.addEventListener("focus", update);
        input.addEventListener("blur", update);
        input.addEventListener("input", update);
        update();
    });

    // Confirm destructive submits
    document.querySelectorAll("form[data-cat-confirm-submit]").forEach((form) => {
        form.addEventListener("submit", (e) => {
            const msg = form.getAttribute("data-cat-confirm-submit") || "Confirm this action?";
            if (!confirm(msg)) e.preventDefault();
        });
    });
}
