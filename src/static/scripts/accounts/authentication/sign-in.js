document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("sign-in-form");
    const submitButton = document.getElementById("submit-btn");
    const emailInput = document.getElementById("login-email");
    const passwordInput = document.getElementById("login-password");

    const addPasswordControls = (input) => {
        if (!input) return;

        const wrapper = input.closest(".relative");
        if (!wrapper || wrapper.querySelector(".auth-password-toggle")) return;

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
    };

    const addCapsLockHint = (input) => {
        if (!input) return;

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
    };

    addPasswordControls(passwordInput);
    addCapsLockHint(passwordInput);

    if (form && submitButton) {
        form.addEventListener("submit", () => {
            submitButton.disabled = true;
            submitButton.setAttribute("aria-busy", "true");
            submitButton.innerHTML =
                '<span class="loading loading-spinner loading-sm" aria-hidden="true"></span><span>Signing in…</span>';
        });

        window.addEventListener("pageshow", () => {
            submitButton.disabled = false;
            submitButton.removeAttribute("aria-busy");
            submitButton.innerHTML =
                '<span class="material-symbols-rounded" aria-hidden="true">login</span> Sign in';
        });
    }

    document.addEventListener("keydown", (event) => {
        const activeElement = document.activeElement;
        const isTyping =
            activeElement instanceof HTMLElement &&
            (activeElement.isContentEditable ||
                ["INPUT", "TEXTAREA", "SELECT"].includes(activeElement.tagName));

        if (event.key === "/" && !isTyping && emailInput) {
            event.preventDefault();
            emailInput.focus();
        }
    });
});
