document.addEventListener("DOMContentLoaded", () => {
    const avatarInput = document.getElementById("id_avatar");
    const avatarPreview = document.getElementById("avatar-preview");
    const bioTextarea = document.querySelector("#id_biography");
    const bioCounter = document.getElementById("bio-counter");
    const saveButton = document.getElementById("save-btn");
    const form = document.querySelector("form");

    if (avatarInput && avatarPreview) {
        avatarInput.addEventListener("change", (event) => {
            const file = event.target.files[0];
            if (file) {
                if (!file.type.startsWith("image/")) {
                    alert("Please select an image file.");
                    avatarInput.value = "";
                    return;
                }
                if (file.size > 5 * 1024 * 1024) {
                    alert("Image size must be less than 5MB.");
                    avatarInput.value = "";
                    return;
                }
                const reader = new FileReader();
                reader.onload = (e) => {
                    avatarPreview.src = e.target.result;
                    avatarPreview.style.transform = "scale(1.05)";
                    setTimeout(() => {
                        avatarPreview.style.transform = "scale(1)";
                    }, 200);
                };
                reader.readAsDataURL(file);
            }
        });
    }

    if (bioTextarea && bioCounter) {
        const maxLength = bioTextarea.getAttribute("maxlength") || 2048;
        const updateCounter = () => {
            const length = bioTextarea.value.length;
            bioCounter.textContent = length;
            bioCounter.classList.remove("warning", "error");
            if (length > maxLength * 0.9) {
                bioCounter.classList.add("warning");
            }
            if (length > maxLength) {
                bioCounter.classList.add("error");
            }
        };
        bioTextarea.addEventListener("input", updateCounter);
        updateCounter();
    }

    if (form && saveButton) {
        form.addEventListener("submit", (e) => {
            saveButton.disabled = true;
            saveButton.innerHTML = `
                <span class="loading loading-spinner loading-sm"></span>
                Saving...
            `;
            setTimeout(() => {
                saveButton.disabled = false;
                saveButton.innerHTML = `
                    <span class="material-symbols-rounded" aria-hidden="true">save</span>
                    Save Changes
                `;
            }, 3000);
        });
    }

    const resetButton = form?.querySelector('button[type="reset"]');
    if (resetButton && avatarPreview) {
        const originalSrc = avatarPreview.src;
        resetButton.addEventListener("click", () => {
            setTimeout(() => {
                avatarPreview.src = originalSrc;
            }, 0);
        });
    }
});