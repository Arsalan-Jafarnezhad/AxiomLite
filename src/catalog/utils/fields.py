"""Database fields that expose friendly identifiers without storing separators."""

from __future__ import annotations

from django.db import models
from django.db.models.query_utils import DeferredAttribute

from catalog.utils.public_ids import format_key, normalize_key


class CompactKeyDescriptor(DeferredAttribute):
    """Keep compact values in model state and format them on attribute access."""

    def __get__(self, instance, cls=None):
        value = super().__get__(instance, cls)
        if instance is None or value is None:
            return value
        return format_key(value)

    def __set__(self, instance, value) -> None:
        instance.__dict__[self.field.attname] = (
            normalize_key(value) if value is not None else None
        )


class CompactKeyField(models.CharField):
    """A CharField that stores UUID keys compactly but displays grouped values.

    Query parameters and assignments may use either the compact database form
    or the grouped display form. Both are normalized before persistence/querying.
    """

    descriptor_class = CompactKeyDescriptor

    def to_python(self, value):
        value = super().to_python(value)
        return normalize_key(value) if value is not None else None

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return normalize_key(value) if value is not None else None
