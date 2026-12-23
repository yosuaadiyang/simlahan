"""Pages rendered for the Android/iOS apps instead of a browser.

``users.mobile_api.native_request`` marks the request; the apps never run a
page's scripts, so script-driven pages answer them with a plain version.
"""


def is_native(request) -> bool:
    return hasattr(request, "_native_request")
