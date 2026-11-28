document.addEventListener("DOMContentLoaded", () => {
    const imageInput = document.getElementById("image");
    const previewContainer = document.getElementById("imagePreviewContainer");
    const previewImage = document.getElementById("recipeImagePreview");

    if (imageInput && previewContainer && previewImage) {
        imageInput.addEventListener("change", () => {
            const file = imageInput.files[0];
            if (!file) {
                previewContainer.hidden = true;
                previewImage.removeAttribute("src");
                return;
            }

            const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
            const extension = file.name.split(".").pop()?.toLowerCase() || "";
            const isAllowed = allowedTypes.includes(file.type) || ["jpg", "jpeg", "png", "webp"].includes(extension);

            if (!isAllowed) {
                previewContainer.hidden = true;
                previewImage.removeAttribute("src");
                return;
            }

            previewImage.src = URL.createObjectURL(file);
            previewContainer.hidden = false;
        });
    }
});
