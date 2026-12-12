document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-camera-widget]").forEach((form) => {
    const fileInput = form.querySelector('input[type="file"]');
    const imageData = form.querySelector("[data-image-data]");
    const video = form.querySelector("[data-video]");
    const canvas = form.querySelector("[data-canvas]");
    const preview = form.querySelector("[data-preview]");
    const startButton = form.querySelector("[data-start-camera]");
    const captureButton = form.querySelector("[data-capture]");
    const status = form.querySelector("[data-camera-status]");
    const error = form.querySelector("[data-camera-error]");
    let stream;
    let previewUrl;

    const stopCamera = () => {
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
        stream = undefined;
      }
      video.classList.add("d-none");
      captureButton.disabled = true;
    };

    const showPreview = (source) => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = source;
      preview.src = source;
      preview.classList.remove("d-none");
    };

    startButton.addEventListener("click", async () => {
      error.textContent = "";
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        error.textContent = "Camera access is not available in this browser. Upload a photo instead.";
        return;
      }
      try {
        stopCamera();
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "user" },
          audio: false,
        });
        video.srcObject = stream;
        video.classList.remove("d-none");
        captureButton.disabled = false;
        status.textContent = "Camera ready";
      } catch {
        error.textContent = "Could not open the camera. Allow camera access or upload a photo instead.";
        status.textContent = "";
      }
    });

    captureButton.addEventListener("click", () => {
      if (!video.videoWidth || !video.videoHeight) {
        error.textContent = "The camera is still starting. Please try again in a moment.";
        return;
      }
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d").drawImage(video, 0, 0);
      imageData.value = canvas.toDataURL("image/jpeg", 0.9);
      fileInput.value = "";
      showPreview(imageData.value);
      error.textContent = "";
      status.textContent = "Photo captured";
      stopCamera();
    });

    fileInput.addEventListener("change", () => {
      imageData.value = "";
      error.textContent = "";
      if (fileInput.files.length) {
        showPreview(URL.createObjectURL(fileInput.files[0]));
        status.textContent = "Photo selected";
        stopCamera();
      }
    });

    form.addEventListener("submit", (event) => {
      if (!fileInput.files.length && !imageData.value) {
        event.preventDefault();
        error.textContent = "Upload a photo or take one with your camera.";
      }
    });

    form.addEventListener("submit", stopCamera);
    window.addEventListener("pagehide", stopCamera);
  });
});
