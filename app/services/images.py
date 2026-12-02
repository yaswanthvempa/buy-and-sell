import os
from uuid import uuid4

from flask import current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename


ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class ImageValidationError(ValueError):
    pass


def save_product_image(upload):
    if not upload or not upload.filename:
        return None
    if not current_app.config["UPLOADS_ENABLED"]:
        raise ImageValidationError(
            "Image uploads are unavailable on this serverless deployment."
        )

    safe_name = secure_filename(upload.filename)
    extension = os.path.splitext(safe_name)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ImageValidationError("Choose a JPG, PNG or WebP image.")

    try:
        upload.stream.seek(0)
        with Image.open(upload.stream) as image:
            image.verify()
        upload.stream.seek(0)
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ImageValidationError("The uploaded file is not a valid image.") from error

    filename = f"{uuid4().hex}{extension}"
    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
    upload.save(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
    return filename


def remove_product_image(filename):
    if not filename:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
    if os.path.isfile(path):
        os.remove(path)
