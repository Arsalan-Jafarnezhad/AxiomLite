document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("sign-up-form");
    const submitButton = document.getElementById("submit-btn");
    const passwordInputs = [
        document.getElementById("id_password1"),
        document.getElementById("id_password2"),
    ].filter(Boolean);

    passwordInputs.forEach((input) => {
        const wrapper = input.closest(".relative");
        if (!wrapper) return;

        input.classList.add("pr-12");

        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "auth-password-toggle";
        toggle.setAttribute("aria-label", "Show password");
        toggle.setAttribute("aria-controls", input.id);
        toggle.setAttribute("aria-pressed", "false");
        toggle.innerHTML =
            '<span class="material-symbols-rounded" aria-hidden="true">visibility</span>';
        wrapper.appendChild(toggle);

        toggle.addEventListener("click", () => {
            const shouldShow = input.type === "password";
            input.type = shouldShow ? "text" : "password";
            toggle.setAttribute("aria-label", shouldShow ? "Hide password" : "Show password");
            toggle.setAttribute("aria-pressed", String(shouldShow));
            toggle.innerHTML = shouldShow
                ? '<span class="material-symbols-rounded" aria-hidden="true">visibility_off</span>'
                : '<span class="material-symbols-rounded" aria-hidden="true">visibility</span>';
        });

        const field = input.closest(".auth-password-field");
        if (!field) return;

        const hint = document.createElement("p");
        hint.className = "mt-2 hidden items-center gap-1 text-xs font-medium text-warning";
        hint.setAttribute("role", "status");
        hint.innerHTML =
            '<span class="material-symbols-rounded text-sm" aria-hidden="true">warning</span> Caps Lock is on';
        field.appendChild(hint);

        input.addEventListener("keyup", (event) => {
            hint.classList.toggle("hidden", !event.getModifierState("CapsLock"));
            hint.classList.toggle("flex", event.getModifierState("CapsLock"));
        });
        input.addEventListener("blur", () => {
            hint.classList.add("hidden");
            hint.classList.remove("flex");
        });
    });

    if (form && submitButton) {
        form.addEventListener("submit", () => {
            submitButton.disabled = true;
            submitButton.setAttribute("aria-busy", "true");
            submitButton.innerHTML =
                '<span class="loading loading-spinner loading-sm" aria-hidden="true"></span><span>Creating account…</span>';
        });

        window.addEventListener("pageshow", () => {
            submitButton.disabled = false;
            submitButton.removeAttribute("aria-busy");
            submitButton.innerHTML =
                '<span class="material-symbols-rounded" aria-hidden="true">person_add</span> Create account';
        });
    }
});
