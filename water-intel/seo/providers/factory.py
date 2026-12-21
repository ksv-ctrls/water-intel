from __future__ import annotations

from importlib import import_module
from typing import Optional

from config.settings import settings
from seo.providers.base import SEOProvider


def create_seo_provider(provider_class: Optional[str] = None) -> SEOProvider:
    """Load a provider class configured as ``package.module:ProviderClass``."""
    class_path = provider_class or settings.seo_provider_class
    if not class_path or ":" not in class_path:
        raise RuntimeError(
            "Configure SEO_PROVIDER_CLASS as 'package.module:ProviderClass' "
            "before running SEO collection."
        )

    module_name, class_name = class_path.split(":", 1)
    try:
        provider_type = getattr(import_module(module_name), class_name)
        provider = provider_type()
    except (ImportError, AttributeError, TypeError) as exc:
        raise RuntimeError(
            f"Could not load SEO provider '{class_path}': {exc}"
        ) from exc

    if not isinstance(provider, SEOProvider):
        raise RuntimeError(f"Configured SEO provider '{class_path}' is not an SEOProvider.")
    return provider