"""Upload paths for Catalog brand logos and product gallery images."""

from catalog.utils.file import _safe_extension
from catalog.utils.id import _format_id, generate_key


def get_product_gallery_image_path(instance, filename):
    """Store gallery images under their owning product's directory."""
    extension = _safe_extension(filename)
    product_segment = _format_id(instance.product_id)
    return (
        f"catalog/products/{product_segment}/gallery/"
        f"{generate_key()}{extension}"
    )


def get_brand_logo_path(instance, filename):
    """Store brand logos under a stable public identifier directory."""
    extension = _safe_extension(filename)
    brand_segment = instance.public_id or generate_key()
    return f"catalog/brands/{brand_segment}/logo{extension}"
