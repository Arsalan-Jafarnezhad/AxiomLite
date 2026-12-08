# Accounts template components

This directory contains reusable presentation partials owned by the `accounts`
Django app. They are intentionally namespaced under `accounts/components/` so
the app can be moved or reused without depending on another local app's
templates.

The components use the project's existing DaisyUI classes and Material Symbols
Rounded font. They do not load assets from CDNs and do not require new template
settings or custom template tags.

## Include paths

### Layout

```django
{% include "accounts/components/layout/page_header.html" with eyebrow="Account" title="Your account" description="Manage your personal information and preferences." action_url=edit_url action_label="Edit account" action_icon="edit" %}
```

The page header accepts `eyebrow`, `title`, `description`, `action_url`,
`action_label`, `action_icon`, `action_variant`, `action_size`, and
`extra_class`.

```django
{% include "accounts/components/layout/section_heading.html" with title="Personal information" description="Information shown on your account." %}
```

The section heading accepts `title`, `description`, `action_url`,
`action_label`, and `extra_class`.

### Forms

```django
{% include "accounts/components/forms/non_field_errors.html" with form=form %}
{% include "accounts/components/forms/field.html" with field=field icon="person" %}
```

`field.html` expects a Django `BoundField`. It handles hidden fields,
checkboxes, labels, help text, and field-level validation errors. Pass `icon`
only when the field's widget has enough left padding for the icon.

### UI

```django
{% include "accounts/components/ui/button.html" with label="Save changes" button_type="submit" icon="check" %}
{% include "accounts/components/ui/alert.html" with variant="success" title="Saved" message="Your changes have been saved." %}
{% include "accounts/components/ui/badge.html" with label="Verified" variant="success" icon="verified" %}
{% include "accounts/components/ui/avatar.html" with image_url=avatar_url fallback_text=username avatar_size="size-16" with_ring=True %}
{% include "accounts/components/ui/stat_card.html" with label="Articles" value=article_count description="Published posts" icon="article" %}
{% include "accounts/components/ui/empty_state.html" with title="No saved items" description="Items you save will appear here." icon="bookmark" %}
```

`button.html` accepts `label`, optional `href`, `button_type`, `button_name`,
`button_value`, `button_id`, `variant`, `size`, `icon`, `icon_position`,
`icon_size`, `icon_class`, `aria_label`, `block`, `loading`, `disabled`,
`target`, `rel`, and `extra_class`. Without `href` it renders a `<button>`;
with `href` it renders an `<a>`.

`alert.html` supports `info`, `success`, `warning`, and `error` variants.
`badge.html` supports `primary`, `secondary`, `accent`, `neutral`, `ghost`,
`outline`, `success`, `warning`, `error`, and `info` variants.

`avatar.html` accepts `image_url`, `alt`, `fallback_text`, `avatar_size`,
`with_ring`, and `extra_class`. `stat_card.html` accepts `label`, `value`,
`description`, `icon`, `icon_color`, and `extra_class`. `empty_state.html`
accepts `title`, `description`, `icon`, `action_url`, `action_label`,
`action_icon`, and `extra_class`.

## Component placement rule

Keep components used only by Accounts here. When a component has a stable,
real use case in multiple independent apps, promote it to
`src/templates/components/` and update its consumers together. Do not move
app-specific presentation into a global directory merely because it could
theoretically be reused.
